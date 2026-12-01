# SPDX-License-Identifier: GPL-3.0-or-later
"""Editierbares Auswahlfeld mit Vorschlägen und Hinweis „neu“ (Lastenheft der Suite S18).

Freie Eingabe, Liste der bekannten Werte und Vorschläge beim Tippen (`QCompleter`, Teiltreffer ohne
Groß-/Kleinschreibung). Ist der Text nicht leer und steht nicht in der Liste, zeigt ein kleiner Hinweis
„neu“ rechts am Feld.

Ein Listeneintrag kann anders angezeigt werden, als er im Feld steht, zum Beispiel „03 02 180 — Knipex“
für die Artikelnummer „03 02 180“. Wählt man ihn aus der Liste oder aus den Vorschlägen, steht im Feld nur
der Wert, und `gewaehlt` meldet die Zusatzdaten des Eintrags.

Modus „nur Liste“ (`nur_liste=True`, Block 76, S83): Das Feld ist nicht editierbar; man wählt aus der Liste, Tippen
springt zum Treffer. Der Hinweis „neu“ entfällt. Mit `leer_erlaubt` steht in der Liste ein leerer Eintrag zum Leeren des
Felds. Ein Wert, der nicht in der Liste steht (ein Werkzeug trägt ihn trotzdem), wird angezeigt, bis die Liste neu
gesetzt wird. `editingFinished` kommt in diesem Modus nur, wenn der Nutzer etwas wählt, nicht bei `setText`.

Anlegen (`nur_liste=True` mit `anlegen`, Block 87, S83): Das Feld lässt sich beschreiben. Bestätigt der Nutzer
(Enter, Fokus weg) einen Wert, der nicht in der Liste steht, fragt `frage_anlegen(wert)` „Neuen … anlegen?“
(für Tests austauschbar). Den Satz bestimmt `art` („kategorie“, „hersteller“, „artikelnummer“, „bezeichnung“,
„tag“; ohne Art „Neuen Wert …“), je Art ein ganzer Satz in der Texttabelle, weil Artikel und Beugung in anderen
Sprachen am Wort hängen (Block 123). Ja: `anlegen(wert)` legt ihn an, und
bei True bleibt er im Feld. Nein, ein Fehlschlag oder ein leerer Wert (ohne `leer_erlaubt`): das Feld fällt auf den
vorigen Wert zurück. Getippter, noch nicht bestätigter Text löst weder `textChanged` aus noch zählt er für `text()`.
`bekannt(wert)` meldet zusätzlich bekannte Werte, die nicht in der Liste stehen (die schon gewählten Tags).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter, QHBoxLayout, QLabel, QMessageBox, QSizePolicy, QWidget

from .sprache import tx

ROLLE_WERT = Qt.UserRole
ROLLE_DATEN = Qt.UserRole + 1

# Rückfrage „Neue Kategorie „…“ anlegen?“ als ganzer Satz je Art (Block 123), "" ohne Art
ANLEGEN_FRAGEN: dict[str, Callable[[str], str]] = {
    "kategorie": lambda wert: tx("bausteine.auswahl.anlegen.kategorie", wert=wert),
    "hersteller": lambda wert: tx("bausteine.auswahl.anlegen.hersteller", wert=wert),
    "artikelnummer": lambda wert: tx("bausteine.auswahl.anlegen.artikelnummer", wert=wert),
    "bezeichnung": lambda wert: tx("bausteine.auswahl.anlegen.bezeichnung", wert=wert),
    "tag": lambda wert: tx("bausteine.auswahl.anlegen.tag", wert=wert),
    "": lambda wert: tx("bausteine.auswahl.anlegen.wert", wert=wert),
}


class _ListenCombo(QComboBox):
    """Nicht editierbares Feld, das beim Drüberrollen nichts ändert (das Detailfeld scrollt)."""

    def wheelEvent(self, e) -> None:  # noqa: N802
        e.ignore()


class Auswahlfeld(QWidget):
    """Editierbares Auswahlfeld. Die Methoden heißen wie bei QLineEdit, damit es sich wie ein Textfeld nutzen lässt.

    Signale:
    - `textChanged(str)`: jede Änderung des Texts, auch beim Wählen und durch `setText`.
    - `editingFinished()`: Eingabe abgeschlossen (Enter, Fokus weg) oder ein Eintrag gewählt.
    - `gewaehlt(object)`: ein Eintrag aus Liste oder Vorschlägen gewählt; übergeben werden seine Zusatzdaten.
    """

    textChanged = Signal(str)           # noqa: N815  (Name wie bei QLineEdit)
    editingFinished = Signal()          # noqa: N815
    gewaehlt = Signal(object)

    def __init__(self, parent: QWidget | None = None, nur_liste: bool = False, leer_erlaubt: bool = False,
                 anlegen: Callable[[str], bool] | None = None, art: str | None = None) -> None:
        super().__init__(parent)
        self.nur_liste = nur_liste
        self.leer_erlaubt = leer_erlaubt and nur_liste
        self.anlegen = anlegen if nur_liste else None
        self.art = art
        self.frage_anlegen: Callable[[str], bool] = self._frage_dialog     # für Tests austauschbar
        self.bekannt: Callable[[str], bool] | None = None
        self._editierbar = (not nur_liste) or self.anlegen is not None     # Combo mit Eingabezeile
        self._fragt = False
        self._text = ""                     # Text im Modus „nur Liste“ (kann außerhalb der Liste liegen)
        self._liste_stand: list[tuple] | None = None   # (Wert, Anzeige, Daten) der gesetzten Liste
        self._anzahl = 0                    # Zahl der Listeneinträge ohne leeren Eintrag und ohne Zusatzeintrag
        self._werte: set[str] = set()
        self._anzeige_nach_index: dict[str, int] = {}   # Anzeigetext, der vom Wert abweicht -> Zeile
        self._sperre = False
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(0, 0, 0, 0)
        zeile.setSpacing(6)
        self.combo = _ListenCombo() if nur_liste else QComboBox()
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(8)
        self.combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        if not self._editierbar:
            self.combo.setFocusPolicy(Qt.StrongFocus)
            self.combo.setCurrentIndex(-1)
            self.combo.activated.connect(self._eintrag_gewaehlt)
        else:
            self.combo.setEditable(True)
            self.combo.setInsertPolicy(QComboBox.NoInsert)
            vorschlaege = QCompleter(self.combo.model(), self.combo)
            vorschlaege.setFilterMode(Qt.MatchContains)
            vorschlaege.setCaseSensitivity(Qt.CaseInsensitive)
            vorschlaege.setCompletionMode(QCompleter.PopupCompletion)
            self.combo.setCompleter(vorschlaege)
            if nur_liste:
                self.combo.setCurrentIndex(-1)
            self.combo.editTextChanged.connect(self._text_geaendert)
            self.combo.activated.connect(self._eintrag_gewaehlt)
            self.combo.lineEdit().editingFinished.connect(self._fertig)
        zeile.addWidget(self.combo, 1)
        self.label_neu = QLabel(tx("bausteine.auswahl.neu"))
        self.label_neu.setProperty("rolle", "hinweis_neu")
        self.label_neu.setToolTip(tx("bausteine.auswahl.neu_tipp"))
        politik = self.label_neu.sizePolicy()
        politik.setRetainSizeWhenHidden(True)       # Feldbreite bleibt gleich, ob mit Hinweis oder ohne
        self.label_neu.setSizePolicy(politik)
        self.label_neu.hide()
        zeile.addWidget(self.label_neu)

    # Wie QLineEdit

    def text(self) -> str:
        return self._text if self.nur_liste else self.combo.currentText()

    def setText(self, text: str) -> None:  # noqa: N802
        if self.nur_liste:
            self._text_zeigen(text)
            return
        self.combo.setEditText(text)
        self._hinweis_anpassen()

    # Wie QComboBox
    currentText = text                  # noqa: N815
    setCurrentText = setText            # noqa: N815

    def setPlaceholderText(self, text: str) -> None:  # noqa: N802
        if not self._editierbar:
            self.combo.setPlaceholderText(text)
        else:
            self.combo.lineEdit().setPlaceholderText(text)

    def placeholderText(self) -> str:  # noqa: N802
        return self.combo.placeholderText() if not self._editierbar else self.combo.lineEdit().placeholderText()

    def setClearButtonEnabled(self, an: bool) -> None:  # noqa: N802
        if self._editierbar:
            self.combo.lineEdit().setClearButtonEnabled(an)

    def setAccessibleName(self, name: str) -> None:  # noqa: N802
        super().setAccessibleName(name)
        self.combo.setAccessibleName(name)

    def setToolTip(self, text: str) -> None:  # noqa: N802
        super().setToolTip(text)
        self.combo.setToolTip(text)

    def setFocus(self) -> None:  # noqa: N802
        self.combo.setFocus()

    # Liste

    def werte_setzen(self, werte: Iterable[str | tuple[str, str, object]]) -> None:
        """Liste neu füllen; der Text im Feld bleibt. Ein Eintrag ist ein Wert oder (Wert, Anzeige, Zusatzdaten)."""
        text = self.text()
        werte = [(w, w, None) if isinstance(w, str) else tuple(w) for w in werte]
        if self.nur_liste and werte == self._liste_stand:
            # Liste unverändert: nichts neu aufbauen, sonst verliert das Tippen auf den Treffer seinen Faden
            self._text_zeigen(text)
            return
        self._liste_stand = werte
        self._sperre = True
        self.combo.blockSignals(True)
        try:
            self.combo.clear()
            self._werte = set()
            self._anzeige_nach_index = {}
            self._anzahl = 0
            if self.leer_erlaubt:
                self.combo.addItem("")
                self.combo.setItemData(0, "", ROLLE_WERT)
                self.combo.setItemData(0, None, ROLLE_DATEN)
            for wert, anzeige, daten in werte:
                self.combo.addItem(anzeige)
                i = self.combo.count() - 1
                self.combo.setItemData(i, wert, ROLLE_WERT)
                self.combo.setItemData(i, daten, ROLLE_DATEN)
                self._werte.add(wert.strip().casefold())
                if anzeige != wert:
                    self._anzeige_nach_index.setdefault(anzeige, i)
                self._anzahl += 1
            if self.nur_liste:
                self._text = text
                self._auswahl_anzeigen()
            else:
                self.combo.setCurrentIndex(-1)
                self.combo.setEditText(text)
        finally:
            self.combo.blockSignals(False)
            self._sperre = False
        self._hinweis_anpassen()

    def _versatz(self) -> int:
        return 1 if self.leer_erlaubt else 0

    def werte(self) -> list[str]:
        """Werte der Liste (im Modus „nur Liste“ ohne leeren Eintrag und ohne den Zusatzeintrag eines unbekannten
        Werts)."""
        von = self._versatz()
        return [self.combo.itemData(i, ROLLE_WERT) for i in range(von, von + self._anzahl)]

    def anzeigen(self) -> list[str]:
        von = self._versatz()
        return [self.combo.itemText(i) for i in range(von, von + self._anzahl)]

    def ist_neu(self) -> bool:
        if self.nur_liste:
            return False
        text = self.text().strip()
        return bool(text) and text.casefold() not in self._werte

    def waehlen(self, index: int) -> None:
        """Eintrag `index` der Liste wählen wie mit der Maus (für Tests und Tastatur); im Modus „nur Liste“ wählt
        -1 den leeren Eintrag, falls es ihn gibt."""
        if self.nur_liste:
            if index < 0 and not self.leer_erlaubt:
                return
            zeile = index + self._versatz() if index >= 0 else 0
            self.combo.setCurrentIndex(zeile)
            self.combo.activated.emit(zeile)
            return
        self.combo.setCurrentIndex(index)
        self.combo.activated.emit(index)

    # Intern

    def _auswahl_anzeigen(self) -> None:
        """Modus „nur Liste“: den Eintrag zum Text zeigen; steht der Text nicht in der Liste, kommt er als
        Zusatzeintrag ans Ende, ein leerer Text zeigt den Platzhalter."""
        while self.combo.count() > self._versatz() + self._anzahl:
            self.combo.removeItem(self.combo.count() - 1)
        text = self._text.strip()
        if not text:
            self.combo.setCurrentIndex(-1)
        else:
            for i in range(self._versatz(), self._versatz() + self._anzahl):
                if self.combo.itemData(i, ROLLE_WERT).strip().casefold() == text.casefold():
                    self.combo.setCurrentIndex(i)
                    break
            else:
                self.combo.addItem(self._text)
                i = self.combo.count() - 1
                self.combo.setItemData(i, self._text, ROLLE_WERT)
                self.combo.setItemData(i, None, ROLLE_DATEN)
                self.combo.setCurrentIndex(i)
        if self._editierbar:            # getippten Text verwerfen, auch wenn der Index gleich blieb
            i = self.combo.currentIndex()
            self.combo.setEditText(self.combo.itemText(i) if i >= 0 else "")

    def _text_zeigen(self, text: str) -> None:
        """`setText` im Modus „nur Liste“: ohne `editingFinished`, `textChanged` bei einer Änderung."""
        geaendert = text != self._text
        self._text = text
        self.combo.blockSignals(True)
        try:
            self._auswahl_anzeigen()
        finally:
            self.combo.blockSignals(False)
        if geaendert and not self._sperre:
            self.textChanged.emit(text)

    def _hinweis_anpassen(self) -> None:
        self.label_neu.setVisible(self.ist_neu())

    def _text_geaendert(self, text: str) -> None:
        if self._sperre:
            return
        if self.nur_liste:              # die Eingabe gilt erst beim Bestätigen
            i = self._anzeige_nach_index.get(text)
            if i is not None:
                self._sperre = True
                try:
                    self.combo.setEditText(self.combo.itemData(i, ROLLE_WERT))
                finally:
                    self._sperre = False
            return
        i = self._anzeige_nach_index.get(text)
        if i is not None:
            # Eine Wahl aus Liste oder Vorschlägen hat den Anzeigetext eingesetzt: nur der Wert gehört ins Feld.
            # Gemeldet wird die Wahl über `activated`, damit sie nur einmal ankommt.
            self._wert_einsetzen(self.combo.itemData(i, ROLLE_WERT))
            return
        self._hinweis_anpassen()
        self.textChanged.emit(text)

    def _wert_einsetzen(self, wert: str) -> None:
        self._sperre = True
        try:
            self.combo.setEditText(wert)
        finally:
            self._sperre = False
        self._hinweis_anpassen()
        self.textChanged.emit(wert)

    def _eintrag_gewaehlt(self, index: int) -> None:
        if not 0 <= index < self.combo.count():
            return
        wert = self.combo.itemData(index, ROLLE_WERT)
        if self.nur_liste:
            if wert != self._text:
                self._text = wert
                self.textChanged.emit(wert)
            self._auswahl_anzeigen()
        elif self.combo.currentText() != wert:
            self._wert_einsetzen(wert)
        self.gewaehlt.emit(self.combo.itemData(index, ROLLE_DATEN))
        self.editingFinished.emit()

    def _fertig(self) -> None:
        if not self.nur_liste:
            self.editingFinished.emit()
            return
        if self._fragt or self._sperre:
            return
        roh = self.combo.currentText()
        i = self._anzeige_nach_index.get(roh)
        self.eingabe_bestaetigen(self.combo.itemData(i, ROLLE_WERT) if i is not None else roh)

    # Anlegen (Block 87)

    def _bekannter_wert(self, text: str) -> str | None:
        """Schreibweise des Werts in der Liste; ein nur über `bekannt` bekannter Wert gilt, wie er getippt ist."""
        for w in self.werte():
            if w.strip().casefold() == text.casefold():
                return w
        return text if self.bekannt is not None and self.bekannt(text) else None

    def eingabe_bestaetigen(self, eingabe: str) -> bool:
        """Eingabe im Modus „nur Liste“ übernehmen wie Enter am getippten Text; True, wenn danach ein gültiger Wert
        im Feld steht. Unbekannt: fragt, legt an oder stellt den vorigen Wert wieder her."""
        eingabe = " ".join(eingabe.split())
        if eingabe.casefold() == self._text.strip().casefold():
            self._angleichen()
            return True
        if not eingabe:
            if self.leer_erlaubt:
                self._uebernehmen("")
                return True
            self._angleichen()
            return False
        wert = self._bekannter_wert(eingabe)
        if wert is None:
            if not self.anlegen_bestaetigen(eingabe):
                self._angleichen()
                return False
            wert = eingabe
        self._uebernehmen(wert)
        return True

    def anlegen_bestaetigen(self, wert: str) -> bool:
        """Fragt „Neuen … anlegen?“ und ruft bei Ja `anlegen`; True, wenn der Wert nun angelegt ist."""
        if self.anlegen is None or self._fragt:
            return False
        self._fragt = True
        try:
            return bool(self.frage_anlegen(wert)) and bool(self.anlegen(wert))
        finally:
            self._fragt = False

    def frage_text(self, wert: str) -> str:
        """Rückfrage zum Anlegen von `wert`: ganzer Satz je `art` („Neuen Wert …“ ohne Art)."""
        return ANLEGEN_FRAGEN.get(self.art or "", ANLEGEN_FRAGEN[""])(wert)

    def _frage_dialog(self, wert: str) -> bool:
        antwort = QMessageBox.question(self.window(), tx("bausteine.auswahl.anlegen_titel"), self.frage_text(wert),
                                       QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        return antwort == QMessageBox.Yes

    def _angleichen(self) -> None:
        """Eingabezeile wieder auf den gültigen Wert stellen."""
        self._sperre = True
        self.combo.blockSignals(True)
        try:
            self._auswahl_anzeigen()
        finally:
            self.combo.blockSignals(False)
            self._sperre = False

    def _uebernehmen(self, wert: str) -> None:
        self._text = wert
        self._angleichen()
        self.textChanged.emit(wert)
        self.editingFinished.emit()
