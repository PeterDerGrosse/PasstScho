# SPDX-License-Identifier: GPL-3.0-or-later
import os
from pathlib import Path

import pytest

# Ohne Bildschirm findet Qt keine Schriften und zeichnet Kästchen mit falschen Breiten; unter
# Windows die Systemschriften nehmen, damit Layout-Tests mit echten Textbreiten rechnen.
_SCHRIFTEN = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
if _SCHRIFTEN.is_dir():
    os.environ.setdefault("QT_QPA_FONTDIR", str(_SCHRIFTEN))

# Sprache fest Deutsch (Block 123): Die Umgebungsvariable schlägt Einstellung und Windows-Sprache, gilt auch in
# Rechenprozessen und Unterprozessen. So hängen Text-Assertions und tests/daten/ui_inventar.json nicht vom Rechner ab.
os.environ["PASSTSCHO_SPRACHE"] = "de"

PROJEKT = Path(__file__).resolve().parent.parent
BEISPIELBILD = PROJEKT / "Beispielbild" / "Messschieber.jpeg"

# Sollmaße des Messschiebers im Beispielbild. Länge in Fusion 360 nachgemessen,
# Gehäuse und größte Breite mit Meterstab (etwa ±1 mm).
MESSSCHIEBER_LAENGE_MM = 238.0
MESSSCHIEBER_GEHAEUSE_MM = 30.0
MESSSCHIEBER_BREITE_MM = 77.0
TOLERANZ_MM = 2.0


# Zyklen nur im Hauptthread sammeln (Block 107): sonst kann ein Rechen-Thread, der gerade Objekte anlegt, ein
# Qt-Fenster aus einem Referenzzyklus zerstören, während der GUI-Thread es benutzt (Heap-Korruption 0xc0000374).
from werkzeugkontur import speicherbereinigung  # noqa: E402

speicherbereinigung.automatik_aus()

from PySide6.QtCore import QLocale  # noqa: E402

from werkzeugkontur import sprache  # noqa: E402

sprache.setzen("de")
QLocale.setDefault(QLocale("de_DE"))     # Zahlen in Eingabefeldern wie auf einem deutschen Windows

# CSV für Menschen nach der Sprache statt nach der Windows-Region des Rechners (Block 123); Tests der Region setzen
# `anzeigetexte.windows_region` per monkeypatch.
from werkzeugkontur import anzeigetexte  # noqa: E402

anzeigetexte.windows_region = lambda: None


@pytest.fixture(autouse=True)
def _speicher_im_hauptthread():
    yield
    speicherbereinigung.faellig_sammeln()


@pytest.fixture(autouse=True)
def _fenster_loeschen():
    """Nach jedem Test alle Fenster schließen und löschen (30.11.2026). Die Fixtures rufen nur `close()`, das Fenster
    bleibt dabei bestehen: In der vollen Suite lagen so über tausend Hauptfenster mit je rund 1500 Widgets im
    Speicher (über 10 GB), und jeder Wechsel des Stylesheets polierte sie alle neu, bis die Suite stand. Läuft als
    autouse-Fixture der conftest nach den Fixtures des Tests ab; ohne geladenes Qt nichts tun."""
    yield
    import sys
    if "PySide6.QtWidgets" not in sys.modules:
        return
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:
        return
    for w in QApplication.topLevelWidgets():
        w.close()
        w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


# Modale Dialoge in Tests (01.12.2026): Offscreen klickt niemand, ein unerwarteter Dialog hielt die Suite bis zu einer
# Stunde an. Die statischen Meldungen und Dateidialoge kehren sofort mit „Abbrechen“ zurück, ein `exec()` wird nach
# DIALOG_WACHE_MS abgebrochen; beides scheitert danach mit dem Titel und Text des Dialogs. Ein Test, der den Dialog
# selbst ersetzt (monkeypatch), merkt davon nichts; wer ihn erwartet, holt die Liste mit `erwartete_dialoge`.
DIALOG_WACHE_MS = 20_000


class Dialoge(list):
    """Unerwartete Dialoge eines Tests als Texte; `erwartet` schaltet das Scheitern ab."""
    erwartet = False


