# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 138: Dialog „Über PasstScho“, Lizenzliste, Versionssuche und Spendenhinweis. Ohne Netz: `versionssuche.holen`
ist ersetzt (conftest wirft sonst), Links landen in `link_aufrufe`."""

import json
import os
import re
from dataclasses import replace
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import __version__, gui_exportdialog, gui_ueber, lizenzen, optionen as op, stil
from werkzeugkontur import versionssuche as vs
from werkzeugkontur.gui import Hauptfenster
from werkzeugkontur.gui_optionen import OptionenDialog
from werkzeugkontur.sprache import tx

WURZEL = Path(__file__).resolve().parent.parent


def _antwort(tag="v9.1.0", url="https://github.com/PeterDerGrosse/PasstScho/releases/tag/v9.1.0"):
    aufrufe = []

    def holen(adresse, kopf, zeitlimit):
        aufrufe.append((adresse, dict(kopf), zeitlimit))
        return json.dumps({"tag_name": tag, "html_url": url, "body": "x"}).encode()
    holen.aufrufe = aufrufe
    return holen


# Versionsvergleich und Tagesgrenze (ohne Qt)

@pytest.mark.parametrize("tag, aktuell, neuer", [
    ("v0.4.0", "0.3.0", True), ("0.4", "0.3.0", True), ("V1.0", "0.9.9", True), ("v0.3.1", "0.3.0", True),
    ("v0.10.0", "0.9.0", True),                       # zahlenweise, nicht als Text
    ("v0.3.0", "0.3.0", False), ("v0.3", "0.3.0", False), ("v0.2.9", "0.3.0", False),
    ("latest", "0.3.0", False), ("", "0.3.0", False), (None, "0.3.0", False), ("v" + "9" * 5000, "0.3.0", False),
    # Vorabversionen: kleiner als dieselbe Version ohne Zusatz, größer als ältere
    ("v0.4.0-rc1", "0.3.0", True), ("0.4.0.dev1", "0.3.9", True), ("0.4.0b2", "0.3.0", True),
    ("v0.4.0", "0.4.0-rc1", True), ("v0.4.0-rc1", "0.4.0", False), ("0.4.0.dev1", "0.4.0", False),
    ("v0.4.0-rc1", "0.4.0-rc1", False),
])
def test_versionsvergleich(tag, aktuell, neuer):
    assert vs.ist_neuer(tag, aktuell) is neuer


def test_anzeige_ohne_v_und_null():
    assert vs.anzeige("0.4.0") == "0.4"
    assert vs.anzeige("1.0.0") == "1.0"
    assert vs.anzeige("0.4.1") == "0.4.1"


def test_tagesgrenze():
    heute = date(2026, 12, 1)
    assert vs.faellig("", heute)
    assert vs.faellig(None, heute)
    assert vs.faellig("Unsinn", heute)
    assert vs.faellig("2026-11-30", heute)
    assert not vs.faellig("2026-12-01", heute)
    assert vs.faellig("2026-12-24", heute)           # Uhr war verstellt: wieder fragen


def test_suchen_neu_aktuell_und_kopf(monkeypatch):
    holen = _antwort()
    monkeypatch.setattr(vs, "holen", holen)
    e = vs.suchen("0.3.0")
    assert e == vs.Ergebnis(vs.NEU, "9.1.0", "https://github.com/PeterDerGrosse/PasstScho/releases/tag/v9.1.0")
    adresse, kopf, _ = holen.aufrufe[0]
    assert adresse == "https://api.github.com/repos/PeterDerGrosse/PasstScho/releases/latest"
    assert kopf["User-Agent"] == "PasstScho/0.3.0"
    assert set(kopf) == {"User-Agent", "Accept"}         # keine Kennung, kein Konto
    monkeypatch.setattr(vs, "holen", _antwort("v0.3.0"))
    assert vs.suchen("0.3.0").status == vs.AKTUELL


def test_suchen_fremde_url_wird_releases(monkeypatch):
    monkeypatch.setattr(vs, "holen", _antwort(url="https://evil.example/x"))
    assert vs.suchen("0.3.0").url == vs.RELEASES


@pytest.mark.parametrize("fehler", [OSError("kein Netz"), TimeoutError(), ValueError()])
def test_suchen_fehler_still(monkeypatch, fehler):
    def holen(*_a):
        raise fehler
    monkeypatch.setattr(vs, "holen", holen)
    assert vs.suchen().status == vs.NICHT_ERREICHBAR


def test_suchen_404_und_unsinn(monkeypatch):
    import urllib.error

    def nicht_da(url, *_a):
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
    monkeypatch.setattr(vs, "holen", nicht_da)
    assert vs.suchen().status == vs.NICHT_ERREICHBAR
    monkeypatch.setattr(vs, "holen", lambda *_a: b"<html>")
    assert vs.suchen().status == vs.NICHT_ERREICHBAR
    monkeypatch.setattr(vs, "holen", lambda *_a: b'{"message": "Not Found"}')
    assert vs.suchen().status == vs.NICHT_ERREICHBAR


def test_conftest_sperrt_netz(netzwache):
    """Die Sperre schlägt Alarm, auch wenn `suchen` die Ausnahme schluckt: der Versuch steht in `versuche`, und der
    Teardown ließe den Test scheitern (hier leert der Test die Liste selbst)."""
    import socket
    import urllib.request
    with pytest.raises(AssertionError):
        vs.holen(vs.URL, {}, 1.0)
    assert vs.suchen().status == vs.NICHT_ERREICHBAR
    with pytest.raises(AssertionError):
        urllib.request.urlopen("https://example.org")
    with pytest.raises(AssertionError):
        vs._urllib_holen(vs.URL, {}, 1.0)
    s = socket.socket()
    try:
        with pytest.raises(OSError, match="Netzzugriff"):
            s.connect(("93.184.216.34", 443))
    finally:
        s.close()
    assert len(netzwache.versuche) == 5 and netzwache.versuche[0] == vs.URL
    netzwache.versuche.clear()


def test_localhost_bleibt_erlaubt():
    import socket
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    client = socket.socket()
    try:
        client.connect(server.getsockname())
    finally:
        client.close()
        server.close()


def test_suchen_auswertung_wirft_nicht(monkeypatch):
    monkeypatch.setattr(vs, "holen", _antwort("v" + "9" * 5000))
    assert vs.suchen().status == vs.NICHT_ERREICHBAR

    def kaputt(_tag):
        raise RuntimeError("Auswertung")
    monkeypatch.setattr(vs, "holen", _antwort())
    monkeypatch.setattr(vs, "version_tupel", kaputt)
    assert vs.suchen().status == vs.NICHT_ERREICHBAR


# Spendenhinweis (ohne Qt)

def test_spendenhinweis_faellig():
    assert not vs.spendenhinweis_faellig(9, "", False, "0.3.0")
    assert vs.spendenhinweis_faellig(10, "", False, "0.3.0")
    assert not vs.spendenhinweis_faellig(11, "0.3.0", False, "0.3.0")     # in dieser Version schon gezeigt
    assert vs.spendenhinweis_faellig(50, "0.3.0", False, "0.4.0")         # neue Version: noch einmal
    assert not vs.spendenhinweis_faellig(50, "0.4.0", False, "0.4.0")
    assert not vs.spendenhinweis_faellig(50, "", True, "0.4.0")           # abgeschaltet: nie


# Optionen

def test_optionen_laden_schreiben_und_typfest(tmp_path):
    extra = {}
    o, _ = op.laden(extra, tmp_path)
    assert (o.versionssuche, o.exporte, o.spendenhinweis_aus, o.netzhinweis_gezeigt) == (True, 0, False, False)
    neu = replace(o, versionssuche=False, versionssuche_letzte="2026-12-01", exporte=12, spendenhinweis_aus=True,
                  spendenhinweis_version="0.3.0", netzhinweis_gezeigt=True)
    op.schreiben(neu, extra)
    wieder, _ = op.laden(json.loads(json.dumps(extra)), tmp_path)
    assert wieder == neu
    kaputt = {**extra, "exporte": "viele", "versionssuche_letzte": 5, "spendenhinweis_version": None,
              "versionssuche": "nein", "spendenhinweis_aus": 1}
    o, _ = op.laden(kaputt, tmp_path)
    assert (o.exporte, o.versionssuche_letzte, o.spendenhinweis_version) == (0, "", "")
    assert o.versionssuche is True and o.spendenhinweis_aus is False
    assert op.laden({**extra, "exporte": float("inf")}, tmp_path)[0].exporte == 10**9
    assert op.laden({**extra, "exporte": -3}, tmp_path)[0].exporte == 0


def test_mit_zustand_behaelt_zaehler(tmp_path):
    o, _ = op.laden({}, tmp_path)
    laufend = replace(o, exporte=7, versionssuche_letzte="2026-12-01", spendenhinweis_version="0.3.0",
                      netzhinweis_gezeigt=True)
    aus_dialog = replace(o, versionssuche=False, spendenhinweis_aus=True)
    m = aus_dialog.mit_zustand(laufend)
    assert (m.exporte, m.versionssuche_letzte, m.spendenhinweis_version, m.netzhinweis_gezeigt) == (
        7, "2026-12-01", "0.3.0", True)
    assert (m.versionssuche, m.spendenhinweis_aus) == (False, True)


# Lizenzliste und Lizenzordner

def test_wurzeln_wie_requirements():
    namen = set()
    for zeile in (WURZEL / "requirements.txt").read_text(encoding="utf-8").splitlines():
        zeile = zeile.split("#")[0].strip()
        if zeile:
            namen.add(re.match(r"[A-Za-z0-9._-]+", zeile).group(0).lower())
    assert namen - {"pytest"} == {w.lower() for w in lizenzen.WURZELN}


def test_lizenzliste_nicht_leer_mit_pyside_und_schriften():
    liste = lizenzen.pakete()
    namen = {p.name.lower(): p for p in liste}
    assert len(liste) > 20
    assert "pyside6" in namen and "LGPL-3.0" in namen["pyside6"].lizenz
    assert {"qt", "open cascade technology", "ffmpeg", "inter", "atkinson hyperlegible", "python"} <= set(namen)
    assert namen["inter"].lizenz == "OFL-1.1"
    assert all(p.lizenz for p in liste), [p.name for p in liste if not p.lizenz]
    if "ocpsvg" in namen:
        assert namen["ocpsvg"].lizenz == "Apache-2.0"                 # aus der Lizenzdatei erkannt
    assert namen["open cascade technology"].paket == "cadquery-ocp-novtk"
    assert "pytest" not in namen and "torch" not in namen          # nur die Hülle ab den Wurzeln
    assert all(p.link.startswith("http") for p in liste)
    assert all(p.version for p in liste if not p.art)


def test_lizenzliste_aus_datei(tmp_path, monkeypatch):
    datei = tmp_path / "lizenzen.json"
    datei.write_text(json.dumps([{"name": "A", "version": "1", "lizenz": "MIT", "link": "https://a",
                                  "art": "", "fremd": 1}]), encoding="utf-8")
    monkeypatch.setattr(lizenzen, "DATEI", datei)
    assert lizenzen.pakete() == [lizenzen.Paket("A", "1", "MIT", "https://a")]


def test_lizenzordner_fuer_den_bau(tmp_path):
    lizenzen.ordner_schreiben(tmp_path)
    liste = json.loads((tmp_path / "lizenzen.json").read_text(encoding="utf-8"))
    assert any(e["name"] == "PySide6" for e in liste)
    ordner = tmp_path / "lizenzen"
    for name in ("Qt-LGPL-3.0-only.txt", "Qt-GPL-3.0-only.txt", "OCCT-LGPL-2.1.txt", "OCCT-LGPL-Exception-1.0.txt",
                 "FFmpeg-LGPL-2.1.txt", "UEBERSICHT.txt", "Schriften/OFL.txt", "Schriften/OFL-Inter.txt"):
        assert (ordner / name).is_file(), name
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in (ordner / "Qt-LGPL-3.0-only.txt").read_text(encoding="utf-8")
    assert "Version 2.1" in (ordner / "OCCT-LGPL-2.1.txt").read_text(encoding="utf-8")
    assert "FFmpeg" in (ordner / "opencv-python" / "LICENSE-3RD-PARTY.txt").read_text(encoding="utf-8")
    assert (ordner / "build123d" / "NOTICE").is_file()              # Apache-NOTICE aus dem Paket
    assert "PySide6" in (ordner / "UEBERSICHT.txt").read_text(encoding="utf-8")


def test_lizenztexte_im_repo_vollstaendig():
    ordner = WURZEL / "installer" / "lizenzen"
    for name, ende in (("Qt-LGPL-3.0-only.txt", "Library."), ("Qt-GPL-3.0-only.txt", "<http://www.gnu.org/philosophy/why-not-lgpl.html>."),
                       ("OCCT-LGPL-2.1.txt", "That's all there is to it!"),
                       ("FFmpeg-LGPL-2.1.txt", "That's all there is to it!")):
        assert (ordner / name).read_text(encoding="utf-8").rstrip().endswith(ende), name


def test_spec_und_bauen_bat_nehmen_lizenzen_mit():
    spec = (WURZEL / "installer" / "werkzeugkontur.spec").read_text(encoding="utf-8")
    assert '"lizenzen.json"), "werkzeugkontur"' in spec
    assert 'shutil.copytree(LIZENZEN / "lizenzen", PROGRAMM / "lizenzen"' in spec
    # ohne LICENSE (kommt aus Spur B) bricht der Bau ab; nach dem Merge liegt sie im Repository
    assert re.search(r"if not LIZENZ\.is_file\(\):\s*\n\s*raise SystemExit", spec)
    assert 'shutil.copyfile(LIZENZ, PROGRAMM / "LICENSE.txt")' in spec
    bat = (WURZEL / "installer" / "bauen.bat").read_text(encoding="utf-8")
    zeile = next(z for z in bat.splitlines() if "werkzeugkontur.lizenzen" in z)
    assert "--ziel build\\lizenzen" in zeile
    assert bat.index("werkzeugkontur.lizenzen") < bat.index("PyInstaller")
    assert (WURZEL / "src" / "werkzeugkontur" / "bilder" / "kofi.png").is_file()


# Oberfläche

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path):
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Ablage")
    f.ueber_zeigen = lambda d: None
    f.show()
    app.processEvents()
    yield f
    f.close()


def _gespeichert(f) -> dict:
    return json.loads(f.einstellungsdatei.read_text(encoding="utf-8"))


def test_ohne_start_keine_hinweise_und_kein_netz(fenster):
    """In Tests ruft niemand `netz_und_hinweise_starten`: kein Hinweis, keine Suche, Exporte zählen trotzdem."""
    assert fenster.hinweise.sichtbar() == []
    for _ in range(12):
        gui_exportdialog.export_erledigt()
    assert fenster.optionen.exporte == 12
    assert fenster.hinweise.sichtbar() == []
    assert _gespeichert(fenster)["exporte"] == 12


def test_erster_start_nur_netzhinweis(fenster, monkeypatch, link_aufrufe):
    holen = _antwort()
    monkeypatch.setattr(vs, "holen", holen)
    fenster.netz_und_hinweise_starten(heute=date(2026, 12, 1))
    h = fenster.hinweise.finden("netz")
    assert h is not None and "einmal am Tag bei GitHub" in h.label.text() and "Optionen" in h.label.text()
    assert holen.aufrufe == []                         # beim ersten Start noch keine Verbindung
    assert _gespeichert(fenster)["netzhinweis_gezeigt"] is True
    h.knoepfe["ok"].click()
    QApplication.processEvents()
    assert fenster.hinweise.finden("netz") is None
    # zweiter Start: Suche, Hinweis mit Download-Seite
    fenster.netz_und_hinweise_starten(heute=date(2026, 12, 1))
    assert len(holen.aufrufe) == 1
    assert fenster.optionen.versionssuche_letzte == "2026-12-01"
    h = fenster.hinweise.finden("version")
    assert h is not None and h.label.text() == tx("ueber.hinweis.neu", version="9.1")
    h.knoepfe["download"].click()
    assert link_aufrufe == ["https://github.com/PeterDerGrosse/PasstScho/releases/tag/v9.1.0"]
    # am selben Tag nicht noch einmal, am nächsten wieder
    fenster.netz_und_hinweise_starten(heute=date(2026, 12, 1))
    assert len(holen.aufrufe) == 1
    fenster.netz_und_hinweise_starten(heute=date(2026, 12, 2))
    assert len(holen.aufrufe) == 2


def test_suche_abgeschaltet_und_fehler_still(fenster, monkeypatch):
    holen = _antwort()
    monkeypatch.setattr(vs, "holen", holen)
    fenster.optionen = replace(fenster.optionen, netzhinweis_gezeigt=True, versionssuche=False)
    fenster.netz_und_hinweise_starten(heute=date(2026, 12, 1))
    assert holen.aufrufe == [] and fenster.hinweise.sichtbar() == []
    fenster.optionen = replace(fenster.optionen, versionssuche=True)

    def kein_netz(*_a):
        raise OSError("kein Netz")
    monkeypatch.setattr(vs, "holen", kein_netz)
    fenster.netz_und_hinweise_starten(heute=date(2026, 12, 1))
    assert fenster.hinweise.sichtbar() == []
    assert fenster.optionen.versionssuche_letzte == "2026-12-01"       # Versuch zählt, auch ohne Erfolg
    monkeypatch.setattr(vs, "holen", _antwort("v" + __version__))
    fenster.netz_und_hinweise_starten(heute=date(2026, 12, 4))
    assert fenster.hinweise.sichtbar() == []           # aktuell: still


def test_spendenhinweis_nach_zehn_exporten(fenster, link_aufrufe):
    fenster.programm_hinweise = True
    for _ in range(9):
        gui_exportdialog.export_erledigt()
    assert fenster.hinweise.finden("spende") is None
    gui_exportdialog.export_erledigt()
    h = fenster.hinweise.finden("spende")
    assert h is not None and fenster.optionen.spendenhinweis_version == __version__
    assert not h.isWindow()                            # schwebt im Fenster, nicht modal
    h.knoepfe["zu"].click()
    QApplication.processEvents()
    for _ in range(20):
        gui_exportdialog.export_erledigt()
    assert fenster.hinweise.finden("spende") is None   # in dieser Version nur einmal
    # neue Version: noch einmal; Ko-fi-Knopf öffnet die Seite
    fenster.optionen = replace(fenster.optionen, spendenhinweis_version="0.0.1")
    gui_exportdialog.export_erledigt()
    h = fenster.hinweise.finden("spende")
    assert h is not None
    h.knoepfe["bild"].click()
    assert link_aufrufe == [gui_ueber.KOFI_URL]


def test_spendenhinweis_nicht_mehr_anzeigen(fenster):
    fenster.programm_hinweise = True
    fenster.optionen = replace(fenster.optionen, exporte=9)
    gui_exportdialog.export_erledigt()
    fenster.hinweise.finden("spende").knoepfe["aus"].click()
    assert _gespeichert(fenster)["spendenhinweis_aus"] is True
    fenster.optionen = replace(fenster.optionen, spendenhinweis_version="0.0.1")
    gui_exportdialog.export_erledigt()
    assert fenster.hinweise.finden("spende") is None


def test_hinweise_stapeln_unten_rechts(fenster, app):
    fenster.programm_hinweise = True
    fenster._netzhinweis_zeigen()
    fenster._spendenhinweis_zeigen()
    app.processEvents()
    a, b = fenster.hinweise.sichtbar()
    flaeche = fenster.centralWidget()
    rechts = flaeche.width() - gui_ueber.RAND - stil.BREITE_INSPEKTOR - 1           # links neben dem Inspektor
    assert a.geometry().right() == b.geometry().right() == rechts
    assert a.geometry().bottom() < b.geometry().top()
    assert b.geometry().bottom() <= flaeche.height() - gui_ueber.UNTEN_FREI
    fenster._netzhinweis_zeigen()                      # gleiche Art ersetzt
    app.processEvents()
    assert len(fenster.hinweise.sichtbar()) == 2


def test_optionen_dialog_schalter_und_zaehler_bleiben(fenster, app):
    fenster.optionen = replace(fenster.optionen, exporte=5, versionssuche_letzte="2026-12-01")
    dialog = OptionenDialog(fenster.optionen, fenster)
    assert dialog.schalter_versionssuche.isChecked() and not dialog.schalter_spende_aus.isChecked()
    assert len(dialog.schalter_versionssuche.toolTip()) <= 90 and len(dialog.schalter_spende_aus.toolTip()) <= 90
    dialog.schalter_versionssuche.setChecked(False)
    dialog.schalter_spende_aus.setChecked(True)
    fenster.optionen = replace(fenster.optionen, exporte=6)      # zählt weiter, während der Dialog offen ist
    fenster.optionen_anwenden(dialog.ergebnis())
    assert (fenster.optionen.versionssuche, fenster.optionen.spendenhinweis_aus) == (False, True)
    assert (fenster.optionen.exporte, fenster.optionen.versionssuche_letzte) == (6, "2026-12-01")
    dialog.close()


def test_netzhinweis_oeffnet_optionen_allgemein(fenster):
    gesehen = []
    fenster.optionen_abfrage = lambda o: gesehen.append(OptionenDialog.zuletzt) or None
    OptionenDialog.zuletzt = "drucker"
    fenster._netzhinweis_zeigen().knoepfe["optionen"].click()
    assert gesehen == ["allgemein"]


def test_ueber_dialog_inhalt_und_links(fenster, link_aufrufe):
    d = fenster.ueber_oeffnen()
    assert __version__ in d.label_version.text()
    assert d.label_copyright.text() == "© 2026 Peter Roth (PeterDerGrosse)"
    assert d.windowTitle() == "Über PasstScho"
    assert not d.knopf_kofi.icon().isNull()            # Bild aus bilder/kofi.png
    d.knopf_kofi.click()
    d.link_gpl.linkActivated.emit(gui_ueber.GPL_URL)
    d.link_github.linkActivated.emit(gui_ueber.GITHUB_URL)
    assert link_aufrufe == ["https://ko-fi.com/U4Y02BCIKA", "https://www.gnu.org/licenses/gpl-3.0.html",
                            "https://github.com/PeterDerGrosse/PasstScho"]
    for k in (d.knopf_kofi, d.knopf_suchen, d.knopf_lizenzen):
        assert len(k.toolTip()) <= 90
    d.close()


def _kein_netz(*_a):
    raise OSError("kein Netz")


@pytest.mark.parametrize("holen, text, download", [
    (_antwort(), "PasstScho 9.1 ist da.", True),
    (_antwort("v" + __version__), "PasstScho ist aktuell.", False),
    (_kein_netz, "GitHub war nicht erreichbar. Später noch einmal versuchen.", False),
    (_antwort("v" + "9" * 5000), "GitHub war nicht erreichbar. Später noch einmal versuchen.", False),
])
def test_jetzt_suchen_meldet_sichtbar(fenster, monkeypatch, link_aufrufe, holen, text, download):
    monkeypatch.setattr(vs, "holen", holen)
    fenster.programm_hinweise = True
    d = fenster.ueber_oeffnen()
    d.show()
    d.knopf_suchen.click()
    assert d.label_ergebnis.isVisible() and d.label_ergebnis.text() == text
    assert d.knopf_download.isVisible() is download
    assert fenster.hinweise.sichtbar() == []           # das Ergebnis steht im Dialog, kein zweiter Hinweis
    if download:
        d.knopf_download.click()
        assert link_aufrufe == ["https://github.com/PeterDerGrosse/PasstScho/releases/tag/v9.1.0"]
    d.close()


def test_lizenzen_dialog(fenster, link_aufrufe):
    d = fenster.ueber_oeffnen()
    gezeigt = []
    d.lizenzen_zeigen = gezeigt.append
    liste = d.lizenzen_oeffnen()
    assert gezeigt == [liste]
    t = liste.tabelle
    assert t.rowCount() == len(liste.pakete) > 20 and t.columnCount() == 4
    namen = [t.item(i, 0).text() for i in range(t.rowCount())]
    assert "PySide6" in namen and "Qt (in PySide6)" in namen and "Inter (Schrift)" in namen
    zeile = namen.index("PySide6")
    assert t.item(zeile, 1).text() and "LGPL" in t.item(zeile, 2).text()
    t.cellDoubleClicked.emit(zeile, 3)
    assert link_aufrufe == [liste.pakete[zeile].link]
    liste.close()
    d.close()


def test_hilfefenster_oeffnet_ueber(fenster):
    gezeigt = []
    fenster.ueber_zeigen = gezeigt.append
    h = fenster.hilfe_oeffnen()
    h.knopf_ueber.click()
    assert len(gezeigt) == 1 and isinstance(gezeigt[0], gui_ueber.UeberDialog)
    h.close()


def test_hintergrund_thread_meldet_im_gui_thread(app, monkeypatch):
    """Die echte Suche läuft im Thread; das Ergebnis kommt über das Signal im GUI-Thread an."""
    import threading
    import time
    monkeypatch.setattr(vs, "holen", _antwort())
    p = gui_ueber.Versionspruefer()
    p.im_hintergrund = True
    angekommen = []
    p.fertig.connect(lambda e: angekommen.append((e.status, threading.current_thread() is threading.main_thread())))
    assert p.starten()
    ende = time.monotonic() + 5
    while not angekommen and time.monotonic() < ende:
        app.processEvents()
        time.sleep(0.01)
    assert angekommen == [(vs.NEU, True)]
    assert not p.laeuft


def _warten(app, bedingung, sekunden=5.0):
    import time
    ende = time.monotonic() + sekunden
    while not bedingung() and time.monotonic() < ende:
        app.processEvents()
        time.sleep(0.01)
    return bedingung()


def test_thread_fehler_gibt_jetzt_suchen_frei(fenster, app, monkeypatch):
    """Wirft die Suche im Thread (hier: Auswertung kaputt), kommt trotzdem ein Ergebnis, und „Jetzt suchen“ ist
    danach wieder frei."""
    def kaputt():
        raise RuntimeError("Auswertung")
    monkeypatch.setattr(vs, "suchen", kaputt)
    d = fenster.ueber_oeffnen()
    d.pruefer.im_hintergrund = True
    d.show()
    d.knopf_suchen.click()
    assert _warten(app, lambda: d.knopf_suchen.isEnabled())
    assert d.label_ergebnis.text() == tx("ueber.dialog.nicht_erreichbar") and not d.pruefer.laeuft
    monkeypatch.setattr(vs, "suchen", lambda: vs.Ergebnis(vs.AKTUELL, __version__, vs.RELEASES))
    d.knopf_suchen.click()
    assert _warten(app, lambda: d.label_ergebnis.text() == tx("ueber.dialog.aktuell"))
    d.close()


def test_thread_weg_am_hauptfenster(fenster, app, monkeypatch):
    """Start-Suche im echten Thread: das Ergebnis erreicht die gebundenen Slots des Hauptfensters (Hinweis „ist
    da“) im GUI-Thread."""
    monkeypatch.setattr(vs, "holen", _antwort())
    fenster.versionspruefer.im_hintergrund = True
    fenster.optionen = replace(fenster.optionen, netzhinweis_gezeigt=True)
    fenster.netz_und_hinweise_starten(heute=date(2026, 12, 1))
    assert _warten(app, lambda: fenster.hinweise.finden("version") is not None)
    h = fenster.hinweise.finden("version")
    assert h.thread() is app.thread()                  # im GUI-Thread angelegt
    assert not fenster.versionspruefer.laeuft


def test_geloeschtes_fenster_zaehlt_nicht_mehr(app, tmp_path):
    from PySide6.QtCore import QCoreApplication, QEvent
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    gui_exportdialog.export_erledigt()                 # kein Fehler, kein Schreiben
    assert not (tmp_path / "einstellungen.json").exists() or "exporte" not in (
        tmp_path / "einstellungen.json").read_text(encoding="utf-8")


def test_optionen_allgemein_mit_kofi_karte(fenster, link_aufrufe):
    """Ko-fi in Optionen › Allgemein (Peter, 01.12.2026), auch wenn der Spendenhinweis aus ist."""
    from werkzeugkontur.sprache import tx
    fenster.optionen = replace(fenster.optionen, spendenhinweis_aus=True)
    dialog = OptionenDialog(fenster.optionen, fenster)
    assert "Hingabe" in tx("optionen.unterstuetzen.text")
    assert not dialog.knopf_kofi.icon().isNull()
    dialog.knopf_kofi.click()
    assert link_aufrufe == [gui_ueber.KOFI_URL]
    dialog.close()


def test_optionen_allgemein_lizenzzeile_und_ueber_knopf(fenster, monkeypatch):
    """Lizenzzeile und Knopf „Über PasstScho und Lizenzen …“ in Optionen › Allgemein (Peter, 03.12.2026)."""
    gezeigt, gesehen = [], []
    fenster.ueber_zeigen = gezeigt.append

    def exec_(dialog):                 # statt modal zu laufen: prüfen und Knopf drücken
        gesehen.append(dialog.label_lizenz.text())
        assert len(dialog.knopf_ueber.toolTip()) <= 90
        dialog.knopf_ueber.click()
        return 0
    monkeypatch.setattr(OptionenDialog, "exec", exec_)
    assert fenster._optionen_dialog(fenster.optionen) is None
    assert __version__ in gesehen[0] and "GPL-3.0-or-later" in gesehen[0]
    assert len(gezeigt) == 1 and isinstance(gezeigt[0], gui_ueber.UeberDialog)
