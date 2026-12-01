# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 133 Spur C: Bilder der Hilfe. Foto-Tipps als SVG (eingecheckt) und das Skript für die Bildschirmfotos
(`werkzeugkontur.hilfe_bilder`), hier mit einer Sprache, einem Modus und drei Szenen."""

import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from werkzeugkontur import hilfe_bilder, sprache

HIER = Path(__file__).resolve().parent
SRC = HIER.parent / "src"
BILDER = SRC / "werkzeugkontur" / "hilfe" / "bilder"
TIPPS = ("foto_senkrecht", "foto_licht", "foto_schatten", "foto_untergrund", "foto_bezug", "foto_lineal")
VERTRAG = ("erfassung_start", "erfassung_bezug", "erfassung_erkannt", "erfassung_kontur", "uebernahme_dialog",
           "bibliothek_werkzeuge", "bibliothek_einsaetze", "bibliothek_schubladen", "einsatz_leer", "einsatz_zange",
           "einsatz_3d", "export_dialog", "schublade_planer", "grundplatte", "optionen", "hilfe_fenster",
           "massstab_eigener")


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("modus", ["dunkel", "hell"])
@pytest.mark.parametrize("name", TIPPS)
def test_foto_tipp_svg(app, name, modus):
    """Jedes Foto-Tipp-Bild gibt es hell und dunkel; QSvgRenderer liest es und zeichnet beide Karten. Nur SVG Tiny:
    keine CSS-Variablen, Filter, Masken, Clip-Pfade, foreignObject, kein Text (Übersetzung)."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPainter
    from PySide6.QtSvg import QSvgRenderer
    pfad = BILDER / f"{name}_{modus}.svg"
    text = pfad.read_text(encoding="utf-8")
    for verboten in ("var(", "<filter", "filter=", "<mask", "clip-path", "<clipPath", "foreignObject", "<text",
                     "<style", "@import"):
        assert verboten not in text, (pfad.name, verboten)
    r = QSvgRenderer(str(pfad))
    assert r.isValid(), pfad.name
    bild = QImage(620, 216, QImage.Format_ARGB32)
    bild.fill(QColor(0, 0, 0, 0))
    p = QPainter(bild)
    r.render(p, QRectF(0, 0, 620, 216))
    p.end()
    # links grüner Haken, rechts rotes Kreuz: die Farbe des Abzeichens unten in der Mitte jeder Karte
    from werkzeugkontur.stil import DUNKEL, HELL
    satz = DUNKEL if modus == "dunkel" else HELL
    for x, token in ((150 - 10, "erfolg"), (470 - 10, "fehler")):
        assert QColor(bild.pixel(x, 193)).name() == QColor(satz[token]).name(), (pfad.name, token)


def test_foto_tipps_wie_erzeugt():
    """Die eingecheckten SVGs entsprechen `werkzeug/hilfe_fototipps.py` (Farben aus stil.py): nach einer Änderung an
    den Tokens oder am Skript das Skript laufen lassen."""
    sys.path.insert(0, str(HIER.parent / "werkzeug"))
    try:
        import hilfe_fototipps
    finally:
        sys.path.remove(str(HIER.parent / "werkzeug"))
    for name in TIPPS:
        for modus in ("dunkel", "hell"):
            tipp = name.removeprefix("foto_")
            assert (BILDER / f"{name}_{modus}.svg").read_text(encoding="utf-8") == hilfe_fototipps.svg(tipp, modus), \
                f"{name}_{modus}.svg veraltet: werkzeug/hilfe_fototipps.py laufen lassen"


@pytest.mark.parametrize("modus", ["dunkel", "hell"])
def test_diagramme_svg_wie_erzeugt(app, modus):
    """Diagramme der Hilfe (Block 137): hell und dunkel vorhanden, ohne Text, lesbar für QSvgRenderer und so, wie
    `werkzeug/hilfe_diagramme.py` sie aus stil.py erzeugt."""
    from PySide6.QtSvg import QSvgRenderer
    from werkzeugkontur import hilfe_inhalt as hi
    sys.path.insert(0, str(HIER.parent / "werkzeug"))
    try:
        import hilfe_diagramme
    finally:
        sys.path.remove(str(HIER.parent / "werkzeug"))
    assert set(hilfe_diagramme.ZEICHNER) == set(hi.DIAGRAMME)
    for name in hi.DIAGRAMME:
        pfad = BILDER / f"{name}_{modus}.svg"
        text = pfad.read_text(encoding="utf-8")
        for verboten in ("var(", "<filter", "<mask", "clip-path", "foreignObject", "<text", "<style"):
            assert verboten not in text, (pfad.name, verboten)
        assert QSvgRenderer(str(pfad)).isValid(), pfad.name
        assert text == hilfe_diagramme.svg(name, modus), f"{pfad.name} veraltet: werkzeug/hilfe_diagramme.py laufen lassen"


def test_szenen_wie_vertrag():
    assert sorted(hilfe_bilder.SZENEN) == sorted(VERTRAG)


