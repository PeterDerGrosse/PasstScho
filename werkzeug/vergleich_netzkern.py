# SPDX-License-Identifier: GPL-3.0-or-later
"""Vergleich Netzkern (manifold3d) gegen den B-Rep-Weg (Block 83). Kein Test, keine Änderung am Programm.

Aufruf (aus dem Projektordner):
    .venv/Scripts/python.exe werkzeug/vergleich_netzkern.py [--warm 3] [--ohne-brep-zeit] [--ausgabe datei.md]
        [--bild pruefung/block83_netzkern.png]

Je Fall aus `messen_vorschau` (a bis d):
- Zeit kalt (Zwischenspeicher leer) und warm (Median nach je 1 mm Verschiebung) für `netzkern.vorschau_netz_manifold`
  und `einsatz.vorschau_netz`. Mit `--ohne-brep-zeit` stehen statt der B-Rep-Messung die Ausgangswerte aus Block 82.
- Volumen gegen den exakten Körper aus `einsatz_koerper(bin_gemerkt=True, farben=…)`, zweifarbig je Körper.
- Dicht: Status von Manifold, Genus, Zahl der Teile.
- Hausdorff-Näherung: flächengleich verteilte Stichproben auf jedem Netz, Abstand zum nächsten Dreieck des anderen
  (B-Rep fein tesselliert, 0,01 mm), beide Richtungen. Getrennt ausgewiesen ohne das Band der Fase (Oberkante bis
  Fase + 0,2 mm darunter), dort ist die Fase des Netzkerns facettiert.
Mit `--bild` dazu das Prüfbild der Zange (b): B-Rep und Netzkern nebeneinander, Dreiecke mit mehr als 0,1 mm Abstand
zum anderen Netz rot (im Band der Fase orange).
"""

from __future__ import annotations

import argparse
import math
import statistics
import sys
import time
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "src"))
sys.path.insert(0, str(WURZEL / "werkzeug"))

import manifold3d as m3                                                    # noqa: E402

import messen_vorschau as mv                                               # noqa: E402
from werkzeugkontur import einsatz as ez                                   # noqa: E402
from werkzeugkontur import einsatzmodell as em                             # noqa: E402
from werkzeugkontur import gridfinity as g                                 # noqa: E402
from werkzeugkontur import netzkern as nk                                  # noqa: E402
from werkzeugkontur.netzvergleich import (Abstandsnetz, brep_manifold, hausdorff,  # noqa: E402,F401
                                          stichproben)

# Ausgangswerte aus Block 82 (AUFGABEN.md), Sekunden
BREP_BLOCK82 = {"a": (1.272, 0.791), "b": (6.911, 6.349), "c": (7.821, 7.351), "d": (9.537, 9.317)}
GRENZE_MM = 0.1


# Zeiten

def zeiten_netzkern(bauer, warm: int) -> tuple[float, float, list[float]]:
    einsatz, bib = bauer()
    basis = einsatz.werkzeuge[0].x_mm
    g.zwischenspeicher_leeren()
    nk.zwischenspeicher_leeren()
    t = time.perf_counter()
    nk.vorschau_netz_manifold(einsatz, bib)
    kalt = time.perf_counter() - t
    laeufe = []
    for k in range(warm):
        einsatz.werkzeuge[0].x_mm = basis + (1.0 if k % 2 == 0 else 0.0)
        t = time.perf_counter()
        nk.vorschau_netz_manifold(einsatz, bib)
        laeufe.append(time.perf_counter() - t)
    return kalt, statistics.median(laeufe), laeufe


def dicht(m: m3.Manifold) -> str:
    return f"{m.status().name}, Genus {m.genus()}, {len(m.decompose())} Teil(e)"


