# SPDX-License-Identifier: GPL-3.0-or-later
"""STL und 3MF aus Dreiecksnetzen (Block 84), ohne build123d.

Seit Block 84 kommen STL und 3MF eines Einsatzes aus dem Netzkern (`netzkern.einsatz_netz`). Die Schreiber hier
nehmen jeden Körper, aus dem sich ein Netz machen lässt:

- `netzkern.NetzTeil` und `manifold3d.Manifold` direkt,
- build123d-Körper (Grundplatten und Kacheln bleiben B-Rep) über `bd.Mesher._mesh_shape` mit derselben
  Feinheit wie bisher (0,01 mm, 0,1 rad); build123d wird nur dann geladen.

`stl_schreiben`: binäre STL mit Python-Dateizugriff (Umlaute im Pfad gehen, anders als beim STL-Writer von
OpenCascade). `dreimf_schreiben`: 3MF über lib3mf mit demselben Aufbau wie `gridfinity.dreimf_schreiben` und
`drucken.objekte_schreiben`: ein Objekt je Teil oder, mehrteilig (zweifarbig), ein Objekt mit Komponenten und je Teil
einer Anzeigefarbe als Grundmaterial; je Objekt ein Druckauftrag (build item).
"""

from __future__ import annotations

import copy
import ctypes
import os
import struct
from pathlib import Path

import numpy as np

from .sprache import tx

# Kennungen der Teile in der zweifarbigen 3MF (S27). In die Datei kommt der Anzeigename in der aktiven Sprache
# (`teilname_anzeige`, Block 123); die Kennungen selbst bleiben deutsch und fest.
TEIL_GRUND = "Grundkörper"
TEIL_FARBE = "Farbe"
FARBE_GRUND = (0.75, 0.75, 0.75, 1.0)
FARBE_ZWEITE = (0.91, 0.54, 0.17, 1.0)


def teilname_anzeige(teilname: str) -> str:
    """Name eines Teils, wie er in die 3MF kommt und im Slicer steht: TEIL_GRUND und TEIL_FARBE in der aktiven Sprache
    (Peter, 27.11.2026), alle anderen Namen unverändert."""
    return {TEIL_GRUND: tx("befunde.dreimf.grundkoerper"), TEIL_FARBE: tx("befunde.dreimf.farbe")}.get(teilname, teilname)


def netz_von(teil) -> tuple[np.ndarray, np.ndarray]:
    """Ecken (N, 3) und Dreiecke (M, 3) eines Körpers; ValueError, wenn er leer ist."""
    if hasattr(teil, "netz"):
        ecken, dreiecke = teil.netz()
    elif hasattr(teil, "to_mesh"):                       # manifold3d.Manifold
        n = teil.to_mesh()
        ecken = np.asarray(n.vert_properties, dtype=np.float64)[:, :3]
        dreiecke = np.asarray(n.tri_verts, dtype=np.int64)
    else:                                                # build123d
        import build123d as bd
        e, d = bd.Mesher._mesh_shape(copy.deepcopy(teil), 0.01, 0.1)
        ecken = np.asarray(e, dtype=np.float64).reshape(-1, 3)
        dreiecke = np.asarray(d, dtype=np.int64).reshape(-1, 3)
    if len(ecken) < 3 or len(dreiecke) == 0:
        raise ValueError(tx("befunde.dreimf.leerer_koerper"))
    return ecken, dreiecke


def rahmen(teil) -> tuple[np.ndarray, np.ndarray]:
    """Kleinste und größte Ecke des Körpers (je (3,))."""
    if hasattr(teil, "bounding_box"):
        b = teil.bounding_box()
        if isinstance(b, tuple):                         # manifold3d
            return np.array(b[:3]), np.array(b[3:])
        return np.array([b.min.X, b.min.Y, b.min.Z]), np.array([b.max.X, b.max.Y, b.max.Z])
    ecken, _ = netz_von(teil)
    return ecken.min(axis=0), ecken.max(axis=0)


# STL

def stl_schreiben(teil, pfad: str | Path) -> Path:
    """Binäre STL; die Normalen kommen aus der Windung der Dreiecke."""
    pfad = Path(pfad)
    ecken, dreiecke = netz_von(teil)
    a, b, c = (ecken[dreiecke[:, i]] for i in range(3))
    n = np.cross(b - a, c - a)
    laenge = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, laenge, out=np.zeros_like(n), where=laenge > 0)
    satz = np.zeros(len(dreiecke), dtype=[("n", "<f4", 3), ("a", "<f4", 3), ("b", "<f4", 3), ("c", "<f4", 3),
                                          ("attr", "<u2")])
    satz["n"], satz["a"], satz["b"], satz["c"] = n, a, b, c
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with open(pfad, "wb") as f:
        f.write(f"PasstScho {pfad.stem}"[:80].encode("ascii", "replace").ljust(80, b" "))
        f.write(struct.pack("<I", len(dreiecke)))
        f.write(satz.tobytes())
    return pfad


