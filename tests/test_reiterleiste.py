# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 75: gemeinsame Leiste in allen Reitern der Bibliotheken (Lastenheft der Suite S81, S84, S85)."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QPushButton

from werkzeugkontur import drucken, gui_exportdialog
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.ablage import Ablage
from werkzeugkontur.bausteine import BREITE_INSPEKTOR, inhalt_breite_ok
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.drucker import Drucker
from werkzeugkontur.einsatzmodell import Druckbett
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui_bibliothek import BibliothekAnsicht
from werkzeugkontur.gui_einsaetze import EinsaetzeAnsicht
from werkzeugkontur.gui_exportdialog import ExportWahl
from werkzeugkontur.gui_schubladen import SchubladenAnsicht
from werkzeugkontur.schubladen import Schublade
from werkzeugkontur.stil import HOEHE_BEDIENELEMENT, HOEHE_HAUPTAKTION, stylesheet


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ablage(tmp_path):
    """Hauptordner mit einem Werkzeug und einem Einsatz."""
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    (haupt / "Einsätze").mkdir(parents=True)
    e = em.Einsatz(name="Fach", hoehe=3, groesse_automatisch=False)
    (haupt / "Einsätze" / "Fach.json").write_text(json.dumps({**e.nach_json(), "kennung": "fach"}), encoding="utf-8")
    return Ablage(haupt)


class DruckAttrappe:
    def __init__(self):
        self.teile = []

    def drucken(self, teile, parent=None):
        self.teile.append(teile)
        return None


@pytest.fixture
def reiter(app, ablage):
    w = BibliothekAnsicht()
    w.laden(ablage)
    e = EinsaetzeAnsicht()
    e.eintraege_quelle = lambda: w.dienst.eintraege
    e.laden(ablage)
    s = SchubladenAnsicht()
    s.eintraege_quelle = lambda: w.dienst.eintraege
    s.laden(ablage)
    ansichten = (w, e, s)
    for a in ansichten:
        a.setStyleSheet(stylesheet())                         # wie im Programm: Polster und Schrift der Knöpfe
        a.resize(1500, 800)
        a.show()
    QApplication.processEvents()
    yield ansichten
    for a in ansichten:
        a.close()


def _rechts(fuss, knopf) -> int:
    return fuss.width() - knopf.mapTo(fuss, QPoint(0, 0)).x() - knopf.width()


def test_aktionen_unten_im_inspektor(reiter):
    """Block 115 (UI3): Die Aktionen auf die Auswahl stehen unten im Inspektor, Hauptaktion blau, Löschen rot und in
    allen Reitern rechts neben der Hauptaktion an derselben Stelle. Die Filterzeile bleibt schlank (60 px)."""
    werte = []
    for a in reiter:
        leiste = a.leiste
        assert leiste.objectName() == "bibliothekleiste" and leiste.height() == 60
        fuss = a.inspektor.fuss
        haupt, drucken_, loeschen = leiste.rechte_knoepfe()
        assert haupt.parentWidget() is fuss and loeschen.parentWidget() is fuss
        assert haupt.property("rolle") == "haupt" and loeschen.property("rolle") == "gefahr"
        assert haupt.height() == loeschen.height() == HOEHE_HAUPTAKTION
        assert all(k.sizeHint().width() <= k.width() for k in fuss.findChildren(QPushButton))      # Text passt
        werte.append((_rechts(fuss, loeschen), loeschen.mapTo(fuss, QPoint(0, 0)).y(), loeschen.width()))
        if drucken_ is not None:
            assert drucken_.parentWidget() is fuss and drucken_.height() == HOEHE_BEDIENELEMENT
    assert werte[0] == werte[1] == werte[2]
    w, e, s = reiter
    assert w.leiste.drucken is None
    assert not hasattr(w, "aktion_drucken") and not hasattr(w, "knopf_drucken")
    assert [k.text() for k in (w.leiste.haupt, w.leiste.loeschen)] == ["Kontur exportieren …", "Löschen …"]
    assert [k.text() for k in e.leiste.rechte_knoepfe()] == ["Öffnen", "Drucken …", "Löschen …"]
    assert [k.text() for k in s.leiste.rechte_knoepfe()] == ["Planen", "Drucken …", "Löschen …"]


