# PyInstaller-Spec für PasstScho (onedir, Paket werkzeugkontur). Aufruf über installer\bauen.bat.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs

HIER = Path(SPECPATH)
SRC = HIER.parent / "src"

SYMBOL = SRC / "werkzeugkontur" / "bilder" / "passtscho.ico"
datas = [(str(SRC / "werkzeugkontur" / "schriften"), "werkzeugkontur/schriften"),   # Atkinson, Inter (Block 113)
         (str(SRC / "werkzeugkontur" / "bilder"), "werkzeugkontur/bilder")]      # Logo und Fenstersymbol (Block 119)
# Texttabellen je Sprache (Block 123): nur die *.toml, nicht die Prüfwerte _quelle.json des Sprachabgleichs (Block 125)
SPRACHDATEIEN = sorted((SRC / "werkzeugkontur" / "sprachen").glob("*/*.toml"))
_ohne = [o.name for o in (SRC / "werkzeugkontur" / "sprachen").iterdir()
         if o.is_dir() and not any(d.parent == o for d in SPRACHDATEIEN)]
if not SPRACHDATEIEN or _ohne:      # ein leerer Glob bliebe sonst still, die exe zeigte nur Schlüssel
    raise SystemExit(f"Texttabellen fehlen: keine *.toml in sprachen/{_ohne or '*'}")
datas += [(str(d), f"werkzeugkontur/sprachen/{d.parent.name}") for d in SPRACHDATEIEN]
# Bedienhilfe (Block 133): der ganze Ordner hilfe/ (Kapitel je Sprache, Foto-Tipps als SVG). Die Bildschirmfotos
# erzeugt bauen.bat vorher mit `python -m werkzeugkontur.hilfe_bilder` nach build/hilfe_bilder/<sprache>/<modus>/;
# im Paket liegen sie unter werkzeugkontur/hilfe/screenshots/<sprache>/<modus>/<name>.png. Der Bau bricht ab, wenn
# hilfe/de kein Kapitel hat oder gar kein Bildschirmfoto da ist; einzelne fehlende Bilder prüft das nicht (die meldet
# hilfe_bilder selbst mit Rückgabewert 1), sie erscheinen in der exe als Platzhalter
HILFE = SRC / "werkzeugkontur" / "hilfe"
if not any((HILFE / "de").glob("*.md")):
    raise SystemExit(f"Hilfe fehlt: keine *.md in {HILFE / 'de'}")
datas.append((str(HILFE), "werkzeugkontur/hilfe"))
SCREENSHOTS = HIER.parent / "build" / "hilfe_bilder"
if not any(SCREENSHOTS.glob("*/*/*.png")):
    raise SystemExit(f"Bildschirmfotos der Hilfe fehlen in {SCREENSHOTS}: erst python -m werkzeugkontur.hilfe_bilder")
datas.append((str(SCREENSHOTS), "werkzeugkontur/hilfe/screenshots"))
# Lizenzen (Block 138): bauen.bat schreibt vorher mit `python -m werkzeugkontur.lizenzen --ziel build\lizenzen` die
# Liste lizenzen.json (aus den installierten Paketen, für den Dialog „Lizenzen der Bibliotheken“) und den Ordner
# lizenzen/ mit den Lizenztexten. Die Liste kommt ins Paket, der Ordner nach dem Bau neben PasstScho.exe (unten).
LIZENZEN = HIER.parent / "build" / "lizenzen"
if not (LIZENZEN / "lizenzen.json").is_file() or not (LIZENZEN / "lizenzen" / "UEBERSICHT.txt").is_file():
    raise SystemExit(f"Lizenzen fehlen in {LIZENZEN}: erst python -m werkzeugkontur.lizenzen --ziel build/lizenzen")
datas.append((str(LIZENZEN / "lizenzen.json"), "werkzeugkontur"))
# Eigene Lizenz (GPLv3, Datei LICENSE im Repository, Block 138): ohne sie kein Bau
LIZENZ = HIER.parent / "LICENSE"
if not LIZENZ.is_file():
    raise SystemExit(f"Lizenz fehlt: {LIZENZ}")
binaries = collect_dynamic_libs("lib3mf")
hiddenimports = []
for paket in ("OCP", "build123d", "ocpsvg", "ocp_gordon", "manifold3d", "ezdxf", "lib3mf"):
    d, b, h = collect_all(paket)
    datas += d
    binaries += b
    hiddenimports += h

# Große, ungenutzte Pakete (falls in der Umgebung) und Qt-Teile weglassen
excludes = [
    "torch", "torchvision", "transformers", "huggingface_hub", "tensorflow",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtQuick", "PySide6.QtQml",
    "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "tkinter", "matplotlib", "pytest",   # IPython nicht ausschliessen: build123d importiert es
]

a = Analysis(
    [str(HIER / "start_exe.py")],
    pathex=[str(SRC)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports + ["werkzeugkontur.gui", "hid"],   # hid: 3D-Maus (hidapi, eine .pyd ohne DLL)
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="PasstScho",
    icon=str(SYMBOL),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="PasstScho", upx=False)

# Ordner lizenzen/ und die eigene Lizenz neben PasstScho.exe (nicht unter _internal), damit man sie findet
import shutil
PROGRAMM = Path(DISTPATH) / "PasstScho"
shutil.copytree(LIZENZEN / "lizenzen", PROGRAMM / "lizenzen", dirs_exist_ok=True)
shutil.copyfile(LIZENZ, PROGRAMM / "LICENSE.txt")
