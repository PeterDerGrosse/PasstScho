# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 122: unbenutzte Fotos in Bibliothek/Fotos finden und in den Papierkorb verschieben."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from werkzeugkontur.bibliothek import (DATEI_WERKZEUG, ORDNER_FOTOS, fotos_aufraeumen, unbenutzte_fotos)

HASH_A = "ab12cd34ef56"
HASH_B = "0123456789ab"


def _datei(pfad, inhalt=b"x" * 10):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_bytes(inhalt)
    return pfad


def _werkzeug(bib, ordner, bild):
    (bib / ordner).mkdir(parents=True, exist_ok=True)
    (bib / ordner / DATEI_WERKZEUG).write_text(json.dumps({"kennung": ordner, "herkunft": {"bild": bild}}),
                                              encoding="utf-8")


@pytest.fixture
def haupt(tmp_path):
    """Hauptordner: Zange verweist auf Foto A (mit Korrektur), Foto B (mit Korrektur) ist unbenutzt, dazu fremde
    Dateien direkt in Fotos/ und in einem Ordner ohne Prüfsummen-Namen."""
    haupt = tmp_path / "Haupt"
    bib = haupt / "Bibliothek"
    fotos = bib / ORDNER_FOTOS
    _datei(fotos / HASH_A / "Zange.jpg")
    _datei(fotos / HASH_A / "Zange.korrektur.png")
    _datei(fotos / HASH_B / "Alt.jpg", b"y" * 100)
    _datei(fotos / HASH_B / "Alt.korrektur.png", b"z" * 20)
    _datei(fotos / "notiz.txt")
    _datei(fotos / "eigene" / "bild.jpg")
    _werkzeug(bib, "zange", f"Fotos\\{HASH_A.upper()}\\zange.JPG")       # andere Schreibweise zählt auch
    (haupt / "Einsätze").mkdir(parents=True)
    return haupt


def test_findet_nur_unbenutzte_fotos_der_ablage(haupt):
    bib = haupt / "Bibliothek"
    fund = unbenutzte_fotos(bib, [haupt / "Einsätze"])
    assert fund.fehler == []
    assert sorted(p.name for p in fund.dateien) == ["Alt.jpg", "Alt.korrektur.png"]
    assert fund.groesse == 120
    # fremde Dateien bleiben außen vor
    assert all(p.parent.name == HASH_B for p in fund.dateien)


def test_verweise_aus_verlauf_und_einsatz_schuetzen(haupt):
    bib = haupt / "Bibliothek"
    # Verlauf (Rückgängig nach dem Löschen): als Pfad im Speicher
    assert unbenutzte_fotos(bib, verweise=[f"Fotos/{HASH_B}/Alt.jpg"]).dateien == []
    # übernommener Stand in einem Einsatz (Block 109): irgendwo in der JSON
    (haupt / "Einsätze" / "E.json").write_text(json.dumps(
        {"staende": {"k1": {"herkunft": {"bild": f"Fotos/{HASH_B}/Alt.jpg"}}}}), encoding="utf-8")
    assert unbenutzte_fotos(bib, [haupt / "Einsätze"]).dateien == []


def test_unlesbare_datei_verhindert_aufraeumen(haupt):
    bib = haupt / "Bibliothek"
    (bib / "kaputt").mkdir()
    (bib / "kaputt" / DATEI_WERKZEUG).write_text("{kein json", encoding="utf-8")
    fund = unbenutzte_fotos(bib)
    assert fund.fehler and "kaputt" in fund.fehler[0]


def test_aufraeumen_verschiebt_in_den_papierkorb_und_entfernt_leere_ordner(haupt, tmp_path):
    bib = haupt / "Bibliothek"
    korb = tmp_path / "Papierkorb"
    korb.mkdir()

    def papierkorb(pfad):
        pfad.rename(korb / pfad.name)
        return True
    fund = unbenutzte_fotos(bib)
    verschoben, fehler = fotos_aufraeumen(fund.dateien, bib, papierkorb)
    assert fehler == [] and len(verschoben) == 2
    assert sorted(p.name for p in korb.iterdir()) == ["Alt.jpg", "Alt.korrektur.png"]
    fotos = bib / ORDNER_FOTOS
    assert not (fotos / HASH_B).exists()                              # leerer Prüfsummen-Ordner entfernt
    assert (fotos / HASH_A / "Zange.jpg").is_file() and (fotos / HASH_A / "Zange.korrektur.png").is_file()
    assert (fotos / "notiz.txt").is_file() and (fotos / "eigene" / "bild.jpg").is_file()