def test_netz_bild_ohne_opengl(app):
    """Die 3D-Vorschau zeichnet offscreen nicht; `netz_bild` malt ihr Netz mit QPainter."""
    from werkzeugkontur.gui_vorschau3d import NetzAnsicht
    from werkzeugkontur.netz3d import Netz
    from werkzeugkontur.stil import farbe
    ecken = np.array([[x, y, z] for x in (0, 40) for y in (0, 30) for z in (0, 20)], float)
    dreiecke = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6),
                (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    n = NetzAnsicht()
    n.resize(300, 200)
    n.netz_setzen(Netz(ecken, dreiecke), "Würfel")
    bild = hilfe_bilder.netz_bild(n, 300, 200)
    assert (bild.width(), bild.height()) == (300, 200)
    grund = farbe("bildflaeche").rgb() & 0xFFFFFF
    mitte = bild.pixel(150, 100) & 0xFFFFFF
    assert mitte != grund                                        # das Netz liegt in der Mitte
    assert bild.pixel(2, 100) & 0xFFFFFF == grund                # Rand bleibt Grund
    n.deleteLater()


def test_pfade_ersetzen(app, tmp_path):
    from PySide6.QtWidgets import QLabel, QLineEdit, QVBoxLayout, QWidget
    w = QWidget()
    QVBoxLayout(w)
    label = QLabel(f"Hauptordner: {tmp_path / 'Dokumente' / 'PasstScho'}", w)
    feld = QLineEdit(str(tmp_path / "x.png"), w)
    hilfe_bilder.pfade_ersetzen(w, tmp_path)
    assert label.text() == "Hauptordner: " + hilfe_bilder.BEISPIEL_DOKUMENTE + "\\PasstScho"
    assert feld.text() == hilfe_bilder.BEISPIEL_TEMP + "\\x.png"


def test_pfade_pruefen(app, tmp_path):
    """Vor jeder Aufnahme: ein echter Pfad in einem sichtbaren Text, auch in Listeneinträgen, Auswahlfeldern und
    Fenstertiteln, lässt die Szene scheitern; die Beispielpfade nicht."""
    from PySide6.QtWidgets import QComboBox, QLabel, QListWidget, QVBoxLayout, QWidget
    w = QWidget()
    QVBoxLayout(w)
    label = QLabel(hilfe_bilder.BEISPIEL_DOKUMENTE + "\\PasstScho", w)
    liste = QListWidget(w)
    auswahl = QComboBox(w)
    w.show()
    hilfe_bilder.pfade_pruefen(w, tmp_path)
    for setzen in (lambda: liste.addItem(str(tmp_path / "a.json")),
                   lambda: auswahl.addItem(str(Path.home() / "Documents")),
                   lambda: w.setWindowTitle(str(tmp_path)),
                   lambda: label.setText((tmp_path / "x").as_posix())):
        liste.clear()
        auswahl.clear()
        w.setWindowTitle("")
        label.setText("")
        setzen()
        with pytest.raises(RuntimeError, match="echten Pfad"):
            hilfe_bilder.pfade_pruefen(w, tmp_path)
    w.deleteLater()


def test_voller_lauf(tmp_path):
    """Ein voller Lauf (de, hell) wie beim Installer-Bau, damit ein Umbau der Oberfläche hier auffällt und nicht erst
    beim Bau: Exit 0, jedes Bild aus dem Vertrag außer den übersprungenen, Fenster in FENSTER, nicht einfarbig,
    heller Modus hell. Etwa 15 s."""
    for foto in (hilfe_bilder.FOTO, hilfe_bilder.FOTO_MASSSTAB):
        if not foto.exists():                                    # Fotos liegen nur im privaten Repository
            pytest.skip(f"Foto fehlt: Beispielbild/{foto.name}")
    ziel = tmp_path / "hilfe_bilder"
    umgebung = {**os.environ, "PYTHONPATH": str(SRC)}
    umgebung.pop(sprache.UMGEBUNG, None)                        # das Skript setzt die Sprache je Lauf selbst
    lauf = subprocess.run([sys.executable, "-m", "werkzeugkontur.hilfe_bilder", "--sprache", "de", "--modus", "hell",
                           "--ziel", str(ziel), "--zeit", "150"],
                          env=umgebung, capture_output=True, timeout=240, cwd=str(tmp_path))
    ausgabe = lauf.stdout.decode("utf-8", errors="replace") + lauf.stderr.decode("utf-8", errors="replace")
    assert lauf.returncode == 0, ausgabe
    ordner = ziel / "de" / "hell"
    erwartet = set(VERTRAG)
    vorhanden = {p.stem for p in ordner.glob("*.png")}
    assert erwartet <= vorhanden, (sorted(erwartet - vorhanden), ausgabe)
    for name in ("erfassung_start", "erfassung_kontur", "einsatz_zange", "einsatz_3d", "schublade_planer"):
        bild = QImage(str(ordner / f"{name}.png"))
        assert (bild.width(), bild.height()) == hilfe_bilder.FENSTER, name
    for name in sorted(erwartet):
        bild = QImage(str(ordner / f"{name}.png"))
        farben = {bild.pixel(x, y) for x in range(0, bild.width(), 37) for y in range(0, bild.height(), 29)}
        assert len(farben) > 5, name
    start = QImage(str(ordner / "erfassung_start.png"))
    assert QColor(start.pixel(5, start.height() // 2)).lightness() > 180
