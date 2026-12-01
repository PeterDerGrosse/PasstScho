# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 125: Sprachpflege. Abgleich der Übersetzungen mit der deutschen Quelle (`werkzeug/sprachabgleich.py`).

Harte Fehler in den echten Tabellen: verwaiste Schlüssel, abweichende Platzhalter, kaputte Mehrzahl. Fehlende oder
veraltete Übersetzungen sind kein Fehler (Normalfall zwischen zwei Übersetzungsläufen); hier läuft nur das Skript.
Die Mechanik (fehlt, geändert, bestätigen, Arbeitsliste) prüfen kleine Tabellen in tmp_path."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from werkzeugkontur import sprache

WURZEL = Path(__file__).resolve().parent.parent
_PFAD = WURZEL / "werkzeug" / "sprachabgleich.py"
_spec = importlib.util.spec_from_file_location("sprachabgleich", _PFAD)
sa = importlib.util.module_from_spec(_spec)
sys.modules["sprachabgleich"] = sa                  # Dataclasses brauchen das Modul in sys.modules
_spec.loader.exec_module(sa)


# Echte Tabellen

@pytest.mark.parametrize("code", sa.andere_sprachen())
def test_keine_fehler_in_den_sprachen(code):
    """Platzhalter und Mehrzahl stimmen, kein Schlüssel ist verwaist. Fehlt ein Schlüssel, zeigt das Programm den
    deutschen Text; das zählt hier nicht."""
    a = sa.abgleichen(code)
    assert [(b.art, b.schluessel, b.grund) for b in a.fehler()] == []


@pytest.mark.parametrize("code", list(sprache.SPRACHEN))
def test_jede_tabelle_lesbar(code):
    """Eine TOML-Datei mit Syntaxfehler oder doppeltem Schlüssel überspringt der Loader mit Warnung; ihre Texte
    kämen dann deutsch, und der Abgleich sähe nur fehlende Schlüssel. Deshalb hier ein harter Fehler."""
    import tomllib
    for datei in sorted((sprache.ORDNER / code).glob("*.toml")):
        tomllib.loads(datei.read_bytes().decode("utf-8-sig"))
        assert datei.stem in {d.stem for d in (sprache.ORDNER / sprache.QUELLE).glob("*.toml")}, datei.name


def test_skript_laeuft_auf_den_echten_tabellen(tmp_path):
    """Exit 0 (alles übersetzt) oder 1 (etwas offen) sind beide in Ordnung, nur kein Absturz. Die Arbeitsliste ist
    gültiges JSON. `--nur-fehler` muss 0 sein (gleiche Aussage wie der Test oben)."""
    liste = tmp_path / "arbeit.json"
    umgebung = {**os.environ, "PYTHONIOENCODING": "cp1252"}       # Konsole von Windows: Ausgabe stellt selbst um
    aus = subprocess.run([sys.executable, str(_PFAD), "--kurz", "--arbeitsliste", str(liste)], capture_output=True,
                         timeout=120, env=umgebung)
    assert aus.returncode in (0, 1), aus.stderr.decode("utf-8", "replace")
    text = aus.stdout.decode("utf-8")
    for code in sa.andere_sprachen():
        assert f"\n{code}: " in "\n" + text
    assert isinstance(json.loads(liste.read_text(encoding="utf-8")), list)
    fehler = subprocess.run([sys.executable, str(_PFAD), "--nur-fehler"], capture_output=True, timeout=120)
    assert fehler.returncode == 0, fehler.stdout.decode("utf-8", "replace")


def test_pruefwerte_nur_als_json_neben_den_tabellen():
    """Die Prüfwerte liegen als _quelle.json je Sprache neben den Tabellen. Einträge für gelöschte Schlüssel dürfen
    stehen bleiben (sie stören nicht und fallen beim nächsten Bestätigen weg), damit ein Code-Agent die Datei nie von
    Hand ändern muss. Die exe bekommt nur die *.toml (installer/werkzeugkontur.spec)."""
    for code in sa.andere_sprachen():
        datei = sprache.ORDNER / code / sa.PRUEFWERT_DATEI
        if datei.exists():
            werte = json.loads(datei.read_text(encoding="utf-8"))
            assert all(len(v) == sa.PRUEFWERT_LAENGE for v in werte.values()), code
    spec = (WURZEL / "installer" / "werkzeugkontur.spec").read_text(encoding="utf-8")
    assert '"*/*.toml"' in spec and '"werkzeugkontur" / "sprachen"), "werkzeugkontur/sprachen")' not in spec


