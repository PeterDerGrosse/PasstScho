# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog „Als Standard setzen“ im Einsatz (S93, Block 129).

Je Einstellung eine Zeile mit Kästchen (`EINSATZ_VORGABE_ZEILEN`): Stapellippe, Löcher, Boden,
Taschentiefe, Offset, Fase, Mindeststeg, Rand flacher Einsätze (Block 146, nur bei flachen Einsätzen), Schrift (Ausführung, Tiefe, Höhe und Farbe zusammen, weil sie voneinander
abhängen), Label separat (Block 131), Werkzeuglinie (Schalter, Breite, Abstand, Block 144) und Trennwände (Stärke und Radius, Block 140). Daneben der Wert des Einsatzes
und darunter, wenn der Standard bisher anders war, „bisher …“. Anfangs sind alle Kästchen an. Ausnahme: Unterscheidet
sich die Schrift nur durch die Anpassung an einen einfarbigen Standarddrucker vom gespeicherten Standard, ist die Zeile
Schrift aus (Grund im Tooltip). Ein Bin mit Fächern gibt nur Stapellippe, Löcher, Boden und Trennwände weiter; die
übrigen Zeilen sind gesperrt, mit Grund im Tooltip, und zeigen den Standard, der bleibt. Ohne Fächer ist umgekehrt die
Zeile Trennwände gesperrt. `felder()` liefert die Felder der angehakten Zeilen.

Hilfe-Karten wie in der Seitenleiste, wo es eine gibt (Taschentiefe und Schrift haben keine).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLayout, QVBoxLayout, QWidget

from . import einsatzmodell as em
from . import gridmass as gm
from . import sprache
from .bausteine import ghost_knopf, hauptaktion, knopf
from .gui_hilfekarte import HilfeKarte
from .sprache import tx

# Hilfe-Karte je Zeile; Löcher teilt sich auf Magnete, Schrauben und Lochmuster (eigene Teile der Wertspalte)
_KARTEN = {"lippe": "lippe", "loecher": "magnete", "boden": "boden", "offset": "offset",
           "fase": "fase", "steg": "steg", "label_separat": "label_separat", "trennwand": "trennwand"}


def _zahl(wert: float) -> str:
    return sprache.zahl(float(wert), 1)


def _mm(wert: float) -> str:
    return tx("einsatz.vorgaben.mm", wert=_zahl(wert))


def _an_aus(wert: bool) -> str:
    return tx("einsatz.vorgaben.an") if wert else tx("einsatz.vorgaben.aus")


def loecher_teile(loecher: dict | None) -> list[tuple[str, str]]:
    """Wert der Zeile Löcher in Teilen (Karte, Text): Magnete, Schrauben, Lochmuster; ohne Löcher ein Teil."""
    if not loecher or not (loecher.get("magnete") or loecher.get("schrauben")):
        return [("magnete", tx("einsatz.vorgaben.ohne_loecher"))]
    teile = []
    if loecher.get("magnete"):
        teile.append(("magnete", tx("einsatz.vorgaben.magnete", durchmesser=_zahl(loecher["magnet_durchmesser_mm"]),
                                    tiefe=_zahl(loecher["magnet_tiefe_mm"]))))
        if loecher.get("magnet_art") == gm.MAGNET_EINGEDRUECKT:       # Block 146
            teile.append(("magnete_eingedrueckt", tx("einsatz.magnete.vorgabe_eingedrueckt", boden=_zahl(
                loecher.get("boden_unter_magnet_mm", gm.BODEN_UNTER_EINGEDRUECKT_MM)))))
    if loecher.get("schrauben"):
        teile.append(("schrauben", tx("einsatz.vorgaben.schrauben",
                                      durchmesser=_zahl(loecher["schraube_durchmesser_mm"]),
                                      tiefe=_zahl(loecher["schraube_tiefe_mm"]))))
    ecken = loecher.get("muster") == gm.Lochmuster.ECKEN.value
    schluessel = "einsatz.eigenschaften.ecken_bins" if ecken else "einsatz.eigenschaften.vier_je_einheit"
    teile.append(("lochmuster", tx(schluessel)))
    return teile


def _schrift_text(w: dict) -> str:
    art = w.get("schrift", em.SCHRIFT_VERTIEFT)
    name = {em.SCHRIFT_VERTIEFT: tx("einsatz.schriftbereich.vertieft"),
            em.SCHRIFT_ZWEIFARBIG: tx("einsatz.schriftbereich.zweifarbig_gefuellt_buendig"),
            em.SCHRIFT_ERHABEN: tx("einsatz.schriftbereich.erhaben")}.get(art, art)
    if art == em.SCHRIFT_ERHABEN:
        schluessel = "einsatz.vorgaben.schrift_hoch" + ("_farbig" if w.get("schrift_farbig") else "")
        return tx(schluessel, art=name, hoehe=_zahl(w["schrift_hoehe_mm"]))
    return tx("einsatz.vorgaben.schrift_tief", art=name, tiefe=_zahl(w["schrift_tiefe_mm"]))


