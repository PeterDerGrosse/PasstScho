# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 110: Originalfotos in der Ablage (Bibliothek/Fotos/<Prüfsumme>/<Originalname>)."""

import json
import logging
import os
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from werkzeugkontur import bibliothek_export as be
from werkzeugkontur import sicherung as si
from werkzeugkontur.ablage_beobachter import fingerabdruck
from werkzeugkontur.bibliothek import (
    DATEI_WERKZEUG, ORDNER_FOTOS, Bibliothek, Eintrag, Herkunft, foto_ablegen, foto_aufloesen, foto_pruefsumme,
)
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.korrektur import Korrektur


def _rechteck(laenge: float = 40.0, breite: float = 20.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _foto(ordner: Path, name: str = "Zange.jpg", inhalt: bytes = b"JPEG-Inhalt") -> Path:
    ordner.mkdir(parents=True, exist_ok=True)
    pfad = ordner / name
    pfad.write_bytes(inhalt)
    return pfad


def _eintrag(name: str, foto: str, kennung: str) -> Eintrag:
    return Eintrag(name, _rechteck(), kennung=kennung, herkunft=Herkunft(bild=foto, datum="2026-11-26T10:00:00"))


def test_uebernahme_kopiert_und_speichert_relativ(tmp_path):
    foto = _foto(tmp_path / "Handy")
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    e = bib.speichern(_eintrag("Zange 1", str(foto), "z1"))
    summe = foto_pruefsumme(foto)
    assert len(summe) == 12
    assert e.herkunft.bild == f"Fotos/{summe}/Zange.jpg"                    # relativ, mit Schrägstrichen
    daten = json.loads((e.ordner / DATEI_WERKZEUG).read_text(encoding="utf-8"))
    assert daten["herkunft"]["bild"] == f"Fotos/{summe}/Zange.jpg"
    assert e.fotopfad == bib.ordner / ORDNER_FOTOS / summe / "Zange.jpg"
    assert e.fotopfad.read_bytes() == foto.read_bytes()
    neu = Bibliothek.oeffnen(bib.ordner).eintrag("z1")
    assert neu.fotopfad == e.fotopfad and neu.fotopfad.is_file()


def test_gleicher_inhalt_liegt_nur_einmal_da(tmp_path):
    a = _foto(tmp_path / "A")
    b = _foto(tmp_path / "B")                                              # gleicher Name, gleicher Inhalt
    c = _foto(tmp_path / "C", inhalt=b"anderes Foto")
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    e1 = bib.speichern(_eintrag("Eins", str(a), "e1"))
    e2 = bib.speichern(_eintrag("Zwei", str(b), "e2"))
    e3 = bib.speichern(_eintrag("Drei", str(c), "e3"))
    assert e1.herkunft.bild == e2.herkunft.bild != e3.herkunft.bild
    ordner = sorted(p.name for p in (bib.ordner / ORDNER_FOTOS).iterdir())
    assert len(ordner) == 2
    assert [p.name for p in e1.fotopfad.parent.iterdir()] == ["Zange.jpg"]


def test_korrektur_kommt_mit_und_wird_ueberschrieben(tmp_path):
    foto = _foto(tmp_path / "Handy")
    korrektur = Korrektur.dateipfad(foto)
    korrektur.write_bytes(b"Striche 1")
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    e = bib.speichern(_eintrag("Zange 1", str(foto), "z1"))
    kopie = Korrektur.dateipfad(e.fotopfad)
    assert kopie.name == "Zange.korrektur.png" and kopie.read_bytes() == b"Striche 1"
    korrektur.write_bytes(b"Striche 2")                                    # neue Pinselstriche, neue Übernahme
    bib.speichern(_eintrag("Zange 2", str(foto), "z2"))
    assert kopie.read_bytes() == b"Striche 2"


def test_kopie_wird_nicht_in_sich_selbst_kopiert(tmp_path):
    """Weiterbearbeiten öffnet die Kopie; die Korrektur landet daneben. Ersetzen danach bleibt im selben Ordner."""
    foto = _foto(tmp_path / "Handy")
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    e = bib.speichern(_eintrag("Zange 1", str(foto), "z1"))
    kopie = e.fotopfad
    Korrektur.dateipfad(kopie).write_bytes(b"neue Striche")                 # Pinselstriche in der Erfassung
    e.herkunft = Herkunft(bild=str(kopie))                                  # so liefert es eintrag_aus_erkennung
    e = bib.speichern(e)
    assert e.herkunft.bild == f"Fotos/{kopie.parent.name}/Zange.jpg"
    assert [p.name for p in (bib.ordner / ORDNER_FOTOS).iterdir()] == [kopie.parent.name]
    assert Korrektur.dateipfad(kopie).read_bytes() == b"neue Striche"


def test_fotopfad_relativ_absolut_und_leer(tmp_path):
    bib_ordner = tmp_path / "Bibliothek"
    assert foto_aufloesen("Fotos/ab12cd34ef56/Zange.jpg", bib_ordner) == bib_ordner / "Fotos/ab12cd34ef56/Zange.jpg"
    assert foto_aufloesen(str(tmp_path / "x.jpg"), bib_ordner) == tmp_path / "x.jpg"
    assert foto_aufloesen("", bib_ordner) is None
    assert foto_aufloesen("Fotos/a/b.jpg", None) is None
    e = _eintrag("Ohne Ordner", "Fotos/a/b.jpg", "o1")
    assert e.fotopfad is None                                              # noch nicht gespeichert
    assert _eintrag("Alt", "C:/alt/Foto.jpeg", "a1").fotopfad == Path("C:/alt/Foto.jpeg")
    assert foto_ablegen(bib_ordner, "Fotos/a/b.jpg") == "Fotos/a/b.jpg"     # relativ: nichts anfassen
    assert not bib_ordner.exists()


def test_fehlendes_foto_bleibt_absolut(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    fehlt = str(tmp_path / "weg" / "Foto.jpg")
    e = bib.speichern(_eintrag("Weg", fehlt, "w1"))
    assert e.herkunft.bild == fehlt and not (bib.ordner / ORDNER_FOTOS).exists()


def _alter_eintrag(bib_ordner: Path, name: str, kennung: str, foto: str) -> Path:
    """werkzeug.json wie vor Block 110: absoluter Fotopfad, ein unbekanntes Feld zum Prüfen des Umschreibens."""
    e = _eintrag(name, foto, kennung)
    daten = e.nach_json()
    daten["fremd"] = {"bleibt": True}
    ordner = bib_ordner / f"{name}-{kennung}"
    ordner.mkdir(parents=True)
    pfad = ordner / DATEI_WERKZEUG
    pfad.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    return pfad


def test_nachziehen_alter_eintraege(tmp_path, caplog):
    foto = _foto(tmp_path / "Handy")
    Korrektur.dateipfad(foto).write_bytes(b"Striche")
    bib_ordner = tmp_path / "Bibliothek"
    da = _alter_eintrag(bib_ordner, "Zange", "z1", str(foto))
    auch = _alter_eintrag(bib_ordner, "Zange zwei", "z2", str(foto))
    fehlt = _alter_eintrag(bib_ordner, "Weg", "w1", str(tmp_path / "weg.jpg"))
    fehlt_vorher = fehlt.read_bytes()
    with caplog.at_level(logging.INFO, logger="werkzeugkontur"):
        bib = Bibliothek.oeffnen(bib_ordner)
    summe = foto_pruefsumme(foto)
    for datei, kennung in ((da, "z1"), (auch, "z2")):
        daten = json.loads(datei.read_text(encoding="utf-8"))
        assert daten["herkunft"]["bild"] == f"Fotos/{summe}/Zange.jpg"
        assert daten["fremd"] == {"bleibt": True}                         # nur herkunft.bild umgeschrieben
        assert bib.eintrag(kennung).fotopfad.read_bytes() == foto.read_bytes()
    assert Korrektur.dateipfad(bib.eintrag("z1").fotopfad).read_bytes() == b"Striche"
    assert fehlt.read_bytes() == fehlt_vorher                              # fehlendes Foto: unverändert
    zeilen = [r.getMessage() for r in caplog.records]
    assert sum("in die Ablage kopiert" in z for z in zeilen) == 2
    assert sum("fehlt" in z for z in zeilen) == 1

    # Zweites Laden schreibt nichts mehr (kein Endlos-Neuladen über den Beobachter) und meldet nicht noch einmal
    stand = fingerabdruck(bib_ordner, 1)
    zeiten = {p: p.stat().st_mtime_ns for p in (da, auch, fehlt)}
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="werkzeugkontur"):
        bib.laden()
    assert fingerabdruck(bib_ordner, 1) == stand
    assert {p: p.stat().st_mtime_ns for p in (da, auch, fehlt)} == zeiten
    assert not caplog.records


def test_fotos_ordner_ist_kein_werkzeug(tmp_path):
    foto = _foto(tmp_path / "Handy")
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(_eintrag("Zange", str(foto), "z1"))
    neu = Bibliothek.oeffnen(bib.ordner)
    assert list(neu.eintraege) == ["z1"] and neu.fehler == []


def test_loeschen_laesst_das_foto(tmp_path):
    foto = _foto(tmp_path / "Handy")
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    kopie = bib.speichern(_eintrag("Zange", str(foto), "z1")).fotopfad
    bib.loeschen("z1")
    assert kopie.is_file()                                                 # Rückgängig braucht es noch


def test_export_und_import_mit_fotos(tmp_path):
    haupt = tmp_path / "Quelle"
    foto = _foto(tmp_path / "Handy")
    Korrektur.dateipfad(foto).write_bytes(b"Striche")
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    e = bib.speichern(_eintrag("Zange", str(foto), "z1"))
    rel = e.herkunft.bild
    z = be.exportieren(haupt, be.WERKZEUGE, tmp_path / "w.zip")
    with zipfile.ZipFile(z) as arch:
        namen = arch.namelist()
    assert f"Bibliothek/{rel}" in namen and f"Bibliothek/{rel[:-4]}.korrektur.png" in namen

    leer = tmp_path / "Leer"
    leer.mkdir()
    v = be.vorschau(leer, z)
    assert [p.kennung for p in v.posten] == ["z1"] and v.fehlerhaft == 0    # Fotos ist kein Eintrag
    bericht = be.importieren(leer, z, be.UEBERSPRINGEN)
    assert bericht.importiert == 1 and bericht.fehlerhaft == 0 and bericht.fotos == 2
    ziel = Bibliothek.oeffnen(leer / "Bibliothek")
    assert ziel.eintrag("z1").fotopfad.read_bytes() == foto.read_bytes() and ziel.fehler == []

    # Ziel hat den Eintrag schon, aber nicht das Foto: übersprungen, das Foto kommt trotzdem dazu
    for p in (leer / "Bibliothek" / ORDNER_FOTOS).rglob("*"):
        if p.is_file():
            p.unlink()
    bericht = be.importieren(leer, z, be.UEBERSPRINGEN)
    assert bericht.uebersprungen == 1 and bericht.fotos == 2 and bericht.geaendert
    assert ziel.eintrag("z1").fotopfad.is_file()
    bericht = be.importieren(leer, z, be.ERSETZEN)                          # vorhanden: nichts überschrieben
    assert bericht.ersetzt == 1 and bericht.fotos == 0


def test_sicherung_enthaelt_die_fotos(tmp_path):
    haupt = tmp_path / "H"
    foto = _foto(tmp_path / "Handy")
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    rel = bib.speichern(_eintrag("Zange", str(foto), "z1")).herkunft.bild
    ergebnis = si.sichern(haupt, tmp_path / "Ziel")
    with zipfile.ZipFile(ergebnis.pfad) as z:
        assert f"Bibliothek/{rel}" in z.namelist()


def test_namensvorschlag_mit_relativem_pfad(tmp_path):
    from werkzeugkontur.gui_bibliothek import BibliothekAnsicht
    foto = _foto(tmp_path / "Handy", "Werkbank.jpg")
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    e = bib.speichern(_eintrag("Werkbank 2", str(foto), "w1"))
    assert e.herkunft.bild.startswith("Fotos/")
    assert BibliothekAnsicht.ist_namensvorschlag(e)
    e.name = "Kombizange"
    assert not BibliothekAnsicht.ist_namensvorschlag(e)


@pytest.mark.parametrize("bild", ["", "Fotos/ab12cd34ef56/Zange.jpg"])
def test_relativ_oder_leer_fasst_die_platte_nicht_an(tmp_path, bild):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    e = bib.speichern(_eintrag("Zange", bild, "z1"))
    assert e.herkunft.bild == bild and not (bib.ordner / ORDNER_FOTOS).exists()


# Review-Befunde

@pytest.mark.parametrize("name", ["Bibliothek/Fotos/ab/C:x.py", "Bibliothek/Fotos/119800cd50f6/C:x.py",
                                  "Bibliothek/Zange-z1/D:boese.txt"])
def test_zip_mit_laufwerk_mitten_im_pfad_wird_abgelehnt(tmp_path, name):
    z = tmp_path / "boese.zip"
    with zipfile.ZipFile(z, "w") as arch:
        arch.writestr(be.KENNUNG, json.dumps({"programm": "Werkzeugkontur", "bereich": be.WERKZEUGE, "format": 1}))
        arch.writestr(name, b"print('x')")
    ziel = tmp_path / "Ziel"
    ziel.mkdir()
    with pytest.raises(ValueError):
        be.importieren(ziel, z)
    with pytest.raises(ValueError):
        si._sicherer_pfad(name)
    assert list(ziel.rglob("*")) == []


def test_import_nur_fotos_ordner_mit_pruefsumme(tmp_path):
    z = tmp_path / "w.zip"
    with zipfile.ZipFile(z, "w") as arch:
        arch.writestr(be.KENNUNG, json.dumps({"programm": "Werkzeugkontur", "bereich": be.WERKZEUGE, "format": 1}))
        arch.writestr("Bibliothek/Fotos/kein-hash/x.jpg", b"x")
        arch.writestr("Bibliothek/Fotos/119800cd50f6/Zange.jpg", b"y")
    ziel = tmp_path / "Ziel"
    ziel.mkdir()
    bericht = be.importieren(ziel, z)
    assert bericht.fotos == 1 and bericht.fehlerhaft == 0
    assert (ziel / "Bibliothek/Fotos/119800cd50f6/Zange.jpg").is_file()
    assert not (ziel / "Bibliothek/Fotos/kein-hash").exists()


def test_relativer_quellpfad_wird_kopiert(tmp_path, monkeypatch):
    _foto(tmp_path / "Start")
    monkeypatch.chdir(tmp_path / "Start")                                  # python -m werkzeugkontur Zange.jpg
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    e = bib.speichern(_eintrag("Zange", "Zange.jpg", "z1"))
    assert e.herkunft.bild.startswith("Fotos/") and e.fotopfad.is_file()


def test_relative_pfade_mit_punktpunkt_gelten_nicht(tmp_path):
    bib_ordner = tmp_path / "Bibliothek"
    assert foto_aufloesen("Fotos/../../geheim.jpg", bib_ordner) is None
    assert foto_aufloesen("../geheim.jpg", bib_ordner) is None
    with pytest.raises(ValueError):
        foto_ablegen(bib_ordner, "../geheim.jpg")
    bib = Bibliothek.oeffnen(bib_ordner)
    e = bib.speichern(_eintrag("Weg", "Fotos/../../geheim.jpg", "w1"))   # bleibt stehen, Speichern geht weiter
    assert e.herkunft.bild == "Fotos/../../geheim.jpg" and e.fotopfad is None


def test_nachziehen_ueberschreibt_neuere_korrektur_an_der_kopie_nicht(tmp_path):
    foto = _foto(tmp_path / "Handy")
    k_original = Korrektur.dateipfad(foto)
    k_original.write_bytes(b"alt")
    bib_ordner = tmp_path / "Bibliothek"
    bib = Bibliothek.oeffnen(bib_ordner)
    kopie = bib.speichern(_eintrag("Neu", str(foto), "n1")).fotopfad
    k_kopie = Korrektur.dateipfad(kopie)
    k_kopie.write_bytes(b"neu an der Kopie")
    os.utime(k_original, (1_000_000_000, 1_000_000_000))                    # Original älter
    _alter_eintrag(bib_ordner, "Alt", "a1", str(foto))
    Bibliothek.oeffnen(bib_ordner)
    assert k_kopie.read_bytes() == b"neu an der Kopie"
    k_original.write_bytes(b"noch neuer")                                  # Original jünger: kommt mit
    _alter_eintrag(bib_ordner, "Alt2", "a2", str(foto))
    Bibliothek.oeffnen(bib_ordner)
    assert k_kopie.read_bytes() == b"noch neuer"


def test_nachziehen_nur_bilddateien_und_zusammenfassung(tmp_path, caplog):
    bib_ordner = tmp_path / "Bibliothek"
    doku = _foto(tmp_path / "Handy", "Anleitung.pdf")
    foto = _foto(tmp_path / "Handy", "Zange.JPG")
    _alter_eintrag(bib_ordner, "Doku", "d1", str(doku))
    _alter_eintrag(bib_ordner, "Zange", "z1", str(foto))
    aufrufe = []
    bib = Bibliothek(bib_ordner)
    bib.warten = aufrufe.append
    with caplog.at_level(logging.INFO, logger="werkzeugkontur"):
        bib.laden()
    assert bib.eintrag("d1").herkunft.bild == str(doku)
    assert bib.eintrag("z1").herkunft.bild.startswith("Fotos/")
    assert aufrufe == [True, False]
    assert any("1 Fotos nachgezogen in" in r.getMessage() for r in caplog.records)
    aufrufe.clear()
    bib.laden()                                                            # nichts mehr zu tun: kein Wartecursor
    assert aufrufe == []


def test_fehlendes_foto_wird_beim_speichern_nicht_wieder_geprueft(tmp_path, monkeypatch):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    fehlt = str(tmp_path / "weg" / "Foto.jpg")
    e = bib.speichern(_eintrag("Weg", fehlt, "w1"))
    import werkzeugkontur.bibliothek as bm
    monkeypatch.setattr(bm, "foto_ablegen", lambda *a, **k: pytest.fail("Platte erneut gefragt"))
    bib.speichern(e)


def test_korrektur_scheitert_foto_zaehlt_trotzdem(tmp_path, monkeypatch):
    foto = _foto(tmp_path / "Handy")
    Korrektur.dateipfad(foto).write_bytes(b"Striche")
    import werkzeugkontur.bibliothek as bm
    echt = bm._datei_kopieren

    def kopieren(quelle, ziel):
        if quelle.name.endswith(".korrektur.png"):
            raise PermissionError("gesperrt")
        echt(quelle, ziel)
    monkeypatch.setattr(bm, "_datei_kopieren", kopieren)
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    e = bib.speichern(_eintrag("Zange", str(foto), "z1"))
    assert e.herkunft.bild.startswith("Fotos/") and e.fotopfad.is_file()


def test_nachziehen_json_scheitert_ist_kein_fehlendes_foto(tmp_path, monkeypatch, caplog):
    foto = _foto(tmp_path / "Handy")
    bib_ordner = tmp_path / "Bibliothek"
    Bibliothek.oeffnen(bib_ordner)                                         # listen.json liegt schon da
    _alter_eintrag(bib_ordner, "Zange", "z1", str(foto))
    import werkzeugkontur.bibliothek as bm

    def scheitern(*_a):
        raise PermissionError("schreibgeschützt")
    monkeypatch.setattr(bm, "_json_schreiben", scheitern)
    with caplog.at_level(logging.WARNING, logger="werkzeugkontur"):
        bib = Bibliothek.oeffnen(bib_ordner)
    assert bib.eintrag("z1").herkunft.bild == str(foto)
    zeilen = [r.getMessage() for r in caplog.records]
    assert any("nicht umgeschrieben" in z for z in zeilen) and not any("fehlt" in z for z in zeilen)