def test_kommentare_der_quelle_decken_alle_schluessel():
    """Der Zeilenleser für Kommentare findet genau die Schlüssel, die tomllib liest (sonst fehlten der Arbeitsliste
    Kommentare oder sie hingen am falschen Schlüssel)."""
    assert set(sa.alle_kommentare(sprache.ORDNER)) == set(sprache.tabelle_laden(sprache.QUELLE))


# Mechanik mit kleinen Tabellen

DE = '''# Kopf der Datei

# Werkzeugtexte
[werkzeuge]
# Knopf im Inspektor, kurz
anzahl = { one = "{n} Werkzeug", other = "{n} Werkzeuge" }
gruss = "Hallo {name}"     # Begrüßung # mit Raute
neu = "Neu"
geaendert = "Alt"
'''
FR = '''[werkzeuge]
anzahl = { one = "{n} outil", other = "{n} outils" }
gruss = "Bonjour {name}"
geaendert = "Ancien"
'''


@pytest.fixture
def ordner(tmp_path):
    for code, text in (("de", DE), ("fr", FR)):
        (tmp_path / code).mkdir()
        (tmp_path / code / "probe.toml").write_text(text, encoding="utf-8")
    (tmp_path / "zh").mkdir()
    return tmp_path


def _arten(a):
    return {(b.art, b.schluessel) for b in a.befunde}


def test_fehlt_und_nie_bestaetigt(ordner):
    a = sa.abgleichen("fr", ordner)
    assert _arten(a) == {("fehlt", "probe.werkzeuge.neu"), ("geaendert", "probe.werkzeuge.anzahl"),
                         ("geaendert", "probe.werkzeuge.gruss"), ("geaendert", "probe.werkzeuge.geaendert")}
    assert a.fehler() == []
    assert sa.abgleichen("zh", ordner).anzahl(["fehlt"]) == 4              # leere Sprache: alles fehlt


def test_bestaetigen_und_geaenderte_quelle(ordner):
    zahl, uebergangen = sa.bestaetigen("fr", ordner)
    assert zahl == 3 and uebergangen == []
    werte = json.loads((ordner / "fr" / "_quelle.json").read_text(encoding="utf-8"))
    assert set(werte) == {"probe.werkzeuge.anzahl", "probe.werkzeuge.gruss", "probe.werkzeuge.geaendert"}
    assert _arten(sa.abgleichen("fr", ordner)) == {("fehlt", "probe.werkzeuge.neu")}
    # Kommentar oder Formatierung ändern zählt nicht, der Text schon
    (ordner / "de" / "probe.toml").write_text(DE.replace("# Knopf", "# Schild").replace('geaendert = "Alt"',
                                                                                         'geaendert = "Neuer Text"'),
                                              encoding="utf-8")
    a = sa.abgleichen("fr", ordner)
    assert _arten(a) == {("fehlt", "probe.werkzeuge.neu"), ("geaendert", "probe.werkzeuge.geaendert")}
    assert a.von("geaendert")[0].grund == "deutscher Text geändert"
    # Mehrzahl: eine geänderte Form ändert den Prüfwert
    (ordner / "de" / "probe.toml").write_text(DE.replace("{n} Werkzeuge", "{n} Stück"), encoding="utf-8")
    assert ("geaendert", "probe.werkzeuge.anzahl") in _arten(sa.abgleichen("fr", ordner))