def zeile_text(zeile: str, w: dict) -> str:
    """Wert einer Zeile aus den Feldern `w` (wie `einsatzmodell.einsatz_vorgaben_werte`), als ein Text."""
    if zeile == "lippe":
        return _an_aus(w["lippe"])
    if zeile == "loecher":
        return ", ".join(t for _k, t in loecher_teile(w.get("loecher")))
    if zeile == "boden":
        return _mm(w["boden_mm"])
    if zeile == "tiefe":
        return tx("einsatz.eigenschaften.hoehe_1_mm") if w.get("tiefe_mm") is None else _mm(w["tiefe_mm"])
    if zeile in ("offset", "fase", "steg"):
        return _mm(w[f"{zeile}_mm"])
    if zeile == "flach_rand":                        # Block 146: Rand der Automatik bei Bauart flach
        return _mm(w.get("flach_rand_mm", gm.FLACH_RAND_MM))
    if zeile == "label_separat":
        return _an_aus(bool(w.get("label_separat")))
    if zeile == "werkzeuglinie":                     # Block 144
        return tx("einsatz.vorgaben.werkzeuglinie", an=_an_aus(bool(w.get("werkzeuglinie", em.LINIE_STANDARD))),
                  breite=_zahl(w.get("linie_breite_mm", em.LINIE_BREITE_MM)),
                  abstand=_zahl(w.get("linie_abstand_mm", em.LINIE_ABSTAND_MM)))
    if zeile == "trennwand":
        return tx("einsatz.vorgaben.trennwand", staerke=_zahl(w.get("trennwand_mm", gm.TRENNWAND_MM)),
                  radius=_zahl(w.get("trennwand_radius_mm", 0.0)))
    return _schrift_text(w)


def zeile_name(zeile: str) -> str:
    return {"lippe": tx("einsatz.eigenschaften.stapellippe"), "loecher": tx("einsatz.eigenschaften.loecher"),
            "boden": tx("einsatz.eigenschaften.boden"),
            "tiefe": tx("einsatz.eigenschaften.taschentiefe"), "offset": tx("einsatz.eigenschaften.offset"),
            "fase": tx("einsatz.eigenschaften.fase"), "steg": tx("einsatz.eigenschaften.mindeststeg"),
            "schrift": tx("einsatz.vorgaben.schrift"), "label_separat": tx("einsatz.vorgaben.label_separat"),
            "trennwand": tx("einsatz.trennwand.waende"), "werkzeuglinie": tx("einsatz.werkzeuglinie.titel"),
            "flach_rand": tx("einsatz.flach.rand_vorgabe")}[zeile]


