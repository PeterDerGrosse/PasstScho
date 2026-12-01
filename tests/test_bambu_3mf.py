# SPDX-License-Identifier: GPL-3.0-or-later
"""3MF für Bambu Studio (Block 121): Teile mit Filament statt Anzeigefarbe, PrusaSlicer-Variante unverändert."""

import datetime as dt
import json
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import replace
from pathlib import Path

import manifold3d as m
import pytest

from werkzeugkontur import drucken
from werkzeugkontur import drucker as dr
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import netzdatei as nd
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

KERN = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
BAMBU_EXE = Path(r"C:\Program Files\Bambu Studio\bambu-studio.exe")
BAMBU_PROFILE = BAMBU_EXE.parent / "resources" / "profiles" / "BBL"


def _koerper():
    grund = m.Manifold.cube([40, 30, 5])
    farbe = m.Manifold.cube([20, 10, 0.6]).translate([10, 10, 5])
    return grund, farbe


def _modell(pfad: Path) -> ET.Element:
    with zipfile.ZipFile(pfad) as z:
        return ET.fromstring(z.read("3D/3dmodel.model"))


def _rechteck(laenge=30.0, breite=12.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib() -> dict:
    return {"stab": Eintrag("Stab", _rechteck(), hoehe_mm=5.0, kennung="stab")}


def _einsatz(name="Stab", **kw) -> Einsatz:
    kw.setdefault("lippe", False)
    return Einsatz(name=name, breite=2, tiefe=1, groesse_automatisch=False,
                   werkzeuge=[Platzierung("stab", -15.0, 6.0)], **kw)


def _farbig(bib, name="Farbig") -> Einsatz:
    e = _einsatz(name, schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True)
    em.text_anlegen(e, bib, (15.0, -12.0), "AB")
    return e


def test_bambu_variante_teile_mit_filament(tmp_path):
    grund, farbe = _koerper()
    pfad = nd.dreimf_zweifarbig("Einsatz ä", grund, farbe, tmp_path / "b.3mf", slicer=dr.SLICER_BAMBU)
    with zipfile.ZipFile(pfad) as z:
        assert nd.BAMBU_EINSTELLUNGEN in z.namelist()
        einstellungen = ET.fromstring(z.read(nd.BAMBU_EINSTELLUNGEN))
    assert nd.bambu_teile(pfad) == [("Einsatz ä", [(nd.TEIL_GRUND, 1), (nd.TEIL_FARBE, 2)])]
    modell = _modell(pfad)
    # Herkunft ehrlich, keine Anzeigefarben (sonst löscht Bambu Studio die Extruder, siehe netzdatei)
    anwendung = [x.text for x in modell.findall(f"{KERN}metadata") if x.get("name") == "Application"]
    assert anwendung and anwendung[0].startswith("PasstScho-") and not anwendung[0].startswith("BambuStudio")
    _ohne_farben(pfad)
    # Kennungen in model_settings.config passen zum Modell: Objekt = Druckauftrag, Teile = Komponenten
    objekte = {o.get("id"): o for o in modell.iter(f"{KERN}object")}
    auftrag = [i.get("objectid") for i in modell.iter(f"{KERN}item")]
    o = einstellungen.find("object")
    assert [o.get("id")] == auftrag
    assert [p.get("id") for p in o.findall("part")] == [
        k.get("objectid") for k in objekte[auftrag[0]].iter(f"{KERN}component")]
    assert {p.get("subtype") for p in o.findall("part")} == {"normal_part"}
    assert [objekte[p.get("id")].get("name") for p in o.findall("part")] == [nd.TEIL_GRUND, nd.TEIL_FARBE]


def _ohne_farben(pfad: Path) -> None:
    """Keine Anzeigefarben: kein Grundmaterial, kein `pid` (sonst löscht Bambu Studio die Extruder)."""
    modell = _modell(pfad)
    assert "basematerials" not in ET.tostring(modell, encoding="unicode")
    assert all(o.get("pid") is None for o in modell.iter(f"{KERN}object"))


def _anwendung(pfad: Path) -> list[str]:
    return [x.text for x in _modell(pfad).findall(f"{KERN}metadata") if x.get("name") == "Application"]


def test_prusa_variante_unveraendert(tmp_path):
    grund, farbe = _koerper()
    for slicer in (None, dr.SLICER_PRUSA):
        pfad = nd.dreimf_zweifarbig("Einsatz", grund, farbe, tmp_path / f"p{slicer}.3mf", slicer=slicer)
        with zipfile.ZipFile(pfad) as z:
            assert sorted(z.namelist()) == ["3D/3dmodel.model", "[Content_Types].xml", "_rels/.rels"]
        modell = _modell(pfad)
        assert "basematerials" in ET.tostring(modell, encoding="unicode") and _anwendung(pfad) == []
        objekte = list(modell.iter(f"{KERN}object"))
        netze = [o for o in objekte if o.find(f"{KERN}mesh") is not None]
        gesamt = [o for o in objekte if o.find(f"{KERN}components") is not None]
        assert [o.get("name") for o in netze] == [nd.TEIL_GRUND, nd.TEIL_FARBE]
        assert all(o.get("pid") is not None for o in netze)               # Anzeigefarbe je Teil
        assert len(gesamt) == 1 and gesamt[0].get("name") == "Einsatz"
        assert [k.get("objectid") for k in gesamt[0].iter(f"{KERN}component")] == [o.get("id") for o in netze]
        assert [i.get("objectid") for i in modell.iter(f"{KERN}item")] == [gesamt[0].get("id")]


def test_einteilig_fuer_bambu_ohne_projektdatei(tmp_path):
    """Ohne mehrteiliges Objekt keine model_settings.config: sonst öffnet Bambu Studio auch eine einfarbige Datei als
    Projekt (ersetzt die Platte, fragt beim Ziehen auf eine volle Platte nach)."""
    grund, _farbe = _koerper()
    pfad = nd.dreimf_einfach("Bin", grund, tmp_path / "e.3mf", slicer=dr.SLICER_BAMBU)
    with zipfile.ZipFile(pfad) as z:
        assert sorted(z.namelist()) == ["3D/3dmodel.model", "[Content_Types].xml", "_rels/.rels"]
    assert nd.bambu_teile(pfad) == [] and _anwendung(pfad)[0].startswith("PasstScho-")
    _ohne_farben(pfad)


def test_filament_hoechstens_zwei(tmp_path):
    a, b = _koerper()
    c = m.Manifold.cube([5, 5, 0.6]).translate([30, 20, 5])
    pfad = nd.dreimf_schreiben([("Drei", [("A", a, None), ("B", b, None), ("C", c, None)], (0.0, 0.0))],
                               tmp_path / "drei.3mf", dr.SLICER_BAMBU)
    assert nd.bambu_teile(pfad) == [("Drei", [("A", 1), ("B", 2), ("C", 2)])]


def test_atomar_keine_halbe_datei(tmp_path, monkeypatch):
    grund, farbe = _koerper()
    ziel = tmp_path / "alt.3mf"
    ziel.write_bytes(b"alter Stand")

    def kaputt(_pfad, _beschreibung):
        raise OSError("Platte voll")
    monkeypatch.setattr(nd, "_bambu_einstellungen_einfuegen", kaputt)
    with pytest.raises(OSError, match="Platte voll"):
        nd.dreimf_zweifarbig("E", grund, farbe, ziel, slicer=dr.SLICER_BAMBU)
    assert ziel.read_bytes() == b"alter Stand"
    assert sorted(x.name for x in tmp_path.iterdir()) == ["alt.3mf"]
    monkeypatch.undo()
    nd.dreimf_zweifarbig("E", grund, farbe, tmp_path / "neu.3mf", slicer=dr.SLICER_BAMBU)
    nd.dreimf_zweifarbig("E", grund, farbe, tmp_path / "prusa.3mf")
    assert sorted(x.name for x in tmp_path.iterdir()) == ["alt.3mf", "neu.3mf", "prusa.3mf"]


def test_einsatz_nach_drucker(tmp_path):
    bib = _bib()
    bambu = drucken.einsatz_3mf_schreiben(_farbig(bib), bib, dr.H2D_EIN, "Farbig", tmp_path / "h2d.3mf")
    assert bambu.objekt.zweifarbig
    assert nd.bambu_teile(tmp_path / "h2d.3mf") == [("Farbig", [(nd.TEIL_GRUND, 1), (nd.TEIL_FARBE, 2)])]
    drucken.einsatz_3mf_schreiben(_farbig(bib), bib, dr.PRUSA_MK3S, "Farbig", tmp_path / "mk3s.3mf")
    assert nd.bambu_teile(tmp_path / "mk3s.3mf") == []


def test_einfarbiger_bambu_drucker_ohne_m600(tmp_path):
    """Bambu Studio liest den Farbwechsel im Format von PrusaSlicer nicht: keiner in der Datei, Hinweis zum Setzen."""
    from werkzeugkontur.gui_drucken import warnungen
    from werkzeugkontur.gui_einsatz import drucker_hinweise
    bib = _bib()
    einfarbig = replace(dr.H2D_EIN, name="A1 mini", zweifarbig=False)
    d = drucken.einsatz_3mf_schreiben(_farbig(bib), bib, einfarbig, "Farbig", tmp_path / "a1.3mf")
    assert d.objekt.farbwechsel_mm is not None
    assert drucken.farbwechsel_lesen(tmp_path / "a1.3mf") == []
    text = f"In Bambu Studio den Filamentwechsel bei {drucken.em_zahl(d.objekt.farbwechsel_mm)} mm"
    assert any(h.startswith(text) for h in d.hinweise) and not any("M600" in h for h in d.hinweise)
    assert "In Bambu Studio den Filamentwechsel auf Höhe der Oberkante von Hand setzen." in \
        " ".join(drucker_hinweise(_farbig(bib), einfarbig))
    assert any("Filamentwechsel" in h for h in warnungen([drucken.Druckteil("F", _farbig(bib), bib)], einfarbig))
    # Gegenprobe MK3S: M600 in der Datei
    p = drucken.einsatz_3mf_schreiben(_farbig(bib), bib, dr.PRUSA_MK3S, "Farbig", tmp_path / "mk3s.3mf")
    assert drucken.farbwechsel_lesen(tmp_path / "mk3s.3mf") == [p.objekt.farbwechsel_mm]
    assert any("Farbwechsel M600 bei" in h for h in p.hinweise)
    # Schnelldruck ebenso
    erg = drucken.schnelldruck([drucken.Druckteil("F", _farbig(bib), bib)], einfarbig, tmp_path,
                               dt.datetime(2026, 11, 26, 12, 0, 0))
    assert erg.fehler == [] and erg.farbwechsel_mm is None and drucken.farbwechsel_lesen(erg.pfad) == []
    assert any(h.startswith("In Bambu Studio den Filamentwechsel bei") for h in erg.hinweise)


def test_schnelldruck_mehrere_objekte_fuer_bambu(tmp_path):
    bib = _bib()
    teile = [drucken.Druckteil("Einfach", _einsatz("Einfach"), bib), drucken.Druckteil("Farbig", _farbig(bib), bib)]
    erg = drucken.schnelldruck(teile, dr.H2D_ZWEI, tmp_path, dt.datetime(2026, 11, 26, 12, 0, 0))
    assert erg.fehler == [] and erg.objekte == 2
    assert nd.bambu_teile(erg.pfad) == [("Einfach", [("Einfach", 1)]),
                                       ("Farbig", [(nd.TEIL_GRUND, 1), (nd.TEIL_FARBE, 2)])]
    _ohne_farben(erg.pfad)
    # Lage auf dem Bett bleibt im Druckauftrag: nebeneinander
    versatz = [float(i.get("transform").split()[9]) for i in _modell(erg.pfad).iter(f"{KERN}item")]
    assert versatz == sorted(versatz) and len(set(versatz)) == 2
    # nur einteilige Objekte: keine Projektdatei
    nur_einfach = drucken.schnelldruck([drucken.Druckteil("A", _einsatz("A"), bib),
                                        drucken.Druckteil("B", _einsatz("B"), bib)], dr.H2D_ZWEI, tmp_path,
                                       dt.datetime(2026, 11, 26, 12, 0, 1))
    assert nur_einfach.fehler == [] and nd.bambu_teile(nur_einfach.pfad) == []
    _ohne_farben(nur_einfach.pfad)


# Bambu Studio selbst (nur, wenn installiert)

def _flach(art: str, name: str) -> dict:
    """Systemprofil samt „inherits“-Kette (die CLI löst die Vererbung roher Systemprofile nicht auf)."""
    d = json.loads((BAMBU_PROFILE / art / f"{name}.json").read_text(encoding="utf-8"))
    eltern = d.pop("inherits", None)
    if eltern:
        basis = _flach(art, eltern)
        basis.update(d)
        d = basis
    d.pop("instantiation", None)
    d["name"], d["from"] = name, "system"
    return d


# Profile je Drucker: Maschine, Prozess, Filament, Zahl der Düsen
CLI_DRUCKER = {
    "X1C": ("Bambu Lab X1 Carbon 0.4 nozzle", "0.20mm Standard @BBL X1C", "Bambu PLA Basic @BBL X1C", 1),
    "H2D": ("Bambu Lab H2D 0.4 nozzle", "0.20mm Standard @BBL H2D", "Bambu PLA Basic @BBL H2D", 2),
    "H3C": ("Bambu Lab H3C 0.4 nozzle", "0.20mm Standard @BBL H3C", "Bambu PLA Basic @BBL H3C", 1),   # Block 127
}


@pytest.mark.langsam
@pytest.mark.skipif(not (BAMBU_EXE.is_file() and (BAMBU_PROFILE / "machine").is_dir()),
                    reason="Bambu Studio nicht installiert")
@pytest.mark.parametrize("drucker", sorted(CLI_DRUCKER))
def test_bambu_cli_schneidet_zwei_filamente(tmp_path, drucker):
    """Die 3MF in der echten CLI von Bambu Studio schneiden (X1C mit AMS, H2D mit zwei Düsen): beide Teile kommen mit
    ihren Namen und Filamenten an, und im G-Code wechselt das Werkzeug genau auf den Schichten der Farbschicht auf
    Filament 2. Den Hinweis „not from Bambu Lab“ zeigt nur die Oberfläche; den prüft Peter von Hand (Block 121)."""
    name_m, name_p, name_f, duesen = CLI_DRUCKER[drucker]
    for art, name in (("machine", name_m), ("process", name_p), ("filament", name_f)):
        if not (BAMBU_PROFILE / art / f"{name}.json").is_file():
            pytest.skip(f"Profil {name} fehlt")
    grund, farbe = _koerper()
    eingabe = nd.dreimf_zweifarbig("Einsatz", grund, farbe, tmp_path / "ein.3mf", slicer=dr.SLICER_BAMBU)
    maschine = _flach("machine", name_m)
    prozess = _flach("process", name_p)
    # Ohne Projekt fehlt die Spülmatrix für zwei Filamente (je Düse eine 2 × 2-Matrix); ohne sie bricht die CLI ab
    prozess["flush_volumes_matrix"] = ["0", "280", "280", "0"] * duesen
    prozess["flush_volumes_vector"] = ["140", "140", "140", "140"]
    # Spülturm wie die Oberfläche an die Standardlage der Maschine (`default_wipe_tower_pos`, relativ zum Bett,
    # PartPlate.cpp `get_machine_default_wipe_tower_pos`). Die CLI nimmt für fremde Dateien sonst x = 15 mm; beim
    # H2D liegt das außerhalb des Bereichs der rechten Düse (`extruder_printable_area` ab x = 25 mm), Abbruch -102
    # Wie die Oberfläche geklemmt (PartPlate.cpp, estimate_wipe_tower_polygon): 15 mm Rand, Turm ganz auf der
    # Platte; beim H3C („1x0“) läge der Turm sonst außerhalb (Block 127)
    rx, ry = (float(v) for v in maschine["default_wipe_tower_pos"].split("x"))
    breite = max(float(p.split("x")[0]) for p in maschine["printable_area"])
    tiefe = max(float(p.split("x")[1]) for p in maschine["printable_area"])
    turm = float(prozess["prime_tower_width"])
    prozess["wipe_tower_x"] = [str(round(min(max(rx * breite, dr.TURM_RAND_MM), breite - turm - dr.TURM_RAND_MM)))]
    prozess["wipe_tower_y"] = [str(round(min(max(ry * tiefe, dr.TURM_RAND_MM), tiefe - turm - dr.TURM_RAND_MM)))]
    pfade = {}
    for name, d in (("m", maschine), ("p", prozess)):
        pfade[name] = tmp_path / f"{name}.json"
        pfade[name].write_text(json.dumps(d), encoding="utf-8")
    for nummer, farbe_hex in ((1, "#BBBBBB"), (2, "#E88A2B")):
        f = _flach("filament", name_f)
        f["filament_colour"] = [farbe_hex]
        pfade[f"f{nummer}"] = tmp_path / f"f{nummer}.json"
        pfade[f"f{nummer}"].write_text(json.dumps(f), encoding="utf-8")
    aus = tmp_path / "aus"
    aus.mkdir()
    lauf = subprocess.run([str(BAMBU_EXE), "--outputdir", str(aus), "--load-settings",
                           f"{pfade['m']};{pfade['p']}",
                           "--load-filaments", f"{pfade['f1']};{pfade['f2']}", "--slice", "0", "--export-3mf",
                           "erg.3mf",
                          str(eingabe)], cwd=aus, timeout=300, check=False, capture_output=True)
    ergebnis_datei = aus / "result.json"
    assert ergebnis_datei.is_file(), (f"keine result.json, Rückgabe {lauf.returncode}, "
                                      f"stderr: {lauf.stderr.decode('utf-8', 'replace')[-2000:]}")
    ergebnis = json.loads(ergebnis_datei.read_text(encoding="utf-8"))
    assert ergebnis["return_code"] == 0, ergebnis["error_string"]
    verbrauch = {f["id"]: f["total_used_g"] for f in ergebnis["sliced_plates"][0]["filaments"]}
    assert verbrauch.get(1, 0) > 0 and verbrauch.get(2, 0) > 0
    assert nd.bambu_teile(aus / "erg.3mf") == [("Einsatz", [(nd.TEIL_GRUND, 1), (nd.TEIL_FARBE, 2)])]
    gcode = (aus / "plate_1.gcode").read_text(encoding="utf-8")
    wechsel = [(mt.group(1), re.findall(r"^; Z_HEIGHT: (\S+)", gcode[:mt.start()], re.M)[-1])
               for mt in re.finditer(r"^T(\d+)$", gcode, re.M) if mt.group(1) != "255"]
    assert wechsel and wechsel[0] == ("1", "5.2")      # erste Schicht der Farbschicht (5,0 bis 5,6 mm)