def test_aufraeumen_fasst_nur_die_ablage_an_und_loescht_nie(haupt, tmp_path):
    bib = haupt / "Bibliothek"
    fremd = _datei(tmp_path / "anderswo" / "foto.jpg")
    verschoben, fehler = fotos_aufraeumen([fremd, bib / ORDNER_FOTOS / "notiz.txt"], bib, lambda p: pytest.fail(p))
    assert verschoben == [] and len(fehler) == 2 and fremd.is_file()
    # Papierkorb verweigert: die Datei bleibt liegen, der Ordner auch
    ziel = bib / ORDNER_FOTOS / HASH_B / "Alt.jpg"
    verschoben, fehler = fotos_aufraeumen([ziel], bib, lambda p: False)
    assert verschoben == [] and fehler and ziel.is_file()


def test_ohne_fotoordner_nichts_zu_tun(tmp_path):
    fund = unbenutzte_fotos(tmp_path / "Bibliothek")
    assert fund.dateien == [] and fund.groesse == 0 and fund.fehler == []


def test_verweis_mit_umweg_schuetzt_trotzdem(haupt):
    """Review R2: Verweis und gefundene Datei bekommen denselben Schlüssel, auch über `..` im Pfad."""
    bib = haupt / "Bibliothek"
    umweg = bib / ORDNER_FOTOS / "eigene" / ".." / HASH_B / "Alt.jpg"
    assert unbenutzte_fotos(bib, verweise=[str(umweg)]).dateien == []


def test_unlesbarer_ordner_meldet_fehler(haupt, monkeypatch):
    """Review R3: Lesefehler beim Durchsuchen landen in `fehler`, nichts entkommt als Ausnahme."""
    import pathlib
    bib = haupt / "Bibliothek"
    echt = pathlib.Path.iterdir

    def iterdir(self):
        if self.name == HASH_B:
            raise PermissionError(13, "Zugriff verweigert", str(self))
        return echt(self)
    monkeypatch.setattr(pathlib.Path, "iterdir", iterdir)
    fund = unbenutzte_fotos(bib, [haupt / "Einsätze"])
    assert fund.fehler and HASH_B in fund.fehler[0]


def test_unlesbarer_einsatzordner_meldet_fehler(haupt, monkeypatch):
    def walk(ordner, onerror=None):
        onerror(PermissionError(13, "Zugriff verweigert", str(ordner / "gesperrt")))
        return iter(())
    monkeypatch.setattr(os, "walk", walk)
    fund = unbenutzte_fotos(haupt / "Bibliothek", [haupt / "Einsätze"])
    assert fund.fehler and "gesperrt" in fund.fehler[0]


def test_ausnahme_im_papierkorb_haelt_die_uebrigen_nicht_auf(haupt):
    """Review R4: jede Datei für sich, eine Ausnahme wird Fehlerzeile, der Rest wird verschoben."""
    bib = haupt / "Bibliothek"
    fund = unbenutzte_fotos(bib)

    def papierkorb(pfad):
        if pfad.name == "Alt.jpg":
            raise RuntimeError("kaputt")
        return True
    verschoben, fehler = fotos_aufraeumen(fund.dateien, bib, papierkorb)
    assert [p.name for p in verschoben] == ["Alt.korrektur.png"]
    assert len(fehler) == 1 and "kaputt" in fehler[0]


# Knopf in den Optionen

