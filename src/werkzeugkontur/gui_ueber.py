# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog „Über PasstScho“, Lizenzen der Bibliotheken und schwebende Hinweise (Block 138).

- `UeberDialog`: Logo, Version, Copyright, GPLv3 mit Link, GitHub-Link, Ko-fi-Knopf (Bild `bilder/kofi.png`, kein
  Netzzugriff), „Jetzt nach neuer Version suchen“ mit sichtbarem Ergebnis und „Lizenzen der Bibliotheken …“.
- `LizenzenDialog`: Tabelle Name, Version, Lizenz, Link aus `lizenzen.pakete()`; Doppelklick öffnet den Link.
- `SchwebenderHinweis` und `HinweisStapel`: nicht modale Hinweise im Stil der schwebenden Hinweise über dem Bild
  (`bausteine.schwebe_rahmen("hinweis")`, wie der Aufnahmehinweis), aber für alle Seiten: Der Stapel hängt am
  zentralen Widget des Hauptfensters und legt die Hinweise unten rechts übereinander.
- `Versionspruefer`: führt `versionssuche.suchen` in einem Thread aus und meldet das Ergebnis über ein Signal im
  GUI-Thread. Tests setzen `im_hintergrund = False` (läuft dann sofort) und ersetzen `versionssuche.holen`.