def fall_vergleichen(name: str, bauer, warm: int, brep_zeit: bool) -> dict:
    kurz = name[0]
    kalt, warm_n, laeufe = zeiten_netzkern(bauer, warm)
    if brep_zeit:
        r = mv.messen_fall(bauer, warm)
        brep = (r["kalt"]["gesamt"], r["warm"]["gesamt"])
    else:
        brep = BREP_BLOCK82[kurz]
    einsatz, bib = bauer()
    k = nk.netzkern_koerper(einsatz, bib)
    ref = ez.einsatz_koerper(einsatz, bib, em.Druckbett("unbegrenzt", math.inf, math.inf), bin_gemerkt=True,
                             farben=True if einsatz.zweifarbig else False)
    oben = k.schale.oberkante_mm
    fase = em.fase_groesste(einsatz)
    koerper = [("teil", k.teil, ref.teil)]
    if k.farbe is not None or ref.farbe is not None:
        koerper.append(("farbe", k.farbe, ref.farbe))
    ergebnis = {"name": name, "kalt": kalt, "warm": warm_n, "laeufe": laeufe, "brep": brep, "koerper": []}
    for art, netz, b in koerper:
        if netz is None or b is None:
            ergebnis["koerper"].append({"art": art, "fehlt": "netz" if netz is None else "brep"})
            continue
        with g.GEOMETRIE_SPERRE:
            bm = brep_manifold(b)
        vb = float(b.volume)
        eintrag = {"art": art, "v_netz": netz.volume(), "v_brep": vb,
                   "abweichung": (netz.volume() - vb) / vb * 100, "dicht": dicht(netz), "dicht_brep": dicht(bm),
                   "dreiecke": netz.num_tri(), "hausdorff": hausdorff(netz, bm, oben, fase)}
        if art == "teil":
            eintrag["_netze"] = (netz, bm, oben, fase)
        ergebnis["koerper"].append(eintrag)
    ergebnis["warnungen"] = k.warnungen
    return ergebnis


def z(x: float, stellen: int = 3) -> str:
    return f"{x:.{stellen}f}".replace(".", ",")


def tabelle(ergebnisse: list[dict]) -> str:
    zeilen = ["| Fall | Körper | kalt Netzkern | kalt B-Rep | warm Netzkern | warm B-Rep | Faktor warm | Volumen Netzkern "
              "mm³ | Volumen B-Rep mm³ | Abweichung | Hausdorff max (netz→brep / brep→netz) | ohne Fasenband | "
              "Netzkern dicht | Dreiecke |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|"]
    for r in ergebnisse:
        for i, k in enumerate(r["koerper"]):
            zeit = ([z(r["kalt"]), z(r["brep"][0]), z(r["warm"]), z(r["brep"][1]), f"{r['brep'][1] / r['warm']:.0f}×"]
                    if i == 0 else ["", "", "", "", ""])
            if "fehlt" in k:
                zeilen.append(f"| {r['name'] if i == 0 else ''} | {k['art']} | " + " | ".join(zeit)
                              + f" | fehlt im {k['fehlt']} | | | | | | |")
                continue
            h = k["hausdorff"]
            zeilen.append(
                f"| {r['name'] if i == 0 else ''} | {k['art']} | " + " | ".join(zeit)
                + f" | {z(k['v_netz'], 1)} | {z(k['v_brep'], 1)} | {z(k['abweichung'], 4)} % | "
                f"{z(h['netz→brep']['max'])} / {z(h['brep→netz']['max'])} | "
                f"{z(h['netz→brep']['max_ohne_fase'])} / {z(h['brep→netz']['max_ohne_fase'])} | {k['dicht']} | "
                f"{k['dreiecke']} |")
    return "\n".join(zeilen)


# Prüfbild