def test_bestaetigen_uebergeht_fehler_und_nur_liste(ordner):
    (ordner / "fr" / "probe.toml").write_text(FR.replace("Bonjour {name}", "Bonjour {nom}"), encoding="utf-8")
    zahl, uebergangen = sa.bestaetigen("fr", ordner, nur={"probe.werkzeuge.anzahl"})
    assert zahl == 1 and [(b.art, b.schluessel) for b in uebergangen] == [("platzhalter", "probe.werkzeuge.gruss")]
    werte = json.loads((ordner / "fr" / "_quelle.json").read_text(encoding="utf-8"))
    assert set(werte) == {"probe.werkzeuge.anzahl"}
    # veralteter Prüfwert eines nicht gelisteten Schlüssels bleibt stehen, verschwundene Schlüssel fallen weg
    werte["probe.werkzeuge.geaendert"] = "0000000000"
    werte["probe.gibt.es.nicht"] = "1111111111"
    (ordner / "fr" / "_quelle.json").write_text(json.dumps(werte), encoding="utf-8")
    sa.bestaetigen("fr", ordner, nur=set())
    werte = json.loads((ordner / "fr" / "_quelle.json").read_text(encoding="utf-8"))
    assert werte["probe.werkzeuge.geaendert"] == "0000000000" and "probe.gibt.es.nicht" not in werte


def test_verwaist_platzhalter_mehrzahl(ordner):
    (ordner / "fr" / "probe.toml").write_text(
        '[werkzeuge]\nanzahl = { one = "{n} outil" }\ngruss = "Bonjour {nom}"\ngeaendert = { one = "a", other = "b" }\n'
        'neu = "Nouveau {x"\nweg = "plus là"\n', encoding="utf-8")
    (ordner / "zh" / "probe.toml").write_text(
        '[werkzeuge]\nanzahl = { one = "{n} 件", other = "{n} 件" }\ngruss = "你好"\n', encoding="utf-8")
    a = sa.abgleichen("fr", ordner)
    assert _arten(a) == {("mehrzahl", "probe.werkzeuge.anzahl"), ("platzhalter", "probe.werkzeuge.gruss"),
                         ("mehrzahl", "probe.werkzeuge.geaendert"), ("platzhalter", "probe.werkzeuge.neu"),
                         ("verwaist", "probe.werkzeuge.weg")}
    assert len(a.fehler()) == 5
    z = sa.abgleichen("zh", ordner)
    assert {("mehrzahl", "probe.werkzeuge.anzahl"), ("platzhalter", "probe.werkzeuge.gruss")} <= _arten(z)
    # Einzahl ohne {n} ist erlaubt, zh mit nur other auch
    assert sa.eintrag_pruefen("fr", {"one": "{n} x", "other": "{n} y"}, {"one": "un outil", "other": "{n} outils"}) \
        is None
    assert sa.eintrag_pruefen("zh", {"one": "{n} x", "other": "{n} y"}, {"other": "{n} 件"}) is None


def test_unlesbare_datei_ist_ein_fehler(ordner):
    (ordner / "fr" / "kaputt.toml").write_text('a = "x"\na = "y"\n', encoding="utf-8")      # doppelter Schlüssel
    a = sa.abgleichen("fr", ordner)
    assert [(b.art, b.schluessel) for b in a.fehler()] == [("unlesbar", "fr/kaputt.toml")]
    assert "1 unlesbar" in sa.bericht([a], {}, kurz=True)


def test_arbeitsliste_mit_kommentar_und_bisher(ordner):
    sa.bestaetigen("fr", ordner)
    (ordner / "de" / "probe.toml").write_text(DE.replace('"Hallo {name}"', '"Guten Tag {name}"'), encoding="utf-8")
    liste = sa.arbeitsliste([sa.abgleichen("fr", ordner)], ordner)
    nach = {e["schluessel"]: e for e in liste}
    assert set(nach) == {"werkzeuge.neu", "werkzeuge.gruss"}
    gruss = nach["werkzeuge.gruss"]
    assert gruss == {"sprache": "fr", "art": "geaendert", "grund": "deutscher Text geändert", "bereich": "probe",
                     "datei": "sprachen/fr/probe.toml", "schluessel": "werkzeuge.gruss",
                     "deutsch": "Guten Tag {name}", "bisher": "Bonjour {name}", "kommentar": "Begrüßung # mit Raute",
                     "tabelle_kommentar": "Werkzeugtexte"}
    assert nach["werkzeuge.neu"]["bisher"] is None and nach["werkzeuge.neu"]["art"] == "fehlt"
    assert sa.kommentare(ordner / "de" / "probe.toml")["probe.werkzeuge.anzahl"]["kommentar"] == \
        "Knopf im Inspektor, kurz"