@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_knopf_in_den_optionen_fragt_und_verschiebt(app, haupt, tmp_path):
    from werkzeugkontur import optionen as op
    from werkzeugkontur.gui_optionen import OptionenDialog
    d = OptionenDialog(op.Optionen(haupt))
    assert d.knopf_fotos_aufraeumen.text() == "Unbenutzte Fotos aufräumen …"
    fragen, meldungen, korb = [], [], []
    d.meldung = lambda titel, text: meldungen.append(text)
    d.papierkorb = lambda p: korb.append(p.name) or p.unlink() is None
    # Abbrechen: nichts passiert; die Rückfrage nennt Anzahl und Größe
    d.rueckfrage = lambda titel, text: fragen.append(text) or False
    assert d.fotos_aufraeumen() == [] and korb == []
    assert fragen[0].startswith("1 Foto und 1 Korrektur (1 KB)") and "Papierkorb" in fragen[0]
    # ein Foto, das nur noch der Verlauf kennt (Rückgängig nach dem Löschen), bleibt
    d.foto_verweise = lambda: [f"Fotos/{HASH_B}/Alt.jpg"]
    assert d.fotos_aufraeumen() == [] and "Keine unbenutzten Fotos" in meldungen[-1]
    d.foto_verweise = list
    d.rueckfrage = lambda titel, text: True
    assert len(d.fotos_aufraeumen()) == 2 and sorted(korb) == ["Alt.jpg", "Alt.korrektur.png"]
    assert "2 Dateien in den Papierkorb verschoben" in meldungen[-1]
    assert not (haupt / "Bibliothek" / ORDNER_FOTOS / HASH_B).exists()
    d.deleteLater()


def test_verlauf_merkt_sich_die_fotos_geloeschter_werkzeuge(app, tmp_path):
    from werkzeugkontur.ablage import Ablage
    from werkzeugkontur.bibliothek import Bibliothek, Eintrag
    from werkzeugkontur.geometrie import Kontur, Segment
    from werkzeugkontur.gui_bibliothek import BibliothekAnsicht
    p = [(0.0, 0.0), (50.0, 0.0), (50.0, 20.0), (0.0, 20.0)]
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    e = Eintrag("Stab", Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)]), kennung="stab")
    e.herkunft.bild = f"Fotos/{HASH_A}/Stab.jpg"
    bib.speichern(e)
    a = BibliothekAnsicht()
    a.laden(Ablage(haupt))
    a.rueckfrage = lambda titel, text: True
    assert a.verlauf_fotos() == [] and a.loeschen("stab")
    assert a.verlauf_fotos() == [f"Fotos/{HASH_A}/Stab.jpg"]
    a.deleteLater()


def test_zweite_suche_mit_fehler_bricht_ab(app, haupt, monkeypatch):
    """Review K1 und R1: Verweise gehen immer mit; scheitert die frische Suche, wird nichts verschoben."""
    from werkzeugkontur import bibliothek as bib
    from werkzeugkontur import optionen as op
    from werkzeugkontur.gui_optionen import OptionenDialog
    d = OptionenDialog(op.Optionen(haupt))
    meldungen, korb, fragen = [], [], []
    d.meldung = lambda titel, text: meldungen.append(text)
    d.papierkorb = lambda p: korb.append(p) or True
    d.rueckfrage = lambda titel, text: fragen.append(text) or True
    gesehen = []
    echt = bib.unbenutzte_fotos

    def suche(ordner, weitere=(), verweise=()):
        gesehen.append(list(verweise))
        fund = echt(ordner, weitere, verweise)
        if len(gesehen) == 2:
            fund.fehler.append("E.json: gesperrt")
        return fund
    monkeypatch.setattr(bib, "unbenutzte_fotos", suche)
    d.foto_verweise = lambda: ["C:/irgendwo/offen.jpg"]
    assert d.fotos_aufraeumen() == [] and korb == []
    assert gesehen[0] == gesehen[1] == ["C:/irgendwo/offen.jpg"]
    assert str(haupt / "Bibliothek" / ORDNER_FOTOS) in fragen[0]          # Rückfrage nennt den Ordner
    assert "Nicht aufgeräumt" in meldungen[-1] and "gesperrt" in meldungen[-1]
    d.deleteLater()


def test_optionen_zaehlen_die_korrektur_der_linie_nicht_als_foto(app, haupt):
    """Block 144: `<Stamm>.korrektur_linie.png` ist eine Korrektur wie `<Stamm>.korrektur.png` (ist_korrekturdatei)."""
    from werkzeugkontur import optionen as op
    from werkzeugkontur.gui_optionen import OptionenDialog
    _datei(haupt / "Bibliothek" / ORDNER_FOTOS / HASH_B / "Alt.korrektur_linie.png", b"l" * 20)
    d = OptionenDialog(op.Optionen(haupt))
    fragen = []
    d.meldung = lambda titel, text: None
    d.rueckfrage = lambda titel, text: fragen.append(text) or False
    assert d.fotos_aufraeumen() == []
    assert fragen[0].startswith("1 Foto und 2 Korrekturen"), fragen[0]
    d.deleteLater()