def test_belegung_und_entfernte_knoepfe(reiter):
    w, e, s = reiter
    # oben rechts (in der Zeile der Unterreiter, ohne Bereich in der Filterzeile): Listen, Katalog bzw. Neue Schublade
    assert [k.text() for k in w.leiste.zusatz] == ["Listen …", "Katalog …"]
    assert e.leiste.zusatz == []
    assert [k.text() for k in s.leiste.zusatz] == ["+ Neue Schublade"] and s.aktion_neu.text() == "Neue Schublade"
    assert all(k.parentWidget() is a.kopf_rechts for a in (w, s) for k in a.leiste.zusatz)
    # im Fuß zusätzlich: Duplizieren bei Einsätzen, Duplizieren und Stückliste bei Schubladen
    assert [k.text() for k in e.leiste.weitere] == ["Duplizieren"]
    assert [k.text() for k in s.leiste.weitere] == ["Duplizieren", "Stückliste …"]
    for a in reiter:
        texte = [k.text() for k in a.findChildren(QPushButton)]
        assert "Aktualisieren" not in texte and not hasattr(a, "knopf_aktualisieren")
        assert "Neu erfassen …" not in texte and "Einsatz exportieren …" not in texte
        assert "Foto in der Erfassung öffnen" not in texte and "Kopie exportieren …" not in texte
        assert "Importieren …" not in texte
    # Detailfelder nur mit Daten; „Standard entfernen“ steht seit Block 79 im Rechtsklickmenü,
    # Speichern und Verwerfen für den Entwurf der Detailfelder kommen aus Block 108
    inhalt = w.inspektor.koerper
    assert sorted(k.text() for k in inhalt.findChildren(QPushButton)
                  if k.text() and k.property("rolle") != "gruppenkopf") == ["Speichern", "Verwerfen"]
    assert [k for k in e.inspektor.koerper.findChildren(QPushButton) if k.property("rolle") != "gruppenkopf"] == []
    assert [k for k in s.inspektor.koerper.findChildren(QPushButton) if k.property("rolle") != "gruppenkopf"] == []


def test_aktionen_ohne_auswahl_deaktiviert(reiter):
    w, e, s = reiter
    w.eintrag_waehlen(None)
    e.einsatz_waehlen(None)
    s.waehlen(None)
    for a in (w.aktion_kontur_exportieren, w.aktion_loeschen, w.aktion_foto,
              e.aktion_oeffnen, e.aktion_drucken, e.aktion_loeschen, e.aktion_duplizieren, e.aktion_kopie_exportieren,
              s.aktion_planen, s.aktion_drucken, s.aktion_loeschen, s.aktion_duplizieren, s.aktion_stueckliste):
        assert not a.isEnabled(), a.text()
        assert a in (w.leiste.knoepfe.keys() | e.leiste.knoepfe.keys() | s.leiste.knoepfe.keys()) or a in (
            w.aktion_foto, e.aktion_kopie_exportieren)
    for a in reiter:                                          # deaktiviert, nicht ausgeblendet
        assert all(k.isVisible() for k in a.leiste.knoepfe.values())
        assert not any(k.isEnabled() for k in a.leiste.rechte_knoepfe() if k is not None)
    assert w.aktion_listen.isEnabled() and w.aktion_katalog.isEnabled() and s.aktion_neu.isEnabled()

    assert w.eintrag_waehlen("stab") and e.einsatz_waehlen("fach")
    for a in (w.aktion_kontur_exportieren, w.aktion_loeschen, e.aktion_oeffnen, e.aktion_drucken,
              e.aktion_loeschen, e.aktion_duplizieren, e.aktion_kopie_exportieren):
        assert a.isEnabled(), a.text()
    assert w.knopf_loeschen.isEnabled() and e.knopf_oeffnen.isEnabled()
    # Schublade ohne Innenmaß: Drucken deaktiviert mit Grund im Tooltip
    kennung = s.neue_schublade("Werkstatt", 1)
    assert s.gewaehlt().kennung == kennung
    assert s.aktion_planen.isEnabled() and s.aktion_loeschen.isEnabled() and not s.aktion_drucken.isEnabled()
    assert "kein Innenmaß" in s.aktion_drucken.toolTip() and "kein Innenmaß" in s.knopf_drucken.toolTip()
    assert s.innenmass_setzen(kennung, 200.0, 150.0, None)
    assert s.aktion_drucken.isEnabled() and "Grundplatte" in s.knopf_drucken.toolTip()