def _render(ecken: np.ndarray, dreiecke: np.ndarray, farben: np.ndarray, kamera, groesse) -> "Image.Image":
    """Flach schattiertes Bild mit Tiefenpuffer (Dreieck für Dreieck, Pixel über baryzentrische Koordinaten)."""
    from PIL import Image
    breite, hoehe = groesse
    p = kamera.projizieren(ecken)
    xy = np.column_stack([(p[:, 0] + 1) / 2 * breite, (1 - p[:, 1]) / 2 * hoehe])
    tiefe_e = p[:, 2]
    a, b, c = (ecken[dreiecke[:, i]] for i in range(3))
    n = np.cross(b - a, c - a)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    licht = kamera.auge() - kamera.ziel
    licht = licht / np.linalg.norm(licht) + np.array([0.3, -0.2, 0.6])
    licht /= np.linalg.norm(licht)
    farbe = np.clip(farben * (0.35 + 0.65 * np.clip(np.abs(n @ licht), 0, 1))[:, None], 0, 255)
    puffer = np.full((hoehe, breite), np.inf)
    bild = np.full((hoehe, breite, 3), 255, dtype=np.uint8)
    for i, (i0, i1, i2) in enumerate(dreiecke):
        z = tiefe_e[[i0, i1, i2]]
        if np.any(np.abs(z) > 1):
            continue
        q = xy[[i0, i1, i2]]
        x0, y0 = np.maximum(np.floor(q.min(axis=0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(q.max(axis=0)).astype(int), [breite - 1, hoehe - 1])
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (q[1, 1] - q[2, 1]) * (q[0, 0] - q[2, 0]) + (q[2, 0] - q[1, 0]) * (q[0, 1] - q[2, 1])
        if abs(d) < 1e-12:
            continue
        l0 = ((q[1, 1] - q[2, 1]) * (gx - q[2, 0]) + (q[2, 0] - q[1, 0]) * (gy - q[2, 1])) / d
        l1 = ((q[2, 1] - q[0, 1]) * (gx - q[2, 0]) + (q[0, 0] - q[2, 0]) * (gy - q[2, 1])) / d
        l2 = 1 - l0 - l1
        innen = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        if not innen.any():
            continue
        zz = l0 * z[0] + l1 * z[1] + l2 * z[2]
        ausschnitt = puffer[y0:y1 + 1, x0:x1 + 1]
        neu = innen & (zz < ausschnitt)
        ausschnitt[neu] = zz[neu]
        bild[y0:y1 + 1, x0:x1 + 1][neu] = farbe[i].astype(np.uint8)
    return Image.fromarray(bild)


def _abweichung_je_dreieck(von: m3.Manifold, nach: m3.Manifold, oben: float, fase: float):
    netz = von.to_mesh()
    e = np.asarray(netz.vert_properties, dtype=float)[:, :3]
    d = np.asarray(netz.tri_verts, dtype=np.int64)
    a, b, c = e[d[:, 0]], e[d[:, 1]], e[d[:, 2]]
    proben = np.vstack([(a + b + c) / 3, (4 * a + b + c) / 6, (a + 4 * b + c) / 6, (a + b + 4 * c) / 6])
    abstand = Abstandsnetz(nach).abstand(proben).reshape(4, -1).max(axis=0)
    z_mitte = (a[:, 2] + b[:, 2] + c[:, 2]) / 3
    band = (z_mitte <= oben + 0.05) & (z_mitte >= oben - fase - 0.2)
    farben = np.tile(np.array([200.0, 200.0, 205.0]), (len(d), 1))
    farben[(abstand > GRENZE_MM) & band] = (255, 150, 0)
    farben[(abstand > GRENZE_MM) & ~band] = (230, 20, 20)
    return e, d, farben, int(np.sum((abstand > GRENZE_MM) & ~band)), int(np.sum((abstand > GRENZE_MM) & band)), abstand


def pruefbild(ergebnis: dict, pfad: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    from werkzeugkontur.netz3d import Kamera
    netz, bm, oben, fase = next(k for k in ergebnis["koerper"] if k["art"] == "teil")["_netze"]
    teile = [("B-Rep (OpenCascade, fein tesselliert)", bm, netz), ("Netzkern (manifold3d)", netz, bm)]
    groesse = (900, 700)
    kleinste, groesste = (np.array(x) for x in (netz.bounding_box()[:3], netz.bounding_box()[3:]))
    try:
        schrift = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        schrift = ImageFont.load_default()
    abweichungen = [_abweichung_je_dreieck(von, nach, oben, fase) for _, von, nach in teile]
    # Ausschnitt um die größte Abweichung des Netzkerns
    e, d, _, _, _, abstand = abweichungen[1]
    stelle = e[d[int(np.argmax(abstand))]].mean(axis=0)
    ansichten = []
    for hoehe_grad, azimut, zoom in ((55.0, -60.0, 1.0), (50.0, -120.0, 5.0)):
        kamera = Kamera(azimut_grad=azimut, hoehe_grad=hoehe_grad, seitenverhaeltnis=groesse[0] / groesse[1])
        kamera.einpassen(kleinste, groesste)
        if zoom > 1:
            kamera.ziel = stelle
            kamera.abstand /= zoom
        ansichten.append(kamera)
    bilder = []
    for (titel, _, _), (e, d, farben, rot, orange, abstand) in zip(teile, abweichungen):
        for k, kamera in enumerate(ansichten):
            bild = _render(e, d, farben, kamera, groesse)
            zeichnen = ImageDraw.Draw(bild)
            zusatz = (f" - Ausschnitt um die größte Abweichung des Netzkerns (x {stelle[0]:.1f}, y {stelle[1]:.1f}, "
                      f"z {stelle[2]:.1f})" if k else "")
            zeichnen.text((12, 8), titel + zusatz, fill=(0, 0, 0), font=schrift)
            zeichnen.text((12, 28), f"{len(d)} Dreiecke; mehr als {z(GRENZE_MM, 1)} mm zum anderen Netz: {rot} rot, "
                                    f"{orange} im Band der Fase orange; größter Abstand {z(abstand.max(), 2)} mm",
                          fill=(0, 0, 0), font=schrift)
            bilder.append(bild)
    gesamt = Image.new("RGB", (groesse[0] * 2, groesse[1] * 2 + 30), (255, 255, 255))
    for i, bild in enumerate(bilder):
        spalte, zeile = i // 2, i % 2
        gesamt.paste(bild, (spalte * groesse[0], 30 + zeile * groesse[1]))
    ImageDraw.Draw(gesamt).text(
        (12, 6), "Block 83: Abisolierzange, 2 mm Fase. Links B-Rep, rechts Netzkern; rot: Abstand zum anderen Netz "
                 f"über {z(GRENZE_MM, 1)} mm, orange: dasselbe im Band der Fase (Oberkante bis Fase + 0,2 mm)",
        fill=(0, 0, 0), font=schrift)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    gesamt.save(pfad)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--warm", type=int, default=3)
    ap.add_argument("--ohne-brep-zeit", action="store_true", help="B-Rep-Zeiten aus Block 82 statt neu messen")
    ap.add_argument("--ausgabe", type=Path)
    ap.add_argument("--bild", type=Path)
    ap.add_argument("--faelle", default="abcd")
    args = ap.parse_args()
    for strom in (sys.stdout, sys.stderr):
        strom.reconfigure(encoding="utf-8")
    ergebnisse = []
    for name, bauer in zip(mv.FAELLE, mv.BAUER):
        if name[0] not in args.faelle:
            continue
        print(f"vergleiche {name} ...", file=sys.stderr, flush=True)
        ergebnisse.append(fall_vergleichen(name, bauer, args.warm, not args.ohne_brep_zeit))
    teile = [f"Zeiten in Sekunden, warm: Median über {args.warm} Läufe nach 1 mm Verschiebung. B-Rep: "
             + ("Ausgangswerte aus Block 82." if args.ohne_brep_zeit else "`einsatz.vorschau_netz`, gemessen wie Block 82.")
             + " Hausdorff in mm (Näherung über 100 000 Stichproben je Richtung).", "", tabelle(ergebnisse), ""]
    teile.append("Warme Einzelläufe Netzkern (s): " + "; ".join(
        f"{r['name'][0]}: " + ", ".join(z(x) for x in r["laeufe"]) for r in ergebnisse))
    for r in ergebnisse:
        for k in r["koerper"]:
            if "hausdorff" in k:
                h = k["hausdorff"]
                teile.append(f"{r['name'][0]} {k['art']}: P99,9 {z(h['netz→brep']['p999'])} / "
                             f"{z(h['brep→netz']['p999'])} mm, Stichproben über {GRENZE_MM} mm ohne Fasenband "
                             f"{h['netz→brep']['ueber_ohne_fase']} / {h['brep→netz']['ueber_ohne_fase']}; "
                             f"B-Rep-Netz {k['dicht_brep']}")
        if r["warnungen"]:
            teile.append(f"{r['name'][0]} Warnungen Netzkern: " + " ".join(r["warnungen"]))
    text = "\n".join(teile)
    print(text)
    if args.ausgabe:
        args.ausgabe.write_text(text + "\n", encoding="utf-8")
    if args.bild:
        b = next((r for r in ergebnisse if r["name"].startswith("b")), None)
        if b is not None:
            pruefbild(b, args.bild)
            print(f"Prüfbild: {args.bild}", file=sys.stderr)


if __name__ == "__main__":
    main()