@pytest.fixture(autouse=True)
def _dialog_wache(monkeypatch):
    dialoge = Dialoge()
    try:
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QDialog, QFileDialog, QInputDialog, QMessageBox
    except ImportError:
        yield dialoge
        return

    def meldung(art, abbrechen):
        def ersatz(_eltern=None, titel="", text="", *_a, **_k):
            dialoge.append(f"QMessageBox.{art}: {titel} – {text}")
            return abbrechen
        return staticmethod(ersatz)
    nein = QMessageBox.StandardButton
    for art, wert in (("warning", nein.Ok), ("critical", nein.Ok), ("information", nein.Ok),
                      ("question", nein.Cancel), ("about", None)):
        monkeypatch.setattr(QMessageBox, art, meldung(art, wert))

    def datei(art, leer):
        def ersatz(_eltern=None, titel="", *_a, **_k):
            dialoge.append(f"QFileDialog.{art}: {titel}")
            return leer
        return staticmethod(ersatz)
    for art, leer in (("getOpenFileName", ("", "")), ("getOpenFileNames", ([], "")),
                      ("getSaveFileName", ("", "")), ("getExistingDirectory", "")):
        monkeypatch.setattr(QFileDialog, art, datei(art, leer))

    def eingabe(art, leer):
        def ersatz(_eltern=None, titel="", text="", *_a, **_k):
            dialoge.append(f"QInputDialog.{art}: {titel} – {text}")
            return leer
        return staticmethod(ersatz)
    for art, leer in (("getText", ("", False)), ("getInt", (0, False)), ("getDouble", (0.0, False)),
                      ("getItem", ("", False)), ("getMultiLineText", ("", False))):
        monkeypatch.setattr(QInputDialog, art, eingabe(art, leer))

    def wache(original):
        def exec_mit_wache(self, *a, **k):
            def pruefen():
                try:
                    if self.isVisible():
                        text = self.text() if isinstance(self, QMessageBox) else ""
                        dialoge.append(f"{type(self).__name__}.exec nach {DIALOG_WACHE_MS} ms abgebrochen: "
                                       f"{self.windowTitle()} – {text}")
                        self.reject()
                except RuntimeError:                  # Dialog schon gelöscht
                    pass
            QTimer.singleShot(DIALOG_WACHE_MS, pruefen)
            return original(self, *a, **k)
        return exec_mit_wache
    for klasse in (QDialog, QMessageBox, QFileDialog, QInputDialog):
        if "exec" in vars(klasse):                    # geerbtes exec ist mit QDialog schon bewacht
            monkeypatch.setattr(klasse, "exec", wache(vars(klasse)["exec"]))
    yield dialoge
    if dialoge and not dialoge.erwartet:
        zeilen = "".join(f"{os.linesep}  {d}" for d in dialoge)
        pytest.fail(f"Unerwarteter modaler Dialog (offscreen hinge der Test):{zeilen}", pytrace=False)


@pytest.fixture
def erwartete_dialoge(_dialog_wache) -> Dialoge:
    """Für Tests, die einen modalen Dialog absichtlich auslösen: die Liste der abgefangenen Dialoge, ohne Scheitern."""
    _dialog_wache.erwartet = True
    return _dialog_wache

@pytest.fixture
def pseudosprache(monkeypatch):
    """Englisch als Pseudosprache (Review Block 123): jeder deutsche Text steht in ⟦ ⟧, Platzhalter bleiben. So zeigt
    ein Test, welche Texte wirklich durch die Tabelle laufen; nach dem Test wieder Deutsch."""
    def klammern(wert):
        if isinstance(wert, dict):
            return {k: f"⟦{v}⟧" for k, v in wert.items()}
        return f"⟦{wert}⟧"
    monkeypatch.setitem(sprache._tabellen, "en", {k: klammern(v) for k, v in sprache.tabelle("de").items()})
    monkeypatch.setattr(sprache, "_aktiv", "en")
    yield "en"


@pytest.fixture(scope="session")
def beispielbild_pfad() -> Path:
    assert BEISPIELBILD.exists(), f"Beispielbild fehlt: {BEISPIELBILD}"
    return BEISPIELBILD


@pytest.fixture
def beispielbild_kopie(tmp_path, beispielbild_pfad) -> Path:
    """Kopie im Temp-Ordner für Tests, die Dateien neben das Bild schreiben (Korrektur, DXF)."""
    import shutil
    ziel = tmp_path / beispielbild_pfad.name
    shutil.copy(beispielbild_pfad, ziel)
    return ziel


