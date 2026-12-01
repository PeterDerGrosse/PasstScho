# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 126: kurze Tooltips (Lastenheft UI14) und Hilfe-Karten statt Tooltips (UI9).

Ein Tooltip nennt in einer Zeile mit höchstens 90 Zeichen (Deutsch), was das Element tut, und die Taste. Gesammelt
wird über die echte Oberfläche (`fensterpruefung.tooltips_oberflaeche`): alle Seiten, Auswahl-Seiten mit echten
Elementen, Listen, Szenen, Kontextmenü-Aktionen und die Dialoge, die die Oberfläche öffnet. Der Optionen-Dialog hat
seine eigene Prüfung.

Ausnahmen (UI14): der volle Text eines gekürzten Labels (KurzLabel, Statustext), der Grund einer Sperre und
dynamische Inhalte (Pfad, Infos und Befunde eines Elements). Jede Ausnahme steht unten mit Grund."""
import fnmatch
import os
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QHelpEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QToolTip, QVBoxLayout, QWidget

from fensterpruefung import TOOLTIP_MAX, tooltip_zu_lang, tooltips_oberflaeche, tooltips_sammeln, widget_pfad
from werkzeugkontur import drucker as dr
from werkzeugkontur import gui_einsatz
from werkzeugkontur import gui_hilfekarte as hk
from werkzeugkontur import pipeline
from werkzeugkontur.bausteine import KurzLabel
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.sprache import tx

# Kennung (fnmatch-Muster, „[[]“ steht für eine eckige Klammer) → Grund. Klein halten; neue Einträge nur mit Grund
# nach UI14.
AUSNAHMEN = {
    "*label_datei": "voller Pfad des geöffneten Fotos (dynamisch)",
    "*{TextItem}": "Infos des Texts in der Draufsicht mit den Befunden der Prüfung (dynamisch, je Befund eine Zeile)",
    "*{CodeItem}": "Infos des Codes in der Draufsicht mit den Befunden der Prüfung (dynamisch, je Befund eine Zeile)",
    "*{LinieItem}": "Infos der Schnittlinie in der Draufsicht: Werkzeug, Ausrichtung und Länge (dynamisch, zwei Zeilen)",
    "Dialog KatalogDialog: kategorienliste[*": "Pfad der geladenen Katalogdatei (dynamisch)",
}
# Ausnahmen, die nur je nach Zustand etwas treffen (geladene Kataloge hängen von der Umgebung ab)
NICHT_IMMER = {"Dialog KatalogDialog: kategorienliste[*"}


def _sperrgruende() -> dict[str, str]:
    """Texte, die als Grund einer Sperre stehen dürfen, auch wenn sie länger sind (UI14)."""
    return {gui_einsatz.faecher_gesperrt(): "Grund der Sperre bei einem Bin mit Fächern (_faecher_sperren)",
            tx("einsatz.farbboden_sperren.druckt_einfarbig_kurz", name=dr.PRUSA_MK3S.anzeige):
                "einfarbiger Standarddrucker sperrt „Taschenboden zweifarbig“ (_farbboden_sperren)"}


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _fenster(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    bib.speichern(Eintrag("Messschieber", _rechteck(238, 77), "Messzeug", hoehe_mm=16.0, kennung="mess"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1440, 900)
    f.show()
    QApplication.processEvents()
    return f


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = _fenster(tmp_path)
    yield f
    f.einsatz_ansicht.hilfekarte.schliessen()
    f.close()


def _volltext_labels(wurzel: QWidget) -> set[str]:
    """Kennungen der Labels, deren Tooltip der volle Text des gekürzten Labels ist (KurzLabel, Statustext)."""
    return {widget_pfad(w, wurzel) for w in wurzel.findChildren(KurzLabel)}


def befunde(tooltips: dict[str, str], ausnahmen: dict[str, str] = AUSNAHMEN, volltext: set[str] = frozenset(),
            sperrgruende: dict[str, str] | None = None) -> list[str]:
    """Tooltips über TOOLTIP_MAX Zeichen oder mit Zeilenumbruch, ohne die Ausnahmen; lesbar mit Länge und Anfang."""
    sperrgruende = _sperrgruende() if sperrgruende is None else sperrgruende
    zu_lang = []
    for kennung, text in sorted(tooltips.items()):
        if not tooltip_zu_lang(text) or kennung in volltext or text in sperrgruende:
            continue
        if any(fnmatch.fnmatchcase(kennung, m) for m in ausnahmen):
            continue
        zu_lang.append(f"{len(text)} Zeichen{' mehrzeilig' if chr(10) in text else ''}: {kennung}: {text[:70]!r}")
    return zu_lang


def test_alle_tooltips_kurz(fenster, beispielbild_kopie):
    alle = tooltips_oberflaeche(fenster, "mess", beispielbild_kopie)
    assert len(alle) > 300                                     # die Sammlung erreicht wirklich alle Seiten
    assert any(k.startswith("Dialog ExportDialog: ") for k in alle)
    assert any(k.startswith("Dialog UebernahmeDialog: ") for k in alle)
    assert any(k.startswith("Dialog RasterDialog: ") for k in alle)
    assert any(k.startswith("Dialog KatalogDialog: ") for k in alle)
    assert any(k.startswith("Dialog VorgabenDialog: ") for k in alle)   # gesperrte Zeilen beim Bin mit Fächern
    assert any(k.endswith("{FormItem}") for k in alle) and any(t == gui_einsatz.faecher_gesperrt()
                                                              for t in alle.values())
    for teil in ("{ZoneItem}", "verwendetin["):
        assert any(teil in k for k in alle), teil              # Listen mit Einträgen und eine echte Zone erreicht
    # Einträge mit Vorschau-Karte haben keinen Tooltip mehr, ihr Inhalt steht in der Karte (Block 130, S97)
    for teil in ("vorratliste0[", "vorratliste1[", "einsatzliste[", "schubladenbaum[", "bibliotheksliste[",
                 "schubladeninhalt["):
        assert not any(teil in k for k in alle), teil
    volltext = _volltext_labels(fenster)
    fehler = befunde(alle, volltext=volltext)
    assert not fehler, f"{len(fehler)} Tooltips über {TOOLTIP_MAX} Zeichen (UI14):\n" + "\n".join(fehler)
    # jede Ausnahme wird gebraucht (sonst gehört sie weg)
    for muster in AUSNAHMEN.keys() - NICHT_IMMER:
        assert any(fnmatch.fnmatchcase(k, muster) for k in alle), f"Ausnahme {muster} trifft nichts"
    # Gegenprobe: ein langer Tooltip in der echten Oberfläche fällt auf
    knopf = fenster.einsatz_ansicht.knopf_export
    knopf.setToolTip("Exportieren: " + "sehr lange Erklärung, " * 5)
    fehler = befunde(dict(tooltips_sammeln(fenster)), volltext=volltext)
    assert len(fehler) == 1 and widget_pfad(knopf, fenster) in fehler[0]


def test_gegenprobe_ohne_fenster(app):
    w = QWidget()
    lay = QVBoxLayout(w)
    kurz, lang, zwei = QPushButton("a"), QPushButton("b"), QPushButton("c")
    for k in (kurz, lang, zwei):
        lay.addWidget(k)
    kurz.setToolTip("Kreis aufziehen (K)")
    lang.setToolTip("x" * (TOOLTIP_MAX + 1))
    zwei.setToolTip("erste Zeile<br>zweite Zeile")              # HTML-Umbruch zählt als Zeile
    gefunden = befunde(dict(tooltips_sammeln(w)), ausnahmen={}, sperrgruende={})
    assert len(gefunden) == 2 and "91 Zeichen" in "".join(gefunden) and "mehrzeilig" in "".join(gefunden)
    assert befunde({"label_datei": "x" * 200}) == []           # Ausnahme greift
    w.deleteLater()


# Hilfe-Karte statt Tooltip (UI9, Block 126)

def _tip_weg() -> None:
    """Tooltip schließen und warten, bis er wirklich weg ist (Qt blendet ihn verzögert aus)."""
    QToolTip.hideText()
    for _ in range(100):
        if not QToolTip.isVisible():
            return
        QTest.qWait(20)


def _tooltip_ereignis(widget) -> str | None:
    """Tooltip-Ereignis wie von Qt an das Widget schicken (über QApplication.notify, also durch die Filter); der
    gezeigte Text oder None. Dass die Tooltip-Uhr von Qt das Ereignis auch an gesperrte Widgets schickt, ist mit
    echter Maus offscreen nachgeprüft (Block 126); als Test hing das am aktiven Fenster und schwankte in der Suite."""
    _tip_weg()
    mitte = widget.rect().center()
    QApplication.sendEvent(widget, QHelpEvent(QEvent.ToolTip, mitte, widget.mapToGlobal(mitte)))
    text = QToolTip.text() if QToolTip.isVisible() else None
    _tip_weg()
    return text


def _einsatz(fenster):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    fenster.activateWindow()
    QApplication.processEvents()
    return fenster.einsatz_ansicht


def test_ruhezeit_eine_sekunde():
    assert hk.RUHE_MS == 1000 and hk.SCHLEIFE_MS == 3200


def test_kein_tooltip_ueber_freiem_eintrag_mit_karte(fenster):
    a = _einsatz(fenster)
    knopf = a.knopf_text
    assert id(knopf) in a.hilfekarte._widgets and knopf.isEnabled() and knopf.toolTip()
    assert _tooltip_ereignis(knopf) is None
    # Gegenprobe: dasselbe Widget ohne Anmeldung zeigt seinen Tooltip, ein nicht angemeldetes daneben auch
    knopf.removeEventFilter(a.hilfekarte)
    assert _tooltip_ereignis(knopf) == knopf.toolTip()
    knopf.installEventFilter(a.hilfekarte)
    assert id(a.knopf_export) not in a.hilfekarte._widgets
    assert _tooltip_ereignis(a.knopf_export) == a.knopf_export.toolTip()


def _bin_mit_faechern(a):
    a.rueckfrage = lambda *_a: True
    assert a.standardbin_neu({"breite": 3, "tiefe": 2, "hoehe": 6, "faecher_x": 2, "faecher_y": 2}, fragen=False)
    QApplication.processEvents()


def test_gesperrter_eintrag_zeigt_grund_und_danach_den_kurzen_tooltip(fenster):
    a = _einsatz(fenster)
    # Block 136: Formen sind im Bin mit Fächern frei, die Griffmulde bleibt gesperrt
    knopf = a.knopf_mulde
    kurz = knopf.toolTip()
    assert kurz.startswith("Griffmulde")
    _bin_mit_faechern(a)
    assert a.knoepfe_form[gui_einsatz.em.FORM_KREIS].isEnabled()
    assert not knopf.isEnabled() and id(knopf) in a.hilfekarte._widgets
    assert _tooltip_ereignis(knopf) == gui_einsatz.faecher_gesperrt()
    a.neu(fragen=False)                                                # Einsatz ohne Fächer: entsperrt
    QApplication.processEvents()
    assert knopf.isEnabled() and knopf.toolTip() == kurz and not tooltip_zu_lang(kurz)
    assert _tooltip_ereignis(knopf) is None


def test_statuszeile_zeigt_die_schritte_des_werkzeugs(fenster):
    """Was früher im Tooltip der Zeichenwerkzeuge stand, steht beim laufenden Werkzeug in der Statuszeile."""
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    v = a.draufsicht
    erwartet = {
        a.knopf_mulde: "Alt+Klick auf eine Mulde greift das Werkzeug darunter",
        a.knoepfe_form[gui_einsatz.em.FORM_KREIS]: "Klick setzt Ø 10,0 mm",
        a.knoepfe_form[gui_einsatz.em.FORM_RECHTECK]: "von Ecke zu Ecke ziehen",
        a.knoepfe_form[gui_einsatz.em.FORM_LANGLOCH]: "Mitte über einem Werkzeug: hängt daran",
        a.knoepfe_form[gui_einsatz.em.FORM_SECHSKANT]: "SW 6,35 mm",
        a.knopf_linie: "Doppelklick, Enter oder Rechtsklick beendet, Esc bricht ab",
        a.knopf_text: "trägt er den Namen des Werkzeugs",
        a.knopf_code: "Data-Matrix-Code",
    }
    for knopf, teil in erwartet.items():
        knopf.click()
        QApplication.processEvents()
        assert teil in a.letzte_meldung, (knopf.toolTip(), a.letzte_meldung)
        assert len(knopf.toolTip()) <= TOOLTIP_MAX
        # eine Live-Meldung löscht die Schritte nicht: danach kommen sie zurück
        a._melden("")
        assert teil in a.letzte_meldung
    a.knopf_auswahl.click()
    QApplication.processEvents()
    assert a.letzte_meldung == "" and not v.linien_modus
    # Wand (Bin mit Fächern): die Schritte bleiben hinter dem Etikett beim Überfahren eines Fachs stehen
    _bin_mit_faechern(a)
    a.knoepfe_wand[gui_einsatz.sp.X].click()
    QApplication.processEvents()
    assert "in ein Fach klicken" in a.letzte_meldung and "Alt: frei" in a.letzte_meldung
    v.wand_hinweis.emit("links 30 mm | rechts 40 mm")
    assert a.letzte_meldung.startswith("links 30 mm") and "Alt: frei" in a.letzte_meldung


def test_unterseite_behaelt_ihren_tooltip(fenster):
    """Die Auswahl der Unterseite gehört nicht zur Karte „Überstand“, die Fuß und flach nicht erklärt."""
    a = _einsatz(fenster)
    for auswahl in a.auswahl_unterseite.values():
        assert id(auswahl) not in a.hilfekarte._widgets
        assert "Stützen" in auswahl.toolTip() and not tooltip_zu_lang(auswahl.toolTip())
    a.felder_ueberstand["vorne"].setValue(5.0)
    a.inspektor_reiter.gewaehlt.emit(0)
    a.gruppen["ueberstand"].setAufgeklappt(True, merken=False)
    QApplication.processEvents()
    auswahl = a.auswahl_unterseite["vorne"]
    a.inspektor.scroll.ensureWidgetVisible(auswahl, 0, 40)
    QApplication.processEvents()
    assert auswahl.isEnabled() and not auswahl.visibleRegion().isEmpty()
    assert a.hilfekarte.zeile_unter(auswahl.mapToGlobal(auswahl.rect().center())) is None   # keine Karte darüber
    feld = a.felder_ueberstand["vorne"]
    assert a.hilfekarte.zeile_unter(feld.mapToGlobal(feld.rect().center())) == "ueberstand"
    assert _tooltip_ereignis(auswahl) == auswahl.toolTip()


def test_planer_meldet_die_schritte_des_werkzeugs(fenster):
    from werkzeugkontur import gui_schublade as gs
    from werkzeugkontur.gui import REITER_SCHUBLADEN
    fenster.bereich_setzen(1)
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    kennung = fenster.schubladen_ansicht.neue_schublade("Werkstatt", 1)
    fenster.schubladen_ansicht.innenmass_setzen(kennung, 510.0, 335.0, 100.0)
    p = fenster.schublade_ansicht
    assert fenster.schublade_planen(kennung)
    QApplication.processEvents()
    assert p.werkzeug_knoepfe[gs.WAND].isEnabled()
    p.werkzeug_knoepfe[gs.WAND].click()
    assert "Senkrecht" in p.letzte_meldung and "ganze Einheiten" in p.letzte_meldung
    p.werkzeug_knoepfe[gs.AUSWAHL].click()
    assert "Alt: ohne Rasten" in p.letzte_meldung and "Doppelklick" in p.letzte_meldung
    p.werkzeug_knoepfe[gs.UMSCHALTEN].click()
    assert "Gridfinity und frei" in p.letzte_meldung
    for knopf in p.werkzeug_knoepfe.values():
        assert not tooltip_zu_lang(knopf.toolTip())
    # Esc springt auf „Auswählen“: dessen Schritte ersetzen die des alten Werkzeugs
    p.werkzeug_knoepfe[gs.WAND].click()
    p._esc()
    assert p.werkzeug == gs.AUSWAHL and p.letzte_meldung == p._modus_status() and "Alt: ohne Rasten" in p.letzte_meldung
    # per Taste wie per Knopf
    p.werkzeug_setzen(gs.UMSCHALTEN)                                    # ohne Meldung, die Schritte stehen: wechseln mit
    assert "Gridfinity und frei" in p.letzte_meldung
    QTest.keyClick(p.sicht, Qt.Key_W)
    QApplication.processEvents()
    assert p.werkzeug == gs.WAND and "ganze Einheiten" in p.letzte_meldung
    # eine Meldung (Ergebnis) bleibt beim Esc stehen, eine Live-Meldung macht nach LIVE_MS den Schritten Platz
    p._melden("Ergebnis")
    p._esc()
    assert p.letzte_meldung == "Ergebnis"
    p._melden_live("links 30 | rechts 40")
    p._live_zurueck("links 30 | rechts 40")
    assert p.letzte_meldung == p._modus_status()
    # Feld umschalten: das Werkzeug bleibt, nach der Meldung kommen seine Schritte zurück
    p.werkzeug_knoepfe[gs.UMSCHALTEN].click()
    feld = p.plan.felder()[0].id
    assert p.feld_umschalten(feld)
    jetzt = p.letzte_meldung
    assert jetzt != p._modus_status()
    p._live_zurueck(jetzt)
    assert "Gridfinity und frei" in p.letzte_meldung
    assert p.speichern()                                                # sonst fragt das Schließen nach
    p._melden_live("etwas")
    p._melden("neuer")                                                  # inzwischen kam eine andere Meldung
    p._live_zurueck("etwas")
    assert p.letzte_meldung == "neuer"


def test_planer_zeigt_nach_dem_oeffnen_die_schritte(fenster, monkeypatch):
    from werkzeugkontur import gui_schublade as gs
    from werkzeugkontur.gui import REITER_SCHUBLADEN
    monkeypatch.setattr(gs, "LIVE_MS", 30)
    fenster.bereich_setzen(1)
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    kennung = fenster.schubladen_ansicht.neue_schublade("Werkstatt", 1)
    fenster.schubladen_ansicht.innenmass_setzen(kennung, 510.0, 335.0, 100.0)
    p = fenster.schublade_ansicht
    assert fenster.schublade_planen(kennung)
    assert "geöffnet" in p.letzte_meldung
    QTest.qWait(150)
    assert p.letzte_meldung == p._modus_status() and p.letzte_meldung.startswith("Auswählen:")


def test_hilfekarte_titel_nennt_die_taste(app):
    for schluessel, taste in (("kreis", "K"), ("rechteck", "E"), ("langloch", "O"), ("sechskant", "H"),
                              ("schnitt", "L"), ("griffmulde", "G"), ("text", "T"), ("code", "D")):
        assert hk.KARTEN[schluessel].titel.endswith(f"({taste})"), schluessel


# Statuszeile: der ganze Text steht bei kleinster Fensterbreite (Block 126, Nacharbeit)

RESERVE = 1.3       # Luft für Übersetzungen (Französisch, Spanisch sind gut ein Viertel länger)


def _statuszeile_passt(fenster, beschreibung: str) -> str:
    """Den sichtbaren Text des Status-Labels prüfen (nicht letzte_meldung): nicht gekürzt, mit Reserve."""
    QApplication.processEvents()
    label = fenster.statusBar().text
    text = label.text()
    assert text, beschreibung
    breite = label.fontMetrics().horizontalAdvance(text)
    assert not label.gekuerzt(), f"{beschreibung}: gekürzt: {text!r}"
    assert breite * RESERVE <= label.contentsRect().width(),         f"{beschreibung}: {breite} px × {RESERVE} > {label.contentsRect().width()} px: {text!r}"
    return text


def test_statuszeile_ganz_sichtbar_bei_kleinster_breite(fenster, beispielbild_kopie):
    from fensterpruefung import mindestbreite_hauptfenster
    from werkzeugkontur import gui_schublade as gs
    from werkzeugkontur.gui import REITER_SCHUBLADEN, Modus
    fenster.resize(mindestbreite_hauptfenster(fenster), 900)
    QApplication.processEvents()
    a = _einsatz(fenster)
    v = a.draufsicht
    knoepfe = {"Griffmulde": a.knopf_mulde, "Schnittlinie": a.knopf_linie, "Text": a.knopf_text,
               "Code": a.knopf_code}
    knoepfe.update({f"Form {f}": k for f, k in a.knoepfe_form.items()})
    for name, knopf in knoepfe.items():
        knopf.click()
        assert _statuszeile_passt(fenster, name) == a._modus_status()
        a.knopf_auswahl.click()
    _bin_mit_faechern(a)
    for achse, knopf in a.knoepfe_wand.items():
        knopf.click()
        assert _statuszeile_passt(fenster, f"Wand {achse}") == a._modus_status()
        v.wand_hinweis.emit("links 123,4 mm | rechts 123,4 mm (rastet auf Teilung)")
        _statuszeile_passt(fenster, f"Wand {achse} beim Überfahren")
        a.knopf_auswahl.click()
    plan = a.plan_aktuell()
    gesehen = []
    for lage in plan.waende():                                         # alle drei Fassungen: ganz, Stück, fluchtend
        a.wand_waehlen(lage.id, einzeln=True)
        gesehen.append(_statuszeile_passt(fenster, f"gewählte Wand {lage.id}, ein Stück"))
        a.wand_waehlen(lage.id)
        gesehen.append(_statuszeile_passt(fenster, f"gewählte Wand {lage.id}"))
    assert any("Stück von" in t for t in gesehen) and any("fluchtende" in t for t in gesehen), gesehen
    # Erfassung
    fenster.bereich_setzen(0)
    fenster.bild_laden(beispielbild_kopie)
    for modus in Modus:
        fenster.modus_setzen(modus)
        _statuszeile_passt(fenster, f"Erfassung {modus}")
    # Planer
    fenster.bereich_setzen(1)
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    kennung = fenster.schubladen_ansicht.neue_schublade("Werkstatt", 1)
    fenster.schubladen_ansicht.innenmass_setzen(kennung, 510.0, 335.0, 100.0)
    p = fenster.schublade_ansicht
    assert fenster.schublade_planen(kennung)
    for art, knopf in p.werkzeug_knoepfe.items():
        knopf.click()
        assert _statuszeile_passt(fenster, f"Planer {art}") == p._modus_status()


# Sperrgründe und Platzhalter

def test_gesperrtes_drehfeld_zeigt_den_grund_auch_ueber_dem_eingabefeld(fenster):
    """Die Maus liegt über dem Eingabefeld im Drehfeld, nicht über dem Drehfeld selbst: Das Ereignis geht vom
    gesperrten Kind an das gesperrte Feld weiter und zeigt den Grund."""
    a = _einsatz(fenster)
    _bin_mit_faechern(a)
    feld = a.feld_offset
    eingabe = feld.lineEdit()
    assert not feld.isEnabled() and id(eingabe) in a.hilfekarte._widgets
    assert _tooltip_ereignis(eingabe) == gui_einsatz.faecher_gesperrt()
    a.neu(fragen=False)
    QApplication.processEvents()
    assert feld.isEnabled() and _tooltip_ereignis(eingabe) is None    # frei: Karte statt Tooltip


def test_einfarbiger_drucker_sperrt_den_farbboden_mit_grund(fenster):
    a = _einsatz(fenster)
    a.drucker_setzen(dr.PRUSA_MK3S)
    QApplication.processEvents()
    # Block 131: nur „mitgedruckt“ ist gesperrt, mit Grund am Eintrag; die Auswahl selbst bleibt frei (Einlage) und
    # zeigt als Zeile mit Hilfe-Karte keinen Tooltip; Spiel und „Zapfen automatisch“ nennen ohne Einlage den Grund
    k = a.auswahl_farbboden
    grund = k.model().item(k.findData("zweifarbig")).toolTip()
    assert not k.model().item(k.findData("zweifarbig")).isEnabled() and grund in _sperrgruende()
    assert dr.PRUSA_MK3S.anzeige in grund
    assert k.isEnabled() and _tooltip_ereignis(k) is None
    assert not a.feld_spiel.isEnabled() and _tooltip_ereignis(a.knopf_zapfen_auto) == a.knopf_zapfen_auto.toolTip()
    assert len(a.knopf_zapfen_auto.toolTip()) <= 90
    assert not befunde(dict(tooltips_sammeln(a)), volltext=_volltext_labels(a))


# realistische Werte für Platzhalter in Tooltips: Namen und Dateien lang, Seiten und Zahlen kurz
PLATZHALTER = {
    "name": "Drehmomentschlüssel 1/2 Zoll 40", "kennung": "drehmomentschluessel-12-zoll-40",
    "datei": "Werkstatt Schublade 3 links.3mf", "drucker": "Bambu Lab H2D (zwei Düsen)", "slicer": "Bambu Studio",
    "ordner": "D:/Werkstatt/Einsätze/Druckauftrag 12", "tags": "Messzeug, Präzision, Werkstatt",
    "seite": "hinten", "wand": "Senkrechte Wand", "masse": "238,0 × 77,0 mm", "hoehe": "16,0 mm",
    "feld": "Kantenglättung", "breite": "10", "tiefe": "10", "mass": "510,0", "tiefe_ohne_hoehe": "12,5",
}


def _de_tooltip_texte() -> dict[str, str]:
    """Alle deutschen Tooltip-Texte mit Platzhaltern (Schlüssel auf …tipp oder tooltip), ohne die Optionen."""
    import tomllib
    from pathlib import Path

    import werkzeugkontur

    def flach(tabelle, vorne=""):
        for k, v in tabelle.items():
            if isinstance(v, dict) and not (v and set(v) <= {"zero", "one", "two", "few", "many", "other"}):
                yield from flach(v, f"{vorne}{k}.")
            else:
                yield f"{vorne}{k}", v

    texte = {}
    for datei in sorted((Path(werkzeugkontur.__file__).parent / "sprachen" / "de").glob("*.toml")):
        if datei.stem == "optionen":                                # eigene Prüfung im Optionen-Dialog
            continue
        for schluessel, wert in flach(tomllib.loads(datei.read_text(encoding="utf-8")), f"{datei.stem}."):
            letzter = schluessel.rsplit(".", 1)[-1]
            if ("tipp" in letzter or letzter == "tooltip") and re.search(r"\{\w+\}", str(wert)):
                texte[schluessel] = wert
    return texte


def test_tooltips_mit_platzhaltern_bleiben_kurz():
    """Platzhalter mit langen, echten Werten füllen: Auch dann höchstens 90 Zeichen in einer Zeile."""
    texte = _de_tooltip_texte()
    assert "erfassung.fuss.ersetzt_tipp" in texte and len(texte) > 10
    zu_lang = []
    for schluessel in texte:
        werte = {k: PLATZHALTER.get(k, "x" * 8) for k in re.findall(r"\{(\w+)\}", str(texte[schluessel]))}
        for n in (1, 7):
            text = tx(schluessel, n=n, **werte)
            if tooltip_zu_lang(text):
                zu_lang.append(f"{len(text)}: {schluessel}: {text}")
    assert not zu_lang, chr(10).join(zu_lang)


def test_sperrgrund_einfarbig_kurz_mit_mk3s():
    """Block 129: Grund der Sperre am Kästchen „zweifarbig“ und an „Farbiger Boden“ einer Form passt auch mit dem
    Namen des MK3S in eine Zeile."""
    text = tx("einsatz.farbboden_sperren.druckt_einfarbig_kurz", name=dr.PRUSA_MK3S.anzeige)
    assert len(text) <= TOOLTIP_MAX and "\n" not in text and dr.PRUSA_MK3S.anzeige in text