def stl_lesen(pfad: str | Path) -> tuple[np.ndarray, np.ndarray]:
    """Binäre STL lesen (für Tests): Ecken je Dreieck (M, 3, 3) und Normalen (M, 3)."""
    daten = Path(pfad).read_bytes()
    anzahl = struct.unpack("<I", daten[80:84])[0]
    satz = np.frombuffer(daten[84:84 + 50 * anzahl], dtype=[("n", "<f4", 3), ("a", "<f4", 3), ("b", "<f4", 3),
                                                            ("c", "<f4", 3), ("attr", "<u2")])
    return np.stack([satz["a"], satz["b"], satz["c"]], axis=1).astype(float), satz["n"].astype(float)


# 3MF

DATEIGRENZE = 8192


def dateigrenze_anheben() -> int:
    """Grenze der C-Laufzeit für gleichzeitig offene Dateiströme von 512 auf DATEIGRENZE anheben (nur Windows).
    lib3mf öffnet seine Ausgabe über die gemeinsame ucrtbase; hält eine andere Bibliothek viele Ströme offen,
    meldet lib3mf sonst „The specified file could not be created“ (gefunden in der vollen Testsuite, Block 127).
    Gibt die gültige Grenze zurück, 0 außerhalb von Windows oder wenn es nicht geht."""
    if os.name != "nt":
        return 0
    try:
        ucrt = ctypes.cdll.ucrtbase
        if ucrt._getmaxstdio() < DATEIGRENZE:
            ucrt._setmaxstdio(DATEIGRENZE)
        return int(ucrt._getmaxstdio())
    except (OSError, AttributeError):
        return 0


dateigrenze_anheben()


def _bibliothek():
    from lib3mf import Lib3MF
    wrapper = Lib3MF.Wrapper(os.path.join(os.path.dirname(Lib3MF.__file__), "lib3mf"))
    return Lib3MF, wrapper


def _lage(wrapper, lage_mm):
    """Transformation des Druckauftrags: (dx, dy) verschiebt, (dx, dy, True) dreht vorher um 90° gegen den
    Uhrzeigersinn um den Ursprung, (x, y) wird (−y, x) (Block 127, Reinigungsturm). 3MF: Zeilenvektoren, die ersten
    drei Zeilen sind die Bilder der Achsen, die vierte die Verschiebung."""
    dx, dy = float(lage_mm[0]), float(lage_mm[1])
    lage = wrapper.GetTranslationTransform(dx, dy, 0.0)
    if len(lage_mm) > 2 and lage_mm[2]:
        for i, zeile in enumerate(((0.0, 1.0, 0.0), (-1.0, 0.0, 0.0))):
            for j, wert in enumerate(zeile):
                lage.Fields[i][j] = wert
    return lage


def _geometrie_setzen(lib, netz_objekt, ecken: np.ndarray, dreiecke: np.ndarray) -> None:
    """Ecken und Dreiecke in einem Zug übergeben (die Python-Schicht von lib3mf baut sonst je Ecke ein Objekt)."""
    e = np.ascontiguousarray(ecken, dtype=np.float32)
    d = np.ascontiguousarray(dreiecke, dtype=np.uint32)
    puffer_e = (lib.Position * len(e)).from_buffer_copy(e.tobytes())
    puffer_d = (lib.Triangle * len(d)).from_buffer_copy(d.tobytes())
    w = netz_objekt._wrapper
    w.checkError(netz_objekt, w.lib.lib3mf_meshobject_setgeometry(
        netz_objekt._handle, ctypes.c_uint64(len(e)), puffer_e, ctypes.c_uint64(len(d)), puffer_d))


def teil_filament(teil: tuple, nummer: int) -> int:
    """Filament eines Teils (`nummer` ab 1 im Objekt): der vierte Wert, wenn es ihn gibt (Block 131: Einlage ganz in
    Filament 2, Label auf einem einfarbigen Drucker ganz in Filament 1), sonst wie seit Block 121 das erste Teil
    Filament 1, jedes weitere Filament 2."""
    if len(teil) > 3 and teil[3] is not None:
        return int(teil[3])
    return min(nummer, BAMBU_FILAMENTE)