class VorgabenDialog(QDialog):
    """Auswahl, welche Einstellungen von `einsatz` Standard werden. `stand`: der bisherige Standard Feld
    für Feld (`einsatzmodell.einsatz_vorgaben_stand`), für „bisher …“ und die gesperrten Zeilen eines Bins mit
    Fächern."""

    def __init__(self, eltern: QWidget | None, einsatz: em.Einsatz, stand: dict | None = None) -> None:
        super().__init__(eltern)
        self.setWindowTitle(tx("einsatz.vorgaben.titel"))
        stand = em.einsatz_vorgaben_stand() if stand is None else stand
        werte = em.einsatz_vorgaben_werte(einsatz)
        erlaubt = set(em.einsatz_vorgaben_felder(einsatz))
        # Schrift nur an den einfarbigen Drucker angepasst (Block 129): anfangs nicht angehakt
        schrift_felder = dict(em.EINSATZ_VORGABE_ZEILEN)["schrift"]
        einfarbig = em.einsatz_vorgaben_einfarbig(stand)
        schrift_angepasst = (all(werte.get(f) == einfarbig.get(f) for f in schrift_felder)
                             and any(werte.get(f) != stand.get(f) for f in schrift_felder))
        spalte = QVBoxLayout(self)
        spalte.setSpacing(12)
        spalte.setSizeConstraint(QLayout.SetMinimumSize)   # nie kleiner als der Inhalt, auch mit Umbruch oben
        erklaerung = QLabel(tx("einsatz.vorgaben.erklaerung"))
        erklaerung.setWordWrap(True)
        spalte.addWidget(erklaerung)
        raster = QGridLayout()
        raster.setHorizontalSpacing(16)
        raster.setVerticalSpacing(8)
        spalte.addLayout(raster)
        self.kaestchen: dict[str, QCheckBox] = {}
        self.wert_labels: dict[str, list[QLabel]] = {}
        self.bisher_labels: dict[str, QLabel] = {}
        self._felder = dict(em.EINSATZ_VORGABE_ZEILEN)
        self.hilfekarte = HilfeKarte(self)
        for i, (zeile, felder) in enumerate(em.EINSATZ_VORGABE_ZEILEN):
            if zeile == "flach_rand" and not einsatz.flach:     # nur bei flachen Einsätzen (Block 146)
                continue
            frei = all(f in erlaubt for f in felder)
            quelle = werte if frei else stand
            k = QCheckBox(zeile_name(zeile))
            k.setChecked(frei and not (zeile == "schrift" and schrift_angepasst))
            k.setEnabled(frei)
            if frei and zeile == "schrift" and schrift_angepasst:
                k.setToolTip(tx("einsatz.vorgaben.schrift_einfarbig_tipp"))
            k.toggled.connect(lambda _an: self._aktualisieren())
            self.kaestchen[zeile] = k
            raster.addWidget(k, i, 0, Qt.AlignTop)
            if zeile == "loecher":
                teile = loecher_teile(quelle.get("loecher"))
            else:
                teile = [(_KARTEN.get(zeile), zeile_text(zeile, quelle))]
            box = QVBoxLayout()
            box.setSpacing(2)
            labels = []
            for _karte, text in teile:
                lab = QLabel(text)
                lab.setEnabled(frei)
                if not frei:                    # gesperrt: der Standard, der bleibt, gedämpft
                    lab.setProperty("rolle", "gedaempft")
                if not labels:                  # erste Wertzeile auf Höhe des Kästchens
                    lab.setMinimumHeight(k.sizeHint().height())
                    lab.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                box.addWidget(lab)
                labels.append(lab)
            self.wert_labels[zeile] = labels
            # „bisher …“ unter dem Wert, gedämpft, nur wenn der Standard anders war
            bisher = QLabel("")
            bisher.setProperty("rolle", "gedaempft")
            if frei and zeile_text(zeile, werte) != zeile_text(zeile, stand):
                bisher.setText(tx("einsatz.vorgaben.bisher", wert=zeile_text(zeile, stand)))
            bisher.setVisible(bool(bisher.text()))
            box.addWidget(bisher)
            self.bisher_labels[zeile] = bisher
            raster.addLayout(box, i, 1)
            if not frei:
                grund = tx("einsatz.vorgaben.gesperrt_faecher_tipp" if einsatz.faecher is not None
                           else "einsatz.vorgaben.gesperrt_ohne_faecher_tipp")
                for w in (k, *labels):
                    w.setToolTip(grund)
            karte = _KARTEN.get(zeile)
            if karte is not None:
                self.hilfekarte.anmelden(karte, k, *([] if zeile == "loecher" else labels))
            if zeile == "loecher":
                for (karte_teil, _t), lab in zip(teile, labels):
                    self.hilfekarte.anmelden(karte_teil, lab)
        raster.setColumnStretch(1, 1)

        fuss = QHBoxLayout()
        fuss.setSpacing(8)
        self.knopf_alle = ghost_knopf(tx("einsatz.vorgaben.alle"))
        self.knopf_alle.clicked.connect(lambda: self._alle_setzen(True))
        self.knopf_keine = ghost_knopf(tx("einsatz.vorgaben.keine"))
        self.knopf_keine.clicked.connect(lambda: self._alle_setzen(False))
        self.knopf_abbrechen = knopf(tx("einsatz.vorgaben.abbrechen"))
        self.knopf_abbrechen.clicked.connect(self.reject)
        self.knopf_uebernehmen = hauptaktion(tx("einsatz.vorgaben.uebernehmen"))
        self.knopf_uebernehmen.clicked.connect(self.accept)
        fuss.addWidget(self.knopf_alle)
        fuss.addWidget(self.knopf_keine)
        fuss.addStretch(1)
        fuss.addWidget(self.knopf_abbrechen)
        fuss.addWidget(self.knopf_uebernehmen)
        spalte.addLayout(fuss)
        # Enter übernimmt, Esc bricht ab; erst mit dem Dialog als Vorfahr (wie im Optionen-Dialog)
        self.knopf_uebernehmen.setDefault(True)
        self._aktualisieren()
        # Die Erklärung bricht um, SetMinimumSize rechnet aber ohne heightForWidth: Der Dialog war um die zweite Zeile
        # zu niedrig, und die fehlte der Zeile Löcher („Magnete …“ überdeckte „Schrauben …“, Block 132 Spur C).
        # Deshalb die Höhe bei der schmalsten möglichen Breite fest; erst nach dem Stil, der die Schrift setzt.
        self.ensurePolished()
        rand = spalte.contentsMargins()
        erklaerung.setMinimumHeight(erklaerung.heightForWidth(
            spalte.totalMinimumSize().width() - rand.left() - rand.right()))

    def _alle_setzen(self, an: bool) -> None:
        for k in self.kaestchen.values():
            if k.isEnabled():
                k.setChecked(an)

    def _aktualisieren(self) -> None:
        self.knopf_uebernehmen.setEnabled(any(k.isChecked() for k in self.kaestchen.values()))

    def felder(self) -> tuple[str, ...]:
        """Felder der angehakten, freien Zeilen (aus EINSATZ_VORGABE_ALLE)."""
        return tuple(f for zeile, k in self.kaestchen.items() if k.isEnabled() and k.isChecked()
                     for f in self._felder[zeile])


def vorgaben_dialog(eltern: QWidget | None, einsatz: em.Einsatz) -> tuple[str, ...] | None:
    """Dialog zeigen; die gewählten Felder oder None (abgebrochen)."""
    d = VorgabenDialog(eltern, einsatz)
    try:
        return d.felder() if d.exec() == QDialog.Accepted else None
    finally:
        d.deleteLater()