def test_kommandozeile(ordner, tmp_path, capsys):
    """Exit-Codes, Arbeitsliste schreiben, nach der Übersetzung mit derselben Liste bestätigen."""
    liste = tmp_path / "arbeit.json"
    assert sa.main(["--ordner", str(ordner), "fr", "--arbeitsliste", str(liste)]) == 1
    aus = capsys.readouterr().out
    assert "fr: 1 fehlt, 3 geändert, 0 verwaist" in aus and "probe.werkzeuge.neu" in aus
    assert sa.main(["--ordner", str(ordner), "fr", "--nur-fehler"]) == 0
    eintraege = json.loads(liste.read_text(encoding="utf-8"))
    assert {e["schluessel"] for e in eintraege} == {"werkzeuge.neu", "werkzeuge.anzahl", "werkzeuge.gruss",
                                                    "werkzeuge.geaendert"}
    # Übersetzer ergänzt „neu“, dann bestätigen mit der Liste
    with open(ordner / "fr" / "probe.toml", "a", encoding="utf-8") as datei:
        datei.write('neu = "Nouveau"\n')
    assert sa.main(["--ordner", str(ordner), "--bestaetigen", "fr", "--arbeitsliste", str(liste)]) == 0
    assert sa.main(["--ordner", str(ordner), "fr"]) == 0
    capsys.readouterr()
    with pytest.raises(SystemExit) as falsch:
        sa.main(["--ordner", str(ordner), "xx"])
    assert falsch.value.code == 2


# Nach der Prüfung durch Fable (Block 125)

def test_bestaetigen_bei_unlesbarer_datei_schreibt_nichts(ordner, capsys):
    """Fehler 1: Syntaxfehler in der Sprache oder in de. Früher fehlten danach Prüfwerte, und nach der Reparatur
    standen die Schlüssel als „nie bestätigt“ da; Exit war 0."""
    sa.bestaetigen("fr", ordner)
    vorher = (ordner / "fr" / "_quelle.json").read_text(encoding="utf-8")
    gut = (ordner / "fr" / "probe.toml").read_text(encoding="utf-8")
    for code in ("fr", "de"):
        datei = ordner / code / "probe.toml"
        alt = datei.read_text(encoding="utf-8")
        datei.write_text(alt + "kaputt = \n", encoding="utf-8")
        zahl, befunde = sa.bestaetigen("fr", ordner)
        assert zahl == 0 and [(b.art, b.schluessel) for b in befunde] == [("unlesbar", f"{code}/probe.toml")]
        assert sa.main(["--ordner", str(ordner), "--bestaetigen", "fr"]) == sa.EXIT_FEHLER
        assert "nicht bestätigt, Datei unlesbar" in capsys.readouterr().out
        assert (ordner / "fr" / "_quelle.json").read_text(encoding="utf-8") == vorher
        datei.write_text(alt, encoding="utf-8")
    assert (ordner / "fr" / "probe.toml").read_text(encoding="utf-8") == gut
    assert sa.abgleichen("fr", ordner).anzahl(["geaendert"]) == 0             # nach der Reparatur alles aktuell


def test_bestaetigen_behaelt_pruefwert_fehlender_schluessel(ordner):
    """Fehlt ein Schlüssel in der Sprache (versehentlich gelöscht, oder vom Code-Agenten wegen neuer Platzhalter),
    bleibt sein Prüfwert. Kommt dieselbe Übersetzung zurück und de blieb gleich, gilt sie wieder als aktuell."""
    sa.bestaetigen("fr", ordner)
    gut = (ordner / "fr" / "probe.toml").read_text(encoding="utf-8")
    (ordner / "fr" / "probe.toml").write_text(gut.replace('gruss = "Bonjour {name}"\n', ""), encoding="utf-8")
    sa.bestaetigen("fr", ordner)
    assert "probe.werkzeuge.gruss" in sa.pruefwerte_laden("fr", ordner)
    (ordner / "fr" / "probe.toml").write_text(gut, encoding="utf-8")
    assert sa.abgleichen("fr", ordner).anzahl(["geaendert"]) == 0