def fuer_bambu(slicer: str | None) -> bool:
    """True, wenn die 3MF für Bambu Studio geschrieben werden soll (`drucker.slicer`)."""
    from .drucker import SLICER_BAMBU
    return slicer == SLICER_BAMBU


def dreimf_schreiben(objekte: list[tuple[str, list[tuple[str, object, tuple | None]], tuple[float, float]]],
                     pfad: str | Path, slicer: str | None = None) -> Path:
    """3MF mit je einem Druckauftrag je Objekt. Ein Objekt ist (Name, Teile, Lage (x, y) in mm oder (x, y, gedreht),
    siehe `_lage`); ein Teil ist
    (Teilname, Körper, Anzeigefarbe RGBA oder None) oder mit einer festen Filamentnummer als viertem Wert
    (Block 131, nur für Bambu Studio, siehe `teil_filament`). Ein einzelnes Teil ohne Farbe wird ein Netzobjekt mit
    dem Namen des Objekts, sonst entsteht ein Objekt mit Komponenten (Teile eines Objekts im Slicer).

    `slicer`: mit „bambustudio“ (`drucker.SLICER_BAMBU`) die Variante für Bambu Studio (`_dreimf_bambu`, `_bambu_einstellungen_einfuegen`),
    sonst die bisherige für PrusaSlicer."""
    if fuer_bambu(slicer):
        return _dreimf_bambu(objekte, Path(pfad))
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    lib, wrapper = _bibliothek()
    modell = wrapper.CreateModel()
    modell.SetUnit(lib.ModelUnit.MilliMeter)
    for name, teile, lage_mm in objekte:
        netze = []
        for teilname, teil, rgba, *_filament in teile:
            teilname = teilname_anzeige(teilname)
            try:
                ecken, dreiecke = netz_von(teil)
            except ValueError as fehler:
                raise ValueError(tx("befunde.dreimf.teil_fehler", name=name, teil=teilname,
                                    fehler=fehler)) from fehler
            netz = modell.AddMeshObject()
            _geometrie_setzen(lib, netz, ecken, dreiecke)
            netz.SetName(teilname)
            netz.SetType(lib.ObjectType.Model)
            if rgba is not None:
                gruppe = modell.AddBaseMaterialGroup()
                material = gruppe.AddMaterial(Name=teilname, DisplayColor=wrapper.FloatRGBAToColor(*rgba))
                netz.SetObjectLevelProperty(gruppe.GetResourceID(), material)
            netze.append((netz, rgba))
        lage = _lage(wrapper, lage_mm)
        if len(netze) == 1 and netze[0][1] is None:
            netze[0][0].SetName(name)
            modell.AddBuildItem(netze[0][0], lage)
        else:
            gesamt = modell.AddComponentsObject()
            gesamt.SetName(name)
            for netz, _f in netze:
                gesamt.AddComponent(netz, wrapper.GetIdentityTransform())
            modell.AddBuildItem(gesamt, lage)
    _atomar_schreiben(pfad, lambda ziel: modell.QueryWriter("3mf").WriteToFile(str(ziel)))
    return pfad


def _atomar_schreiben(pfad: Path, schreiben) -> None:
    """`schreiben(ziel)` in eine temporäre Datei im selben Ordner, danach `os.replace` auf `pfad`. Scheitert etwas,
    verschwindet die temporäre Datei, und eine vorhandene Datei unter `pfad` bleibt unangetastet."""
    # Eindeutiger Name, aber die Datei legt erst `schreiben` an: Eine vorab angelegte leere Datei (mkstemp) hielt
    # unter Windows gelegentlich ein Virenscanner offen, lib3mf meldete dann „file could not be created“.
    import uuid
    zwischen = pfad.parent / f".passtscho_{uuid.uuid4().hex}.3mf.tmp"
    try:
        schreiben(zwischen)
        os.replace(zwischen, pfad)
    except BaseException:
        zwischen.unlink(missing_ok=True)
        raise


def dreimf_einfach(name: str, teil, pfad: str | Path, slicer: str | None = None) -> Path:
    """3MF mit einem Objekt `name` (wie `gridfinity.dreimf_schreiben` mit einem Teil)."""
    return dreimf_schreiben([(name, [(name, teil, None)], (0.0, 0.0))], pfad, slicer)