def test_tastenkuerzel_bleiben_in_liste_und_baum(reiter):
    w, e, s = reiter
    assert w.aktion_loeschen in w.liste.actions() and w.aktion_loeschen.shortcut() == QKeySequence(QKeySequence.Delete)
    assert e.aktion_loeschen in e.liste.actions() and e.aktion_oeffnen in e.liste.actions()
    assert QKeySequence("Return") in e.aktion_oeffnen.shortcuts()
    assert s.aktion_loeschen in s.baum.actions()
    assert "(Del)" in w.knopf_loeschen.toolTip() or "(Entf)" in w.knopf_loeschen.toolTip()


def test_knopf_loest_aktion_aus(reiter):
    w, e, _s = reiter
    e.einsatz_waehlen("fach")
    geoeffnet = []
    e.oeffnen_angefordert.connect(geoeffnet.append)
    e.knopf_oeffnen.click()
    assert geoeffnet and geoeffnet[0].endswith("Fach.json")
    fragen = []
    w.rueckfrage = lambda titel, text: fragen.append(titel) or False
    w.eintrag_waehlen("stab")
    w.knopf_loeschen.click()
    assert fragen == ["Werkzeug löschen"]


def test_einsatz_kontextmenue_mit_duplizieren_und_kopie(reiter, tmp_path, monkeypatch):
    _w, e, _s = reiter
    e.einsatz_waehlen("fach")
    menues = []
    e.menue_abfrage = lambda eintraege: menues.append(eintraege) or "Duplizieren"
    assert e.kontextmenue() == "Duplizieren"
    assert menues[0] == ["Öffnen", "Drucken …", "Duplizieren", "Kopie exportieren …", "Löschen …"]
    assert e.gewaehlt().name == "Fach (2)" and len(e.verz.dateien) == 2
    # „Kopie exportieren …“ öffnet den Export-Dialog mit einem Format (Block 115); er sperrt den Ordner Einsätze
    gefragt = []

    def fragen(parent, titel, formate, ziel, **weitere):
        gefragt.append((titel, [f.schluessel for f in formate], ziel, weitere))
        w = ExportWahl({"json"}, tmp_path / "aussen", "Kopie", endungen={"json": ".json"}, reihenfolge=["json"])
        innen = ExportWahl({"json"}, e.ordner, "Fach", endungen={"json": ".json"}, reihenfolge=["json"])
        assert weitere["pruefen"](w) is None and "dieselbe Kennung" in weitere["pruefen"](innen)
        return w
    monkeypatch.setattr(gui_exportdialog, "export_fragen", fragen)
    e.menue_abfrage = lambda eintraege: "Kopie exportieren …"
    assert e.kontextmenue() == "Kopie exportieren …" and (tmp_path / "aussen" / "Kopie.json").is_file()
    assert gefragt[0][:2] == ("Kopie exportieren", ["json"]) and gefragt[0][2].name == "Fach (2)"
    assert gefragt[0][3]["merker"] is e.export_merker
    # mehrere markiert: nur Drucken
    for i in range(e.liste.count()):
        e.liste.item(i).setSelected(True)
    e.menue_abfrage = lambda eintraege: menues.append(eintraege) or None
    e.kontextmenue()
    assert menues[-1] == ["Drucken …"] and e.aktion_drucken.isEnabled()


def test_schublade_drucken_alle_kacheln(reiter):
    _w, _e, s = reiter
    dienst = DruckAttrappe()
    s.druck_dienst = dienst
    kennung = s.neue_schublade("Werkstatt", 1)
    assert s.innenmass_setzen(kennung, 500.0, 300.0, None)
    s.knopf_drucken.click()
    [[teil]] = dienst.teile
    assert teil.plan is not None and teil.punkt is None and teil.name.endswith("Grundplatte")


def test_druckteil_ohne_punkt_druckt_alle_kacheln(monkeypatch):
    from werkzeugkontur import gridfinity as g
    monkeypatch.setattr(g, "grundplatte_koerper", lambda c, gp: f"Kachel {c.nummer}")
    s = Schublade(kennung="s1", ort="Werkstatt", schrank=1, nummer=1)
    plan = sp.Plan(500.0, 300.0)
    klein = Drucker("Klein", Druckbett("klein", 256.0, 256.0))
    teil = drucken.Druckteil("W-S1-1 Grundplatte", plan=plan)
    objekte, hinweise = drucken.teil_objekte(teil, klein)
    assert len(objekte) >= 2 and "alle werden gedruckt" in hinweise[0]
    assert len({o.name for o in objekte}) == len(objekte)
    assert drucken.bett_warnung(teil, klein) is None
    einzeln = drucken.Druckteil("W", plan=plan, punkt=(10.0, 10.0))
    assert len(drucken.teil_objekte(einzeln, klein)[0]) == 1
    assert s.kennung == "s1"


