# SPDX-License-Identifier: GPL-3.0-or-later
"""Einstieg für die gepackte exe (PyInstaller).

freeze_support() muss vor allem anderen laufen: Die 3D-Vorschau und der B-Rep-Dienst starten Rechenprozesse
per spawn. In der exe startet jeder davon dieselbe exe neu; ohne freeze_support würde jeder ein eigenes
Hauptfenster öffnen.

`PasstScho.exe --selbsttest <Bild> <Zielordner>` prüft ohne Fenster, ob alle gepackten Bibliotheken
laufen (Erkennung, DXF/SVG, build123d/OCP im spawn-Prozess, STEP, STL, 3MF, manifold3d, Schrift).
Ergebnis in <Zielordner>/selbsttest.txt.
"""

import multiprocessing
import sys


def _3d_im_prozess(ziel: str) -> list[str]:
    """Läuft im spawn-Prozess wie die 3D-Vorschau."""
    from pathlib import Path

    import build123d as bd
    import manifold3d
    from werkzeugkontur import netzdatei, schrift

    ziel = Path(ziel)
    koerper = bd.fillet(bd.Box(42, 42, 7).edges().filter_by(bd.Axis.Z), radius=4) - bd.Cylinder(5, 10)
    bd.export_step(koerper, str(ziel / "test.step"))
    netzdatei.stl_schreiben(koerper, ziel / "test.stl")
    netzdatei.dreimf_einfach("Test", koerper, ziel / "test.3mf")
    w = manifold3d.Manifold.cube([10, 10, 10]) - manifold3d.Manifold.sphere(6, 32)
    zeilen = [f"build123d/OCP ok, Volumen {koerper.volume:.0f} mm3",
              f"manifold3d ok, Volumen {w.volume():.0f} mm3",
              f"Schrift verfuegbar: {schrift.verfuegbar()}"]
    return zeilen


def _selbsttest(bild: str, ziel: str) -> int:
    import traceback
    from concurrent.futures import ProcessPoolExecutor
    from pathlib import Path

    zielordner = Path(ziel)
    zielordner.mkdir(parents=True, exist_ok=True)
    zeilen = []
    ok = True
    try:
        from werkzeugkontur import pipeline, programm, protokoll
        zeilen.append(f"Protokollordner: {protokoll.ORDNER}")
        if not programm.SYMBOL.is_file():
            raise FileNotFoundError(f"Programmsymbol fehlt: {programm.SYMBOL}")
        zeilen.append(f"Programmsymbol ok: {programm.SYMBOL.name}")
        v = pipeline.vorbereiten(bild)
        e = pipeline.analysieren(v, pipeline.Einstellungen())
        zeilen.append(f"Erkennung ok, {len(e.werkzeuge)} Werkzeug(e)")
        dateien = pipeline.exportieren(e, {"dxf": zielordner / "kontur.dxf", "svg": zielordner / "kontur.svg"})
        zeilen.append("Export: " + ", ".join(p.name for p in dateien))
        with ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn")) as pool:
            zeilen += pool.submit(_3d_im_prozess, str(zielordner)).result(timeout=300)
    except Exception:
        ok = False
        zeilen.append(traceback.format_exc())
    zeilen.append("ERGEBNIS: " + ("OK" if ok else "FEHLER"))
    (zielordner / "selbsttest.txt").write_text("\n".join(zeilen), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if len(sys.argv) == 4 and sys.argv[1] == "--selbsttest":
        sys.exit(_selbsttest(sys.argv[2], sys.argv[3]))
    from werkzeugkontur.gui import main
    sys.exit(main())