def dreimf_zweifarbig(name: str, grund, farbe, pfad: str | Path, slicer: str | None = None) -> Path:
    """3MF für zwei Filamente wie `gridfinity.dreimf_zweifarbig`: ein Objekt aus den Teilen „Grundkörper“ und
    „Farbe“ mit Anzeigefarben (für Bambu Studio stattdessen Filament 1 und 2, siehe `_dreimf_bambu`)."""
    return dreimf_schreiben([(name, [(TEIL_GRUND, grund, FARBE_GRUND), (TEIL_FARBE, farbe, FARBE_ZWEITE)],
                              (0.0, 0.0))], pfad, slicer)


# 3MF für Bambu Studio (Block 121)
#
# Bambu Studio 2.9 (Quelle: github.com/bambulab/BambuStudio, Tag v02.09.02.62) liest eine 3MF so:
# - `src/libslic3r/Format/bbs_3mf.cpp`, `_handle_end_metadata`: nur `Application` mit Anfang „BambuStudio-“ macht
#   die Datei zu einer eigenen (`m_is_bbl_3mf`); ohne das bleiben Projekt-Einstellungen und Farbwechsel ungelesen.
#   `Metadata/model_settings.config` liest der Importer aber in jedem Fall (`_extract_model_config...`, auch für
#   fremde Dateien) und übernimmt daraus Objektname, Teilnamen, Teiltyp (`subtype`) und `extruder` je Teil.
# - `src/slic3r/GUI/Plater.cpp`, `load_files`: bei fremden 3MF kommt der Hinweis „The 3mf is not from Bambu Lab,
#   load geometry data and color data only.“ (unterdrückt nur, wenn in BambuStudio.conf
#   `skip_non_bambu_3mf_warning` gesetzt ist; der Quellcode liest den Wert nur und löscht ihn beim Zurücksetzen der
#   Dialoge in den Einstellungen, ein Schalter zum Setzen fand sich nicht). Haben die Teile Farben (Grundmaterial, Farbgruppe), baut Bambu Studio daraus eine
#   Farbvorschau mit Dialog und löscht dabei `extruder` an allen Objekten und Teilen
#   (`standard_3mf_to_textured_meshes`, `src/libslic3r/ObjColorUtils.cpp`). Ohne Farben bleiben die Extruder
#   stehen, und fehlende Filamente werden ergänzt (`add_missing_filaments`).
# - `Application` auf „BambuStudio-…“ zu setzen, hilft nicht: ohne vollständige `project_settings.config` meldet
#   Bambu Studio dann „The 3mf is generated by old Bambu Studio, load geometry data only.“ Deshalb steht hier
#   ehrlich „PasstScho-<Version>“, und die Teile tragen keine Anzeigefarbe, sondern ihr Filament.
#
# Zweite Platte für Einlagen und Labels (S102, Block 131, geprüft am 28.11.2026): geht mit fremden 3MF in keinem der
# beiden Slicer, deshalb schreibt die Suite Einlagen und Labels in eine zweite Datei `<name>_einlagen.<format>`
# (`drucken.einlagen_pfad`).
# - Bambu Studio (Tag v02.09.02.62): `bbs_3mf.cpp`, `_load_model_from_file` liest `Metadata/model_settings.config`
#   auch für fremde Dateien, samt `<plate>` (`_handle_start_config_plater`, `plater_id`, `model_instance` mit
#   `object_id`/`instance_id`), und füllt `plate_data_list`. `Plater.cpp`, `Plater::priv::load_files`: Die Platten
#   übernimmt nur `partplate_list.load_from_3mf_structure(plate_data, …)`, und das nur mit `load_config`. Ohne
#   `project_settings.config` ist `config_loaded` leer, `load_config` wird false, und es läuft
#   `partplate_list.reload_all_objects()`: Jedes Objekt kommt auf die vorhandene Platte, auf der es liegt
#   (`PartPlateList::reload_all_objects`, PartPlate.cpp, legt keine neue an). Danach schiebt
#   `model.center_instances_around_point(bed_center)` für `type_3mf && !is_project_file` alle Objekte als Gruppe in
#   die Mitte von Platte 1. Der zweite Aufruf von `load_from_3mf_structure` in `load_files` gehört zum Zweig für
#   Nicht-3MF-Dateien. Versuch mit der CLI (bambu-studio.exe 02.09.02.62, X1C, `--slice 0 --export-3mf`): zwei Objekte mit
#   und ohne zwei `<plate>`-Einträge, beide Male eine Platte mit beiden Objekten (die CLI geht einen anderen Weg als
#   die Oberfläche, `BambuStudio.cpp`, und belegt nur, dass auch dort keine zweite Platte entsteht).
# - PrusaSlicer 2.9 (Tag version_2.9.7): Die Betten liegen im Raster nebeneinander, Bett 2 um Bettbreite plus Abstand
#   nach rechts (`MultipleBeds::get_bed_translation`, `bed_gap`: min(100 mm, 0,3 × Diagonale)); zu welchem Bett ein
#   Objekt gehört, folgt aus seiner Lage. `Plater::priv::load_files` ruft aber für `type_3mf && !is_project_file`
#   `model.center_instances_around_point(bed_center)` auf, und `Model::center_instances_around_point` (Model.cpp)
#   legt die Mitte des Rahmens aller Objekte auf die Mitte von Bett 1. Bin auf Bett 1 und Einlagen auf Bett 2 rücken
#   so beide um eine halbe Bettbreite nach links, keines liegt mehr ganz auf einem Bett. `is_project_file` wird nur
#   wahr, wenn `Metadata/Slic3r_PE.config` eine Konfiguration liefert, also mit eigenen Slicer-Profilen.
# Ein vorgetäuschter Absender „BambuStudio-“ und eigene Profile sind ausgeschlossen (Peter, S102).
# Druckpause für eingedruckte Magnete (Block 146, S30a): `Metadata/custom_gcode_per_layer.xml` (`<plate>`,
# `<layer top_z type extruder color extra gcode>`, Pause Typ 1) liest `_load_model_from_file` nur ohne
# `dont_load_config`, und das wird für jede Datei ohne `Application` „BambuStudio-…“ gesetzt (bbs_3mf.cpp, Tag
# v02.09.02.62). Die Suite schreibt die Datei deshalb nicht; `drucken.pause_text` nennt die Höhe zum Setzen von Hand.
BAMBU_EINSTELLUNGEN = "Metadata/model_settings.config"
BAMBU_FILAMENTE = 2                  # höchste Filamentnummer eines Teils
_KERN_NS = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
_EINHEIT = "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"