def test_detailfeld_in_allen_reitern_gleich_breit_und_an_gleicher_stelle(reiter):
    """Block 78 und 115: Der Inspektor rechts hat in Werkzeuge, Einsätze und Schubladen dieselbe Breite (380 px) und
    x-Position, und sein Inhalt passt in jedem Zustand hinein (UI5, früher lief der Schubladen-Inspektor über)."""
    werte = []
    for a in reiter:
        insp = a.inspektor
        werte.append((insp.width(), insp.mapTo(a, QPoint(0, 0)).x(), a.width() - insp.mapTo(a, QPoint(0, 0)).x()))
        assert inhalt_breite_ok(insp)
    assert werte[0] == werte[1] == werte[2]
    assert werte[0][0] == BREITE_INSPEKTOR
    w, e, s = reiter
    # mit Auswahl, auch mit langem Namen ohne Leerzeichen
    assert w.eintrag_waehlen("stab") and e.einsatz_waehlen("fach")
    w.umbenennen("stab", "Innensechskantschlüsselsatzmitkugelkopfundhalter")
    QApplication.processEvents()
    assert inhalt_breite_ok(w.inspektor) and inhalt_breite_ok(e.inspektor)
    # Schubladen in allen Zuständen: Ort, Schrank, Schublade ohne und mit Innenmaß; das Feld wird nicht breiter
    kennung = s.neue_schublade("Werkstatt", 1)
    for auswahl in (("ort", "Werkstatt"), ("schrank", "Werkstatt", 1), ("schublade", kennung)):
        s.waehlen(auswahl)
        QApplication.processEvents()
        assert inhalt_breite_ok(s.inspektor), auswahl
    s.innenmass_setzen(kennung, 400, 500, 40)
    s.waehlen(("schublade", kennung))
    QApplication.processEvents()
    assert inhalt_breite_ok(s.inspektor)
    # Die Maßzellen haben QSizePolicy.Ignored und zählen in inhalt_breite_ok nicht: der längste Wert muss ins Feld
    from PySide6.QtWidgets import QLineEdit
    for f in s.felder_mass.values():
        zeile = f.findChild(QLineEdit)
        assert zeile.width() >= zeile.fontMetrics().horizontalAdvance("1999,9"), f.accessibleName()
    assert s.label_nummer_hinweis.wordWrap() and s.label_nummer_hinweis.text() == "von oben nach unten zählen"
    insp = s.inspektor
    assert (insp.width(), insp.mapTo(s, QPoint(0, 0)).x()) == werte[0][:2]


def test_kontur_exportieren_ueber_den_export_dialog(reiter, tmp_path, monkeypatch):
    """Block 115: „Kontur exportieren …“ fragt über den Export-Dialog (DXF, SVG); die Pfade kommen fertig aus der Wahl,
    ein Punkt im Namen bleibt."""
    w, _e, _s = reiter
    gefragt = []

    def fragen(parent, titel, formate, ziel, **weitere):
        gefragt.append((titel, [f.schluessel for f in formate], ziel.name, weitere["merker"]))
        return ExportWahl({"dxf", "svg"}, tmp_path / "Export", "Stab 1.5", endungen={"dxf": ".dxf", "svg": ".svg"},
                          reihenfolge=["dxf", "svg"])
    monkeypatch.setattr(gui_exportdialog, "export_fragen", fragen)
    assert w.eintrag_waehlen("stab")
    w.knopf_kontur.click()
    assert gefragt == [("Kontur exportieren", ["dxf", "svg"], "Stab", w.export_merker)]
    assert sorted(p.name for p in (tmp_path / "Export").iterdir()) == ["Stab 1.5.dxf", "Stab 1.5.svg"]
    monkeypatch.setattr(gui_exportdialog, "export_fragen", lambda *a, **k: None)     # Abbrechen schreibt nichts
    assert w.kontur_exportieren("stab") == []