@pytest.fixture(autouse=True)
def _dokumente_im_temp(tmp_path_factory, monkeypatch):
    """„Dokumente“ zeigt in Tests in einen Temp-Ordner: Standard-Hauptordner und Standard-Sicherungsziel
    (Block 51) landen nie im echten Ordner des Nutzers."""
    from werkzeugkontur import gui
    ordner = tmp_path_factory.mktemp("Dokumente")
    monkeypatch.setattr(gui, "dokumente_ordner", lambda: ordner)


@pytest.fixture(autouse=True)
def _lokaler_ordner_im_temp(tmp_path_factory, monkeypatch):
    """`%LOCALAPPDATA%` für Einstellungen und deren Übernahme (Block 119) zeigt in Tests in einen Temp-Ordner: kein
    Test liest oder schreibt die echten Einstellungen des Nutzers."""
    from werkzeugkontur import programm
    ordner = tmp_path_factory.mktemp("LocalAppData")
    monkeypatch.setattr(programm, "lokaler_ordner", lambda: ordner)


@pytest.fixture(autouse=True)
def _keine_echte_anlegen_frage(monkeypatch):
    """Die Rückfrage „Neuen … anlegen?“ (Block 87) ist modal und würde Tests ohne Bildschirm blockieren: ohne
    gesetztes `frage_anlegen` scheitert der Test statt zu hängen."""
    from werkzeugkontur.gui_auswahl import Auswahlfeld

    def _fehler(self, wert):
        raise AssertionError(f"Unerwartete Rückfrage „{self.frage_text(wert)}“: frage_anlegen im Test setzen")
    monkeypatch.setattr(Auswahlfeld, "_frage_dialog", _fehler)


@pytest.fixture(autouse=True)
def _schliessen_verwirft(monkeypatch):
    """Die Rückfrage beim Schließen des Hauptfensters mit ungespeichertem Einsatz (Block 102) ist modal; viele Tests
    schließen ihr Fenster mit Änderungen. Ohne eigenes `schliessen_frage` gilt deshalb „Verwerfen“."""
    from werkzeugkontur.gui_einsatz import EinsatzAnsicht
    monkeypatch.setattr(EinsatzAnsicht, "_schliessen_dialog", lambda self, _titel, _text: "verwerfen")


@pytest.fixture(autouse=True)
def _details_verwerfen(monkeypatch):
    """Die Rückfrage für ungespeicherte Details eines Werkzeugs (Block 108) ist modal; Tests, die ein Fenster mit
    offenem Entwurf schließen oder wechseln, hingen sonst. Ohne eigenes `frage` gilt „Verwerfen“."""
    from werkzeugkontur.gui_bibliothek import BibliothekAnsicht
    monkeypatch.setattr(BibliothekAnsicht, "_frage_dialog", lambda self, _titel, _text: "verwerfen")


@pytest.fixture(autouse=True)
def _startgroesse_fest(monkeypatch):
    """Der Offscreen-Bildschirm ist nur 800 × 800 groß; die Begrenzung auf die Bildschirmgröße (Block 132) machte das
    Hauptfenster in Tests kleiner und Klicks in Millimetern ungenauer. Tests starten deshalb wie früher mit
    1440 × 900; die Begrenzung selbst prüft test_fenstergroesse.py mit nachgebautem Bildschirm."""
    from werkzeugkontur.gui import Hauptfenster
    monkeypatch.setattr(Hauptfenster, "_startgroesse_echt", Hauptfenster._startgroesse_setzen, raising=False)
    monkeypatch.setattr(Hauptfenster, "_startgroesse_setzen", lambda self: self.resize(1440, 900))


@pytest.fixture(autouse=True)
def _keine_echte_standfrage(monkeypatch):
    """Die Rückfrage „Bibliothek geändert“ (Block 109) ist modal: ohne eigenes `stand_frage` scheitert der Test
    statt zu hängen."""
    from werkzeugkontur import gui_einsatz

    def _fehler(_eltern, name, abweichungen):
        raise AssertionError(f"Unerwartete Rückfrage „Bibliothek geändert“ für „{name}“: "
                             f"{[a.kennung for a in abweichungen]}; stand_frage im Test setzen")
    monkeypatch.setattr(gui_einsatz, "stand_dialog", _fehler)