def _dreimf_bambu(objekte, pfad: Path) -> Path:
    """3MF für Bambu Studio: Aufbau wie die PrusaSlicer-Variante (ein Objekt je Einsatz, Teile als Komponenten, Lage
    über den Druckauftrag), aber ohne Anzeigefarben und mit `Metadata/model_settings.config`, in der jedes Teil sein
    Filament hat: das erste Teil (Grundkörper) Filament 1, jedes weitere (Farbschicht, Schrift) Filament 2; mehr als
    zwei Filamente kennt die Suite nicht. Die Datei `model_settings.config` kommt nur dazu, wenn ein Objekt mehrere
    Teile hat; sonst würde Bambu Studio auch eine einfarbige Datei als Projekt öffnen (Platte ersetzen, beim Ziehen auf
    eine volle Platte nachfragen)."""
    from . import __version__
    pfad.parent.mkdir(parents=True, exist_ok=True)
    lib, wrapper = _bibliothek()
    modell = wrapper.CreateModel()
    modell.SetUnit(lib.ModelUnit.MilliMeter)
    modell.GetMetaDataGroup().AddMetaData("", "Application", f"PasstScho-{__version__}", "string", False)
    beschreibung = []
    for name, teile, lage_mm in objekte:
        netze = []
        for teilname, teil, _rgba, *_filament in teile:
            teilname = teilname_anzeige(teilname)
            try:
                ecken, dreiecke = netz_von(teil)
            except ValueError as fehler:
                raise ValueError(tx("befunde.dreimf.teil_fehler", name=name, teil=teilname,
                                    fehler=fehler)) from fehler
            netz = modell.AddMeshObject()
            _geometrie_setzen(lib, netz, ecken, dreiecke)
            netz.SetName(teilname)
            netz.SetType(lib.ObjectType.Model)
            netze.append(netz)
        lage = _lage(wrapper, lage_mm)
        if len(netze) == 1:
            netze[0].SetName(name)
            modell.AddBuildItem(netze[0], lage)
        else:
            gesamt = modell.AddComponentsObject()
            gesamt.SetName(name)
            for netz in netze:
                gesamt.AddComponent(netz, wrapper.GetIdentityTransform())
            modell.AddBuildItem(gesamt, lage)
        beschreibung.append((name, [teilname_anzeige(t[0]) for t in teile],
                             [teil_filament(t, i) for i, t in enumerate(teile, start=1)]))
    # Ohne mehrteiliges Objekt nur dann, wenn ein Teil ausdrücklich ein anderes Filament als 1 hat (Einlage, Block 131)
    mehrteilig = any(len(teilnamen) > 1 or any(f != 1 for f in filamente) for _n, teilnamen, filamente in beschreibung)

    def schreiben(ziel: Path) -> None:
        modell.QueryWriter("3mf").WriteToFile(str(ziel))
        if mehrteilig:
            _bambu_einstellungen_einfuegen(ziel, beschreibung)
    _atomar_schreiben(pfad, schreiben)
    return pfad