def test_unterreiter_mit_zaehler_und_status(reiter, ablage):
    """Block 115 (UI7): Der Zähler steht als eigenes Label neben dem Knopftext, die Zusatzaktionen wandern rechts in
    die Zeile der Unterreiter, Anzahl und Ordner in `status_info` für die Statuszeile."""
    from werkzeugkontur.gui_einsaetze import BibliothekenAnsicht
    w, e, s = reiter
    b = BibliothekenAnsicht()
    for titel, a in (("Werkzeuge", w), ("Einsätze", e), ("Schubladen", s)):
        b.reiter_hinzufuegen(titel, a)
    b.laden(ablage)
    assert [b.knopf(i).text() for i in range(3)] == ["Werkzeuge", "Einsätze", "Schubladen"]
    assert [b.zaehler_text(i) for i in range(3)] == ["· 1", "· 1", "· 0"]
    assert w.kopf_rechts.parentWidget() is b.kopf_rechts and s.kopf_rechts.parentWidget() is b.kopf_rechts
    assert b.status_info.currentWidget() is w.label_anzahl and w.label_anzahl.text().startswith("1 Werkzeug")
    assert b.reiter_setzen(2)
    assert b.kopf_rechts.currentWidget() is s.kopf_rechts and b.status_info.currentWidget() is s.label_anzahl
    s.neue_schublade("Werkstatt", 1)
    assert b.zaehler_text(2) == "· 1" and "1 Schublade" in s.label_anzahl.text()


def test_review_kurzfassung_zaehler_und_kopie_mit_bild(reiter, ablage, tmp_path, monkeypatch):
    """Review K3, K5, K6: „Verwendet in“ zählt nach verwendung_vergessen neu, der Zähler am Unterreiter liest und
    schreibt keine Datei, die Kopie eines Einsatzes nennt das Vorschaubild im Export-Dialog."""
    from werkzeugkontur.bezuege import Fundzeile
    from werkzeugkontur.gui_einsaetze import EinsaetzeAnsicht
    from werkzeugkontur.gui_schubladen import SchubladenAnsicht
    w, e, _s = reiter
    assert w.eintrag_waehlen("stab")
    fund = [Fundzeile("Einsatz A"), Fundzeile("Einsatz B")]
    w.verwendung = lambda _k: list(fund)
    w.verwendung_vergessen()
    w._verwendet_fuellen("stab")
    assert w.gruppe_verwendet.kurzfassung() == "2 Stellen"
    fund.pop()
    w.verwendung_vergessen()
    w._verwendet_fuellen("stab")
    assert w.gruppe_verwendet.kurzfassung() == "1 Stelle"
    # K5: zwei Dateien mit derselben Kennung; einlesen würde eine davon umschreiben, das Zählen nicht
    ordner = ablage.einsaetze
    doppelt = ordner / "Fach Kopie.json"
    doppelt.write_bytes((ordner / "Fach.json").read_bytes())
    vorher = {p.name: p.read_bytes() for p in ordner.glob("*.json")}
    assert EinsaetzeAnsicht.anzahl_vorab(ablage) == 2
    assert {p.name: p.read_bytes() for p in ordner.glob("*.json")} == vorher
    ablage.schubladen.mkdir(parents=True, exist_ok=True)
    (ablage.schubladen / "schraenke.json").write_text("{}", encoding="utf-8")
    assert SchubladenAnsicht.anzahl_vorab(ablage) == 0
    doppelt.unlink()
    # K6: Vorschaubild neben der JSON steht in der Dateiliste des Dialogs
    e.laden(ablage)
    assert e.einsatz_waehlen("fach")
    (ordner / "Fach.png").write_bytes(b"png")
    gefragt = []

    def fragen(parent, titel, formate, ziel, **weitere):
        w = ExportWahl({"json"}, tmp_path / "aussen", "Kopie", endungen={"json": ".json"}, reihenfolge=["json"])
        gefragt.append([p.name for p in weitere["dateien"](w)])
        return w
    monkeypatch.setattr(gui_exportdialog, "export_fragen", fragen)
    assert e.kopie_exportieren("fach") == tmp_path / "aussen" / "Kopie.json"
    assert gefragt == [["Kopie.json", "Kopie.png"]] and (tmp_path / "aussen" / "Kopie.png").is_file()