def test_bestaetigen_mit_liste_prueft_den_deutschen_text_der_liste(ordner, tmp_path, capsys):
    """Fehler 2: Zwischen Arbeitsliste und Bestätigung ändert eine parallel gemergte Spur den deutschen Text. Dann
    wird nicht bestätigt, der Schlüssel steht als „veraltet“ in der Ausgabe."""
    liste = tmp_path / "arbeit.json"
    sa.main(["--ordner", str(ordner), "fr", "--arbeitsliste", str(liste)])
    (ordner / "de" / "probe.toml").write_text(DE.replace('"Hallo {name}"', '"Servus {name}"'), encoding="utf-8")
    capsys.readouterr()
    assert sa.main(["--ordner", str(ordner), "--bestaetigen", "fr", "--arbeitsliste", str(liste)]) == sa.EXIT_FEHLER
    aus = capsys.readouterr().out
    assert "veraltet    probe.werkzeuge.gruss" in aus
    werte = sa.pruefwerte_laden("fr", ordner)
    assert "probe.werkzeuge.gruss" not in werte and "probe.werkzeuge.anzahl" in werte
    assert ("geaendert", "probe.werkzeuge.gruss") in _arten(sa.abgleichen("fr", ordner))


def test_arbeitsliste_eintrag_fuer_unlesbare_datei(ordner):
    """Fehler 3: früher Datei `sprachen/fr/fr/probe.toml` und Schlüssel „toml“."""
    (ordner / "fr" / "probe.toml").write_text('a = "x"\na = "y"\n', encoding="utf-8")
    eintrag, = [e for e in sa.arbeitsliste([sa.abgleichen("fr", ordner)], ordner) if e["art"] == "unlesbar"]
    assert eintrag["datei"] == "sprachen/fr/probe.toml" and eintrag["bereich"] == "probe"
    assert eintrag["schluessel"] == "" and eintrag["deutsch"] is None


def test_bestaetigen_listet_mehrzahl_ohne_other(ordner):
    """Fehler 4: `{ one = … }` ohne other liest der Loader als Gruppe; beim Bestätigen wurde das still übergangen."""
    (ordner / "fr" / "probe.toml").write_text(FR.replace('{ one = "{n} outil", other = "{n} outils" }',
                                                         '{ one = "{n} outil" }'), encoding="utf-8")
    zahl, uebergangen = sa.bestaetigen("fr", ordner)
    assert [(b.art, b.schluessel) for b in uebergangen] == [("mehrzahl", "probe.werkzeuge.anzahl")]
    assert zahl == 2 and "probe.werkzeuge.anzahl" not in sa.pruefwerte_laden("fr", ordner)


def test_unlesbare_quelle_meldet_nichts_verwaistes(ordner):
    """Hinweis 5: Ist eine de-Datei kaputt, steht sie als „unlesbar“ in jeder Sprache, und „verwaist“ entfällt (sonst
    löschte ein Code-Agent nach pflege.md gültige Übersetzungen)."""
    (ordner / "de" / "probe.toml").write_text(DE + "kaputt = \n", encoding="utf-8")
    a = sa.abgleichen("fr", ordner)
    assert [(b.art, b.schluessel) for b in a.fehler()] == [("unlesbar", "de/probe.toml")]
    assert a.von("verwaist") == []
    assert sa.main(["--ordner", str(ordner), "fr", "--kurz"]) == sa.EXIT_FEHLER


def test_exit_codes_offen_und_fehler(ordner):
    """Offen (1) und Fehler (3) sind unterscheidbar; installer/bauen.bat warnt bei 1 und bricht bei 3 ab."""
    assert sa.main(["--ordner", str(ordner), "fr", "--kurz"]) == sa.EXIT_OFFEN
    (ordner / "fr" / "probe.toml").write_text(FR + 'weg = "x"\n', encoding="utf-8")
    assert sa.main(["--ordner", str(ordner), "fr", "--kurz"]) == sa.EXIT_FEHLER
    assert sa.main(["--ordner", str(ordner), "fr", "--kurz", "--nur-fehler"]) == sa.EXIT_FEHLER
    bauen = (WURZEL / "installer" / "bauen.bat").read_text(encoding="utf-8")
    assert "sprachabgleich.py" in bauen and "--nur-fehler" not in bauen