def _bambu_einstellungen_einfuegen(pfad: Path, beschreibung: list[tuple]) -> None:
    """`Metadata/model_settings.config` an die fertige 3MF anhängen. Die Kennungen (`object id`, `part id`) liest
    die Funktion aus dem geschriebenen Modell zurück: Objekt = Objekt des Druckauftrags, Teil = Netzobjekt der
    Komponente (bei einem einzelnen Netz das Objekt selbst), wie im Exporter von Bambu Studio. `beschreibung`: je
    Objekt (Name, Teilnamen) oder (Name, Teilnamen, Filamente); ohne Filamente gilt `teil_filament`."""
    import xml.etree.ElementTree as ET
    import zipfile
    from xml.sax.saxutils import quoteattr
    with zipfile.ZipFile(pfad) as z:
        wurzel = ET.fromstring(z.read("3D/3dmodel.model"))
    objekte = {o.get("id"): o for o in wurzel.iter(f"{_KERN_NS}object")}
    auftraege = [i.get("objectid") for i in wurzel.iter(f"{_KERN_NS}item")]
    if len(auftraege) != len(beschreibung):
        raise ValueError(tx("befunde.dreimf.auftraege_passen_nicht"))
    zeilen = ['<?xml version="1.0" encoding="UTF-8"?>', "<config>"]
    for kennung, (name, teilnamen, *rest) in zip(auftraege, beschreibung):
        filamente = rest[0] if rest else [min(i, BAMBU_FILAMENTE) for i in range(1, len(teilnamen) + 1)]
        komponenten = [k.get("objectid") for k in objekte[kennung].iter(f"{_KERN_NS}component")]
        teile = komponenten or [kennung]
        if len(teile) != len(teilnamen):
            raise ValueError(tx("befunde.dreimf.teile_anzahl", name=name, ist=len(teile), n=len(teilnamen)))
        zeilen.append(f'  <object id="{kennung}">')
        zeilen.append(f'    <metadata key="name" value={quoteattr(name)}/>')
        zeilen.append(f'    <metadata key="extruder" value="{filamente[0]}"/>')
        for teil, teilname, filament in zip(teile, teilnamen, filamente):
            zeilen.append(f'    <part id="{teil}" subtype="normal_part">')
            zeilen.append(f'      <metadata key="name" value={quoteattr(teilname if komponenten else name)}/>')
            zeilen.append(f'      <metadata key="matrix" value="{_EINHEIT}"/>')
            zeilen.append(f'      <metadata key="extruder" value="{filament}"/>')
            zeilen.append("    </part>")
        zeilen.append("  </object>")
    zeilen.append("</config>")
    with zipfile.ZipFile(pfad, "a", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(BAMBU_EINSTELLUNGEN, "\n".join(zeilen) + "\n")


def bambu_teile(pfad: str | Path) -> list[tuple[str, list[tuple[str, int]]]]:
    """Objekte einer 3MF mit ihren Teilen und Filamenten aus `Metadata/model_settings.config`:
    [(Objektname, [(Teilname, Filament), …]), …] (für Tests und Prüfungen)."""
    import xml.etree.ElementTree as ET
    import zipfile
    with zipfile.ZipFile(pfad) as z:
        if BAMBU_EINSTELLUNGEN not in z.namelist():
            return []
        wurzel = ET.fromstring(z.read(BAMBU_EINSTELLUNGEN))

    def wert(knoten, schluessel):
        for m in knoten.findall("metadata"):
            if m.get("key") == schluessel:
                return m.get("value")
        return None

    erg = []
    for o in wurzel.findall("object"):
        standard = int(wert(o, "extruder") or 1)
        teile = [(wert(p, "name"), int(wert(p, "extruder") or standard)) for p in o.findall("part")
                 if p.get("subtype", "normal_part") == "normal_part"]
        erg.append((wert(o, "name"), teile))
    return erg
