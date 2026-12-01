# SPDX-License-Identifier: GPL-3.0-or-later
"""Name, Symbol und Übernahme der Einstellungen beim ersten Start als PasstScho (Block 119)."""

import os

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from werkzeugkontur import programm


def _alte(basis, exe_name, inhalt, zeit):
    datei = basis / exe_name / "werkzeugkontur" / "einstellungen.json"
    datei.parent.mkdir(parents=True)
    datei.write_text(inhalt, encoding="utf-8")
    os.utime(datei, (zeit, zeit))
    return datei


def test_neuer_ort_fest_unter_passtscho(tmp_path):
    assert programm.einstellungsdatei(tmp_path) == tmp_path / "PasstScho" / "einstellungen.json"


def test_uebernahme_nimmt_die_juengste_alte_datei(tmp_path):
    pythonw = _alte(tmp_path, "pythonw", '{"quelle": "pythonw"}', 1_700_000_300)
    python = _alte(tmp_path, "python", '{"quelle": "python"}', 1_700_000_100)
    exe = _alte(tmp_path, "Werkzeugkontur", '{"quelle": "exe"}', 1_700_000_200)
    assert programm.alte_einstellungsdateien(tmp_path) == [pythonw, exe, python]

    assert programm.einstellungen_uebernehmen(tmp_path) == pythonw
    ziel = tmp_path / "PasstScho" / "einstellungen.json"
    assert ziel.read_text(encoding="utf-8") == '{"quelle": "pythonw"}'
    # Die alten Dateien bleiben unverändert liegen
    for alt, quelle in ((pythonw, "pythonw"), (python, "python"), (exe, "exe")):
        assert alt.read_text(encoding="utf-8") == f'{{"quelle": "{quelle}"}}'


def test_uebernahme_ohne_alte_datei(tmp_path):
    (tmp_path / "Fremd" / "anderes").mkdir(parents=True)
    assert programm.alte_einstellungsdateien(tmp_path) == []
    assert programm.einstellungen_uebernehmen(tmp_path) is None
    assert not (tmp_path / "PasstScho" / "einstellungen.json").exists()


def test_uebernahme_laesst_vorhandene_neue_datei_stehen(tmp_path):
    _alte(tmp_path, "pythonw", '{"quelle": "alt"}', 1_700_000_000)
    ziel = tmp_path / "PasstScho" / "einstellungen.json"
    ziel.parent.mkdir()
    ziel.write_text('{"quelle": "neu"}', encoding="utf-8")
    assert programm.einstellungen_uebernehmen(tmp_path) is None
    assert ziel.read_text(encoding="utf-8") == '{"quelle": "neu"}'


def test_uebernahme_zweiter_start_kopiert_nicht_erneut(tmp_path):
    _alte(tmp_path, "pythonw", '{"quelle": "alt"}', 1_700_000_000)
    assert programm.einstellungen_uebernehmen(tmp_path) is not None
    ziel = tmp_path / "PasstScho" / "einstellungen.json"
    ziel.write_text('{"quelle": "geändert"}', encoding="utf-8")
    assert programm.einstellungen_uebernehmen(tmp_path) is None
    assert ziel.read_text(encoding="utf-8") == '{"quelle": "geändert"}'


def test_standardpfad_der_oberflaeche_liegt_im_umgelenkten_ordner(tmp_path):
    from werkzeugkontur import gui
    datei = gui._einstellungsdatei()
    assert datei == programm.lokaler_ordner() / "PasstScho" / "einstellungen.json"
    assert datei.parent.is_dir()


def test_symbol_liegt_im_paket_und_hat_16_px():
    _app = QApplication.instance() or QApplication([])
    for name in ("passtscho.ico", "passtscho.svg", "passtscho-hell.svg"):
        assert (programm.BILDER / name).is_file()
    symbol = QIcon(str(programm.SYMBOL))
    assert not symbol.isNull()
    assert QSize(16, 16) in symbol.availableSizes()
    assert not symbol.pixmap(16, 16).isNull()


def test_uebernahme_nimmt_schreibschutz_nicht_mit(tmp_path):
    import stat
    alt = _alte(tmp_path, "pythonw", '{"quelle": "alt"}', 1_700_000_000)
    alt.chmod(stat.S_IREAD)
    try:
        assert programm.einstellungen_uebernehmen(tmp_path) == alt
        ziel = programm.einstellungsdatei(tmp_path)
        ziel.write_text('{"quelle": "neu"}', encoding="utf-8")        # scheiterte mit copy2 am Schreibschutz
        assert ziel.read_text(encoding="utf-8") == '{"quelle": "neu"}'
    finally:
        alt.chmod(stat.S_IREAD | stat.S_IWRITE)


def test_uebernahme_ueberspringt_leere_und_kaputte_dateien(tmp_path):
    _alte(tmp_path, "pythonw", "", 1_700_000_300)                      # 0 Byte, die jüngste
    _alte(tmp_path, "python", "[1, 2]", 1_700_000_200)                 # JSON, aber kein Objekt
    gueltig = _alte(tmp_path, "Werkzeugkontur", '{"quelle": "exe"}', 1_700_000_100)
    assert programm.einstellungen_uebernehmen(tmp_path) == gueltig
    assert programm.einstellungsdatei(tmp_path).read_text(encoding="utf-8") == '{"quelle": "exe"}'


def test_uebernahme_nur_mit_kaputten_dateien_legt_nichts_an(tmp_path):
    _alte(tmp_path, "pythonw", "{kein json", 1_700_000_000)
    assert programm.einstellungen_uebernehmen(tmp_path) is None
    assert not programm.einstellungsdatei(tmp_path).exists()


def test_programs_und_neuer_ordner_sind_keine_kandidaten(tmp_path):
    _alte(tmp_path, "Programs", '{"quelle": "programs"}', 1_700_000_300)
    _alte(tmp_path, "PasstScho", '{"quelle": "neu"}', 1_700_000_200)
    pythonw = _alte(tmp_path, "pythonw", '{"quelle": "pythonw"}', 1_700_000_100)
    assert programm.alte_einstellungsdateien(tmp_path) == [pythonw]


def test_kennung_der_taskleiste(monkeypatch):
    import sys
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert programm.kennung() == "PasstScho.Entwicklung"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert programm.kennung() == "PasstScho"


def test_optionen_zeigen_die_version(tmp_path):
    from werkzeugkontur import __version__
    from werkzeugkontur.gui_optionen import OptionenDialog
    from werkzeugkontur.optionen import Optionen
    _app = QApplication.instance() or QApplication([])
    dialog = OptionenDialog(Optionen(tmp_path / "Haupt"))
    try:
        assert dialog.label_version.text() == f"PasstScho {__version__}"
    finally:
        dialog.deleteLater()