@pytest.fixture(autouse=True)
def _farbvorgaben_zuruecksetzen():
    """Die globale Einstellung „Taschenboden zweifarbig“ (Block 93) ist Zustand im Modul: jeder Test beginnt mit der
    Vorgabe und lässt keine zurück."""
    from werkzeugkontur import einsatzmodell
    einsatzmodell.farbvorgaben_setzen(False)
    einsatzmodell.einsatz_vorgaben_setzen({})        # Einsatz-Vorgaben (S93, Block 127) ebenso
    yield
    einsatzmodell.farbvorgaben_setzen(False)
    einsatzmodell.einsatz_vorgaben_setzen({})


@pytest.fixture(autouse=True)
def _rastung_aus(monkeypatch):
    """Raster und Ausrichten (Block 128, S96) sind im Programm ohne gespeicherte Einstellung an. In Tests sind sie
    aus, damit Ziehen mit der Maus genau dort landet, wo die älteren Tests es erwarten; die Tests der Rastung
    schalten sie selbst an (`Draufsicht.rastung_setzen` oder `rastung.STANDARD`)."""
    from werkzeugkontur import rastung
    monkeypatch.setattr(rastung, "STANDARD", rastung.Einstellungen.aus())


@pytest.fixture(autouse=True)
def _expertenmodus_an(monkeypatch):
    """Expertenmodus (Block 144): Das Programm startet ohne gespeicherte Einstellung im einfachen Modus. In Tests ist
    er an, damit die ganze Oberfläche sichtbar ist (Inventar, Breitentests, ältere Tests mit Langloch, Schnitt, Öffnung
    usw.); die Tests des Expertenmodus schalten selbst um (`bausteine.expertenmodus_anwenden`)."""
    from werkzeugkontur import bausteine, optionen
    monkeypatch.setattr(optionen, "EXPERTENMODUS_STANDARD", True)
    bausteine.expertenmodus_anwenden(True)


@pytest.fixture(autouse=True)
def _kein_ablage_beobachter(monkeypatch):
    """Die Selbstaktualisierung (Block 75) beobachtet in Tests keine Ordner, damit kein Neuladen mitten in einen Test
    fällt. `test_ablage_beobachter.py` schaltet sie an."""
    from werkzeugkontur import ablage_beobachter
    monkeypatch.setattr(ablage_beobachter, "AKTIV", False)


@pytest.fixture(autouse=True)
def _kein_brep_hintergrund(monkeypatch):
    """Das exakte Modell für STEP (Block 84) rechnet in Tests nicht nach jeder Änderung in einem eigenen Prozess; der
    Export rechnet es dann im Testprozess. `test_brep_dienst.py` schaltet den Hintergrund an."""
    from werkzeugkontur import brep_dienst
    monkeypatch.setattr(brep_dienst, "AKTIV", False)


@pytest.fixture(autouse=True)
def _optionen_ab_allgemein():
    """Der Optionen-Dialog merkt sich den zuletzt gewählten Bereich für die Sitzung (Block 126); jeder Test beginnt
    mit „Allgemein“. Ohne geladenes Modul nichts tun, damit Tests ohne Qt ohne Qt bleiben."""
    import sys
    modul = sys.modules.get("werkzeugkontur.gui_optionen")
    if modul is not None:
        modul.OptionenDialog.zuletzt = "allgemein"
    yield
    modul = sys.modules.get("werkzeugkontur.gui_optionen")
    if modul is not None:
        modul.OptionenDialog.zuletzt = "allgemein"


class Aufrufe(list):
    """Attrappe für Programmstarts: merkt sich jeden Aufruf, startet nichts."""

    def __call__(self, *argumente):
        self.append(argumente[0] if len(argumente) == 1 else argumente)