Links öffnet `link_oeffnen` (über `QDesktopServices.openUrl`, das die conftest in Tests abfängt).
"""

from __future__ import annotations

import threading
from typing import Callable

import shiboken6
from PySide6.QtCore import QEvent, QObject, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QPushButton,
                               QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import __version__, programm
from . import lizenzen as lz
from . import versionssuche as vs
from .bausteine import ghost_knopf, hauptaktion, knopf
from .sprache import tx
from . import stil
from .stil import logo_pixmap

KOFI_URL = "https://ko-fi.com/U4Y02BCIKA"
GITHUB_URL = "https://github.com/PeterDerGrosse/PasstScho"
GPL_URL = "https://www.gnu.org/licenses/gpl-3.0.html"
KOFI_BILD = programm.BILDER / "kofi.png"
KOFI_HOEHE = 36
HINWEIS_BREITE = 440
RAND = 16
UNTEN_FREI = 36 + RAND       # Infoleisten unter den Ansichten (bausteine.infoleiste, 36 px) bleiben frei


def link_oeffnen(url: str) -> bool:
    return bool(QDesktopServices.openUrl(QUrl(url)))


def _link_label(text: str, url: str) -> QLabel:
    label = QLabel(f'<a href="{url}" style="color: {stil.css("link")};">{text}</a>')
    label.setTextFormat(Qt.RichText)
    label.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard)
    label.setOpenExternalLinks(False)
    label.linkActivated.connect(link_oeffnen)
    label.setToolTip(url)
    return label


def kofi_knopf() -> QPushButton:
    """Offizieller Ko-fi-Knopf als Bild; Klick öffnet die Ko-fi-Seite."""
    k = QPushButton()
    k.setObjectName("kofi")
    bild = QPixmap(str(KOFI_BILD))
    if not bild.isNull():
        bild = bild.scaledToHeight(KOFI_HOEHE * 2, Qt.SmoothTransformation)
        bild.setDevicePixelRatio(2.0)
        k.setIcon(QIcon(bild))
        k.setIconSize(QSize(round(bild.width() / 2), KOFI_HOEHE))
    else:
        k.setText(tx("ueber.dialog.kofi_zugang"))
    k.setFlat(True)
    k.setCursor(Qt.PointingHandCursor)
    k.setStyleSheet("QPushButton#kofi { border: none; background: transparent; padding: 0; }")
    k.setAccessibleName(tx("ueber.dialog.kofi_zugang"))
    k.setToolTip(tx("ueber.dialog.kofi_tipp"))
    k.clicked.connect(lambda: link_oeffnen(KOFI_URL))
    return k


# Versionssuche im Hintergrund

class Versionspruefer(QObject):
    """Sucht im Thread und meldet `fertig(Ergebnis)` im GUI-Thread. Mehrfaches `starten` während einer Suche wird
    zusammengefasst."""

    fertig = Signal(object)
    im_hintergrund = True                  # Tests: False, dann läuft die Suche sofort im Aufrufer

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.laeuft = False

    def starten(self) -> bool:
        if self.laeuft:
            return False
        self.laeuft = True
        if not self.im_hintergrund:
            try:
                ergebnis = vs.suchen()
            except Exception:                          # noqa: BLE001
                ergebnis = vs.Ergebnis(vs.NICHT_ERREICHBAR)
            self._melden(ergebnis)
            return True
        threading.Thread(target=self._lauf, name="Versionssuche", daemon=True).start()
        return True

    def _lauf(self) -> None:
        ergebnis = vs.Ergebnis(vs.NICHT_ERREICHBAR)
        try:
            ergebnis = vs.suchen()
        except Exception:                              # noqa: BLE001 – suchen wirft nicht; sicher ist sicher
            pass
        finally:
            try:
                if shiboken6.isValid(self):
                    self._melden(ergebnis)             # setzt `laeuft` zurück, „Jetzt suchen“ wird wieder frei
                else:
                    self.laeuft = False
            except RuntimeError:                       # Fenster inzwischen geschlossen
                pass

    def _melden(self, ergebnis: vs.Ergebnis) -> None:
        self.laeuft = False
        self.fertig.emit(ergebnis)


# Schwebende Hinweise

class SchwebenderHinweis(QFrame):
    """Hinweis mit Text, wahlweise einem Bild-Knopf (Ko-fi) und Knöpfen untereinander rechts. Jeder Knopf schließt den
    Hinweis nach seiner Aktion; `geschlossen` meldet es."""

    geschlossen = Signal()

    def __init__(self, art: str, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("hinweis")            # Stil wie `schwebe_rahmen("hinweis")` (QFrame#hinweis in stil.py)
        self.setProperty("art", art)
        self.art = art
        self.setAttribute(Qt.WA_StyledBackground, True)
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(14, 10, 14, 10)
        zeile.setSpacing(12)
        spalte = QVBoxLayout()
        spalte.setSpacing(8)
        self.label = QLabel(text)
        self.label.setProperty("rolle", "hell")
        self.label.setWordWrap(True)
        self.label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        spalte.addWidget(self.label)
        self.bildzeile = QHBoxLayout()
        spalte.addLayout(self.bildzeile)
        zeile.addLayout(spalte, 1)
        self.knoepfe_layout = QVBoxLayout()
        self.knoepfe_layout.setSpacing(6)
        zeile.addLayout(self.knoepfe_layout)
        self.knoepfe: dict[str, QPushButton] = {}

    def knopf(self, schluessel: str, text: str, aktion: Callable[[], object] | None = None,
              haupt: bool = False) -> QPushButton:
        k = hauptaktion(text) if haupt else QPushButton(text)
        k.setFocusPolicy(Qt.TabFocus)
        k.clicked.connect(lambda: self._gedrueckt(aktion))
        self.knoepfe_layout.addWidget(k)
        self.knoepfe[schluessel] = k
        return k

    def bild_knopf(self, k: QPushButton) -> QPushButton:
        """Knopf unter dem Text (Ko-fi); schließt den Hinweis ebenfalls."""
        k.clicked.connect(lambda: self._gedrueckt(None))
        self.bildzeile.addWidget(k)
        self.bildzeile.addStretch(1)
        self.knoepfe["bild"] = k
        return k

    def _gedrueckt(self, aktion: Callable[[], object] | None) -> None:
        if aktion is not None:
            aktion()
        if shiboken6.isValid(self):
            self.schliessen()

    def schliessen(self) -> None:
        self.hide()
        self.geschlossen.emit()
        self.deleteLater()


class HinweisStapel(QObject):
    """Hinweise unten rechts über `flaeche` (das zentrale Widget), untereinander mit 8 px Abstand, höchstens
    `HINWEIS_BREITE` breit. `rechts_frei` hält rechts Platz frei (der Inspektor mit seinen Fußknöpfen, etwa „Exportieren“,
    bleibt bedienbar); ist die Fläche dafür zu schmal, rücken die Hinweise an den rechten Rand. Gleiche Art ersetzt den
    alten Hinweis."""

    def __init__(self, flaeche: QWidget, rechts_frei: int = 0) -> None:
        super().__init__(flaeche)
        self.flaeche = flaeche
        self.rechts_frei = rechts_frei
        self.hinweise: list[SchwebenderHinweis] = []
        flaeche.installEventFilter(self)

    def zeigen(self, hinweis: SchwebenderHinweis) -> SchwebenderHinweis:
        alt = self.finden(hinweis.art)
        if alt is not None:
            alt.schliessen()
        hinweis.setParent(self.flaeche)
        hinweis.geschlossen.connect(lambda h=hinweis: self._weg(h))
        self.hinweise.append(hinweis)
        hinweis.show()
        self.anordnen()
        return hinweis

    def finden(self, art: str) -> SchwebenderHinweis | None:
        return next((h for h in self.hinweise if shiboken6.isValid(h) and h.art == art and h.isVisible()), None)

    def sichtbar(self) -> list[SchwebenderHinweis]:
        return [h for h in self.hinweise if shiboken6.isValid(h) and h.isVisible()]

    def _weg(self, hinweis: SchwebenderHinweis) -> None:
        if hinweis in self.hinweise:
            self.hinweise.remove(hinweis)
        self.anordnen()

    def anordnen(self) -> None:
        if not shiboken6.isValid(self.flaeche):
            return
        rechts = RAND + self.rechts_frei
        if self.flaeche.width() - rechts - RAND < 280:              # zu schmal: an den Rand
            rechts = RAND
        frei = max(self.flaeche.width() - rechts - RAND, 120)
        breite = min(HINWEIS_BREITE, frei)
        unten = self.flaeche.height() - UNTEN_FREI
        for h in reversed(self.sichtbar()):
            h.setFixedWidth(breite)
            h.adjustSize()
            hoehe = h.heightForWidth(breite) if h.hasHeightForWidth() else h.sizeHint().height()
            hoehe = max(hoehe, h.minimumSizeHint().height())
            h.setFixedHeight(hoehe)
            unten -= hoehe
            h.move(self.flaeche.width() - rechts - breite, unten)
            h.raise_()
            unten -= 8

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802
        if objekt is self.flaeche and ereignis.type() in (QEvent.Resize, QEvent.Show, QEvent.LayoutRequest):
            self.anordnen()
        return False


# Dialoge

class LizenzenDialog(QDialog):
    def __init__(self, parent: QWidget | None = None, pakete: list[lz.Paket] | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tx("ueber.lizenzen.titel"))
        self.resize(940, 560)
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(20, 18, 20, 16)
        spalte.setSpacing(12)
        einleitung = QLabel(tx("ueber.lizenzen.einleitung"))
        einleitung.setWordWrap(True)
        spalte.addWidget(einleitung)
        self.pakete = pakete if pakete is not None else lz.pakete()
        t = self.tabelle = QTableWidget(len(self.pakete), 4)
        t.setObjectName("lizenztabelle")
        f = {name: stil.css(name) for name in ("panel", "rahmen_feld", "akzent", "auf_akzent", "text")}
        t.setStyleSheet(f"""QTableWidget#lizenztabelle {{ background: {f["panel"]}; color: {f["text"]};
            border: 1px solid {f["rahmen_feld"]}; border-radius: 8px; outline: none; gridline-color: {f["rahmen_feld"]};
            selection-background-color: {f["akzent"]}; selection-color: {f["auf_akzent"]}; }}
            QTableWidget#lizenztabelle::item {{ padding: 0 8px; }}""")
        t.setShowGrid(False)
        t.setHorizontalHeaderLabels([tx("ueber.lizenzen.name"), tx("ueber.lizenzen.version"),
                                     tx("ueber.lizenzen.lizenz"), tx("ueber.lizenzen.link")])
        t.verticalHeader().hide()
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setWordWrap(False)
        for zeile, p in enumerate(self.pakete):
            if p.art == lz.BAUSTEIN:
                name = tx("ueber.lizenzen.baustein", name=p.name, paket=p.paket)
            elif p.art == lz.SCHRIFT:
                name = tx("ueber.lizenzen.schrift", name=p.name)
            else:
                name = p.name
            werte = (name, p.version, p.lizenz or tx("ueber.lizenzen.unbekannt"), p.link)
            for spalte_, wert in enumerate(werte):
                item = QTableWidgetItem(wert)
                if spalte_ == 3:
                    item.setToolTip(tx("ueber.lizenzen.link_tipp"))
                t.setItem(zeile, spalte_, item)
        kopf = t.horizontalHeader()
        for i in range(3):
            kopf.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        kopf.setSectionResizeMode(3, QHeaderView.Stretch)
        t.cellDoubleClicked.connect(self._doppelklick)
        spalte.addWidget(t, 1)
        zeile = QHBoxLayout()
        zeile.addStretch(1)
        self.knopf_schliessen = hauptaktion(tx("ueber.dialog.schliessen"))
        self.knopf_schliessen.clicked.connect(self.accept)
        zeile.addWidget(self.knopf_schliessen)
        spalte.addLayout(zeile)

    def _doppelklick(self, zeile: int, _spalte: int) -> None:
        if 0 <= zeile < len(self.pakete) and self.pakete[zeile].link.startswith("http"):
            link_oeffnen(self.pakete[zeile].link)


class UeberDialog(QDialog):
    """„Über PasstScho“. `pruefer` sucht für „Jetzt suchen“ (für Tests ersetzbar bzw. synchron);
    `lizenzen_zeigen(dialog)` öffnet die Liste (Standard: modal)."""

    def __init__(self, parent: QWidget | None = None, pruefer: Versionspruefer | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tx("ueber.dialog.titel"))
        self.pruefer = pruefer if pruefer is not None else Versionspruefer(self)
        self.pruefer.fertig.connect(self._gefunden)
        self.lizenzen_zeigen: Callable[[QDialog], object] = lambda d: d.exec()
        self.ergebnis: vs.Ergebnis | None = None
        self._warte = False
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(28, 24, 28, 20)
        spalte.setSpacing(10)

        kopf = QHBoxLayout()
        kopf.setSpacing(14)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(56))
        logo.setFixedSize(56, 56)
        kopf.addWidget(logo)
        titel = QVBoxLayout()
        titel.setSpacing(2)
        name = QLabel(programm.NAME)
        name.setObjectName("ueber_name")
        name.setStyleSheet("font-size: 22px; font-weight: 700;")
        titel.addWidget(name)
        self.label_version = QLabel(tx("ueber.dialog.version", version=__version__))
        self.label_version.setProperty("rolle", "gedaempft")
        titel.addWidget(self.label_version)
        kopf.addLayout(titel, 1)
        spalte.addLayout(kopf)
        spalte.addSpacing(6)

        self.label_copyright = QLabel(tx("ueber.dialog.copyright"))
        spalte.addWidget(self.label_copyright)
        lizenz = QLabel(tx("ueber.dialog.lizenz"))
        lizenz.setWordWrap(True)
        spalte.addWidget(lizenz)
        self.link_gpl = _link_label(tx("ueber.dialog.lizenz_link"), GPL_URL)
        self.link_github = _link_label(tx("ueber.dialog.github_link"), GITHUB_URL)
        spalte.addWidget(self.link_gpl)
        spalte.addWidget(self.link_github)
        spalte.addSpacing(6)

        kofi_text = QLabel(tx("ueber.dialog.kofi"))
        kofi_text.setWordWrap(True)
        spalte.addWidget(kofi_text)
        self.knopf_kofi = kofi_knopf()
        zeile = QHBoxLayout()
        zeile.addWidget(self.knopf_kofi)
        zeile.addStretch(1)
        spalte.addLayout(zeile)
        spalte.addSpacing(6)

        self.knopf_suchen = knopf(tx("ueber.dialog.suchen"))
        self.knopf_suchen.setToolTip(tx("ueber.dialog.suchen_tipp"))
        self.knopf_suchen.clicked.connect(self.jetzt_suchen)
        zeile = QHBoxLayout()
        zeile.addWidget(self.knopf_suchen)
        zeile.addStretch(1)
        spalte.addLayout(zeile)
        self.label_ergebnis = QLabel("")
        self.label_ergebnis.setWordWrap(True)
        self.label_ergebnis.hide()
        self.knopf_download = ghost_knopf(tx("ueber.dialog.download"))
        self.knopf_download.hide()
        self.knopf_download.clicked.connect(self._download)
        zeile = QHBoxLayout()
        zeile.addWidget(self.label_ergebnis, 1)
        zeile.addWidget(self.knopf_download)
        spalte.addLayout(zeile)
        spalte.addStretch(1)

        fuss = QHBoxLayout()
        self.knopf_lizenzen = knopf(tx("ueber.dialog.lizenzen"))
        self.knopf_lizenzen.setToolTip(tx("ueber.dialog.lizenzen_tipp"))
        self.knopf_lizenzen.clicked.connect(self.lizenzen_oeffnen)
        fuss.addWidget(self.knopf_lizenzen)
        fuss.addStretch(1)
        self.knopf_schliessen = hauptaktion(tx("ueber.dialog.schliessen"))
        self.knopf_schliessen.clicked.connect(self.accept)
        fuss.addWidget(self.knopf_schliessen)
        spalte.addLayout(fuss)
        self.knopf_schliessen.setDefault(True)
        self.setMinimumWidth(500)

    def jetzt_suchen(self) -> None:
        self._warte = True
        self.label_ergebnis.setText(tx("ueber.dialog.sucht"))
        self.label_ergebnis.show()
        self.knopf_download.hide()
        self.knopf_suchen.setEnabled(False)
        self.adjustSize()
        if not self.pruefer.starten() and not self.pruefer.laeuft:
            self._warte = False
            self.knopf_suchen.setEnabled(True)

    def _gefunden(self, ergebnis: vs.Ergebnis) -> None:
        if not shiboken6.isValid(self) or not self._warte:
            return
        self._warte = False
        self.ergebnis = ergebnis
        self.knopf_suchen.setEnabled(True)
        if ergebnis.status == vs.NEU:
            self.label_ergebnis.setText(tx("ueber.dialog.neu", version=vs.anzeige(ergebnis.version)))
            self.knopf_download.show()
        elif ergebnis.status == vs.AKTUELL:
            self.label_ergebnis.setText(tx("ueber.dialog.aktuell"))
        else:
            self.label_ergebnis.setText(tx("ueber.dialog.nicht_erreichbar"))
        self.label_ergebnis.show()
        self.adjustSize()

    def _download(self) -> None:
        if self.ergebnis is not None and self.ergebnis.url:
            link_oeffnen(self.ergebnis.url)

    def lizenzen_oeffnen(self) -> LizenzenDialog:
        dialog = LizenzenDialog(self)
        self.lizenzen_zeigen(dialog)
        return dialog