@pytest.fixture(autouse=True)
def _kein_slicer(monkeypatch):
    """Tests starten nie einen Slicer und öffnen keinen Explorer (Blöcke 71 und 72). Die Suche nach dem Slicer findet
    nichts, damit Ergebnisse nicht davon abhängen, was auf dem Rechner installiert ist. `slicer_aufrufe` und
    `ordner_aufrufe` holen die Attrappen."""
    from werkzeugkontur import drucken, drucker
    starts, ordner = Aufrufe(), Aufrufe()
    monkeypatch.setattr(drucken, "starten", starts)
    monkeypatch.setattr(drucken, "ordner_starten", ordner)
    monkeypatch.setattr(drucker, "slicer_suchen", lambda *a, **k: None)
    monkeypatch.setattr(os, "startfile", ordner, raising=False)
    return starts, ordner


@pytest.fixture
def slicer_aufrufe(_kein_slicer):
    return _kein_slicer[0]


@pytest.fixture
def ordner_aufrufe(_kein_slicer):
    return _kein_slicer[1]


def schublade_belegen(ansicht, kennung: str, art: str, posten: str, anzahl: int = 1) -> bool:
    """Einsatz ohne Oberfläche in eine Schublade legen (seit Block 78 gibt es dafür keinen Knopf,
    der Inhalt kommt aus dem Planer). Liegt er schon darin, steigt die Anzahl; die Plätze bleiben leer. Danach
    lädt die Ansicht neu."""
    from werkzeugkontur import schubladen as sb
    alt = sb.lesen(ansicht.ordner)
    neu = alt.kopie()
    s = neu.finden(kennung)
    sb.posten_setzen(s.liste(art), posten, s.anzahl(art, posten) + anzahl)
    sb.aenderung(ansicht.ordner, alt, neu).anwenden()
    ansicht.laden()
    return True


def schublade_ohne(ansicht, kennung: str, art: str, posten: str) -> bool:
    """Einsatz oder lose Werkzeuge ganz aus einer Schublade nehmen (ohne Oberfläche, siehe `schublade_belegen`)."""
    from werkzeugkontur import schubladen as sb
    alt = sb.lesen(ansicht.ordner)
    neu = alt.kopie()
    sb.posten_setzen(neu.finden(kennung).liste(art), posten, 0)
    sb.aenderung(ansicht.ordner, alt, neu).anwenden()
    ansicht.laden()
    return True


def rad_zoom_pruefen(view, app) -> None:
    """Block 97b: Mausrad über einem Punkt abseits der Mitte (echtes QWheelEvent an den Viewport). Der Szenenpunkt
    unter der Maus bleibt auf ±1 px an seiner Stelle, beim Heran- und beim Wegzoomen."""
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    vp = view.viewport()
    for anker, delta in ((QPointF(vp.width() * 0.25, vp.height() * 0.3), 120),
                         (QPointF(vp.width() * 0.8, vp.height() * 0.7), -240)):
        umkehr, _ = view.viewportTransform().inverted()
        punkt = umkehr.map(anker)
        skala = view.transform().m11()
        QApplication.sendEvent(vp, QWheelEvent(anker, QPointF(vp.mapToGlobal(anker.toPoint())), QPoint(),
                                               QPoint(0, delta), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
        app.processEvents()
        assert (view.transform().m11() > skala) == (delta > 0) and view.transform().m11() != skala
        wo = view.viewportTransform().map(punkt)
        assert abs(wo.x() - anker.x()) <= 1.0 and abs(wo.y() - anker.y()) <= 1.0, (anker, wo)


@pytest.fixture
def export_wahl(monkeypatch):
    """Export-Dialog ohne Fenster (Block 116): `export_wahl(ziel, formate=None, optionen=None, aufrufe=None)` ersetzt
    `gui_exportdialog.export_fragen`. Er liefert eine ExportWahl für `ziel` (Ordner/Basisname ohne Endung, None:
    Abbrechen), mit den Standardformaten bzw. `formate_start` der Seite, wenn `formate` fehlt, und den Optionen
    aus `optionen_start` bzw. den Standards, wenn `optionen` fehlt. Wie der echte Dialog: Optionen ohne ihr Format
    gelten als aus, und sperrt `pruefen` den Export, kommt None. `aufrufe` sammelt die Argumente je Aufruf."""
    from werkzeugkontur import gui_exportdialog as ged

    def setzen(ziel, formate=None, optionen=None, aufrufe=None):
        def fragen(parent, titel, formate_liste, vorschlag, optionen_liste=(), merk_schluessel="", merker=None,
                   **weitere):
            formate_liste, optionen_liste = tuple(formate_liste), tuple(weitere.pop("optionen", optionen_liste))
            if aufrufe is not None:
                aufrufe.append({"titel": titel, "ziel": vorschlag, "formate": formate_liste,
                                "optionen": optionen_liste, "merk_schluessel": merk_schluessel, **weitere})
            if ziel is None:
                return None
            start = weitere.get("formate_start")
            gewaehlt = set(formate if formate is not None else
                           start if start is not None else [f.schluessel for f in formate_liste if f.standard_an])
            roh = {o.schluessel: o.standard for o in optionen_liste}
            roh.update(weitere.get("optionen_start") or {})
            roh.update(optionen or {})
            opt = {o.schluessel: bool(roh.get(o.schluessel)) and (o.braucht is None or o.braucht in gewaehlt)
                   for o in optionen_liste}
            reihe = [f.schluessel for f in formate_liste if f.schluessel in gewaehlt]
            wahl = ged.ExportWahl(gewaehlt, Path(ziel).parent, Path(ziel).name, opt,
                                  {f.schluessel: f.endung for f in formate_liste}, reihe)
            pruefen = weitere.get("pruefen")
            if pruefen is not None and pruefen(wahl):
                return None
            return wahl
        monkeypatch.setattr(ged, "export_fragen", fragen)
    return setzen


LOKALE_HOSTS = {"127.0.0.1", "::1", "localhost", ""}


class Netzwache:
    """Block 138: zeichnet jeden Versuch einer Internetverbindung auf. `links` sammelt geöffnete Links, `versuche`
    die Netzzugriffe; bleibt nach dem Test einer übrig, scheitert der Test im Teardown (auch wenn `suchen` die
    Ausnahme geschluckt hat). Ein Test, der den Alarm absichtlich auslöst, leert `versuche` selbst."""

    def __init__(self) -> None:
        self.links = Aufrufe()
        self.versuche: list[str] = []


@pytest.fixture(autouse=True)
def _kein_netz(monkeypatch):
    """Block 138: Tests gehen nie ins Internet. Gesperrt sind `versionssuche.holen` und `_urllib_holen`,
    `urllib.request.urlopen` und `socket.connect` zu allem außer localhost; jeder Versuch wird aufgezeichnet und lässt
    den Test im Teardown scheitern. Tests der Versionssuche ersetzen `versionssuche.holen` selbst. Die Suche läuft
    sofort statt im Thread. Links (Ko-fi, GitHub, Lizenz, Download-Seite) öffnen keinen Browser: `link_aufrufe`."""
    import socket
    import urllib.request
    from PySide6.QtGui import QDesktopServices
    from werkzeugkontur import gui_ueber, versionssuche

    wache = Netzwache()

    def _netz(url, *_a, **_k):
        ziel = getattr(url, "full_url", url)
        wache.versuche.append(str(ziel))
        raise AssertionError(f"Echter Netzzugriff im Test: {ziel}")
    monkeypatch.setattr(versionssuche, "holen", _netz)
    monkeypatch.setattr(versionssuche, "_urllib_holen", _netz)
    monkeypatch.setattr(urllib.request, "urlopen", _netz)
    echt_connect, echt_connect_ex = socket.socket.connect, socket.socket.connect_ex

    def _pruefen(adresse) -> None:
        host = adresse[0] if isinstance(adresse, tuple) and adresse else None
        if isinstance(host, str) and host.lower() not in LOKALE_HOSTS:
            wache.versuche.append(f"socket {adresse}")
            raise OSError(f"Echter Netzzugriff im Test: {adresse}")

    def connect(self, adresse):
        _pruefen(adresse)
        return echt_connect(self, adresse)

    def connect_ex(self, adresse):
        _pruefen(adresse)
        return echt_connect_ex(self, adresse)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: wache.links(url.toString()) or True)
    monkeypatch.setattr(gui_ueber.Versionspruefer, "im_hintergrund", False)
    yield wache
    if wache.versuche:
        pytest.fail(f"Netzzugriff im Test: {wache.versuche}")


@pytest.fixture
def link_aufrufe(_kein_netz):
    return _kein_netz.links


@pytest.fixture
def netzwache(_kein_netz):
    return _kein_netz
