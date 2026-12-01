# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 90: alte Standard-Bins der Schubladen werden zu Einsätzen mit Fächern (Suite S51, S52a), ohne Qt."""

import json

import pytest

from werkzeugkontur import ablage as ab
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import faecher as fc
from werkzeugkontur import gridmass as gm
from werkzeugkontur import netzkern as nk
from werkzeugkontur import schubladen as sb
from werkzeugkontur import standardbins_umwandeln as su

# Volumen des alten Körpers `gridfinity.standardbin_koerper` (Block 64, entfernt in Block 90), einmal gemessen
ALT_VOLUMEN_MM3 = {"std:2x1x3:f2x1": 26337.12350039059, "std:1x1x3": 13676.111452454039,
                   "std:3x2x6:f2x3": 93571.85906013046}


def _schublade(ordner, name, nummer, standardbins, einsaetze=()):
    daten = {"format": 1, "kennung": name, "ort": "Werkstatt", "schrank": 1, "nummer": nummer, "bemerkung": "",
             "innenmass": {"breite": 510, "tiefe": 335, "hoehe": 100}, "einsaetze": list(einsaetze),
             "werkzeuge": [], "standardbins": list(standardbins)}
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"{name}.json").write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")


def _platz(feld, i, j, drehung=0):
    return {"feld": feld, "zelle": [i, j], "drehung": drehung}


@pytest.fixture
def ablage(tmp_path):
    a = ab.Ablage(tmp_path / "Haupt")
    # Block-64-Format: lesbare Angaben neben Kennung, Anzahl und Plätzen
    _schublade(a.schubladen, "s1", 1, [
        {"kennung": "std:2x1x3:f2x1", "anzahl": 3, "breite": 2, "tiefe": 1, "hoehe": 3, "faecher": {"x": 2, "y": 1},
         "lippe": True, "loecher": "magnete", "plaetze": [_platz("f1", 0, 0), _platz("f1", 4, 2, 90)]},
        {"kennung": "std:1x1x3:ohnelippe:schrauben", "anzahl": 1, "plaetze": [_platz("f1", 6, 0)]},
        {"kennung": "std:kaputt", "anzahl": 1}])
    _schublade(a.schubladen, "s2", 2, [{"kennung": "std:2x1x3:f2x1", "anzahl": 1, "plaetze": [_platz("f1", 1, 1)]}],
               einsaetze=[{"kennung": "ratschen", "anzahl": 1, "plaetze": [_platz("f1", 3, 3)]}])
    _schublade(a.schubladen, "s3", 3, [], einsaetze=[{"kennung": "ratschen", "anzahl": 2}])
    return a


def test_art_aus_der_kennung():
    a = su.art("std:2x1x3:f2x1")
    assert (a.breite, a.tiefe, a.hoehe, a.faecher_x, a.faecher_y, a.lippe, a.loecher) == (2, 1, 3, 2, 1, True,
                                                                                          "magnete")
    assert a.name == "Bin 2×1×3 2×1" and a.gm_loecher() == gm.Loecher(magnete=True)
    b = su.art("std:1x1x3:ohnelippe:schrauben")
    assert b.name == "Bin 1×1×3 1×1, ohne Lippe, Schraublöcher" and not b.lippe
    assert b.gm_loecher() == gm.Loecher(magnete=False, schrauben=True)
    assert su.art("std:1x1x3:ohne").gm_loecher() is None
    for kaputt in ("std:kaputt", "std:0x1x3", "std:1x1x3:f11x1", "std:1x1x3:bunt", "abc123", "", None):
        assert su.art(kaputt) is None


def test_einsatz_der_art_mit_faechern():
    e = su.art("std:3x2x6:f2x3:beides").einsatz("std:3x2x6:f2x3:beides")
    assert (e.breite, e.tiefe, e.hoehe, e.lippe) == (3, 2, 6, True)
    assert e.loecher == gm.Loecher(magnete=True, schrauben=True)
    assert fc.gleich_geteilt(e.faecher) == (2, 3) and e.werkzeuge == [] and not e.groesse_automatisch
    assert e.herkunft == "std:3x2x6:f2x3:beides"
    with pytest.raises(ValueError):
        su.art("std:1x1x3:f10x1").einsatz()                 # zehn Fächer passen nicht in eine Einheit


def test_herkunft_im_json_nur_wenn_gesetzt():
    e = em.Einsatz(breite=2, tiefe=1, hoehe=3)
    assert "herkunft" not in e.nach_json()
    e.herkunft = "std:2x1x3:f2x1"
    d = json.loads(json.dumps(e.nach_json()))
    assert d["herkunft"] == "std:2x1x3:f2x1" and em.Einsatz.aus_json(d) == e


def test_umwandeln_legt_je_art_einen_einsatz_an(ablage):
    erg = su.umwandeln(ablage)
    assert erg.bins == 5 and erg.schubladen == 2 and len(erg.neue) == 2
    assert erg.text.startswith("5 Standard-Bins in Einsätze umgewandelt.")
    assert any("std:kaputt" in h for h in erg.hinweise)
    verz = ab.einsaetze(ablage)
    namen = sorted(d.name for d in verz.dateien)
    assert namen == ["Bin 1×1×3 1×1, ohne Lippe, Schraublöcher", "Bin 2×1×3 2×1"]
    bin2 = next(d for d in verz.dateien if d.daten["herkunft"] == "std:2x1x3:f2x1")
    bin1 = next(d for d in verz.dateien if d.daten["herkunft"] == "std:1x1x3:ohnelippe:schrauben")
    assert bin2.pfad.name == "Bin 2×1×3 2×1.json"
    e = em.Einsatz.aus_json(bin2.daten)
    assert (e.breite, e.tiefe, e.hoehe, e.lippe, e.loecher) == (2, 1, 3, True, gm.Loecher(magnete=True))
    assert fc.gleich_geteilt(e.faecher) == (2, 1)
    e1 = em.Einsatz.aus_json(bin1.daten)
    assert not e1.lippe and e1.loecher == gm.Loecher(magnete=False, schrauben=True) and e1.faecher is not None
    bestand = sb.lesen(ablage.schubladen)
    s1, s2, s3 = (bestand.finden(k) for k in ("s1", "s2", "s3"))
    # gleiche Anzahl und Plätze, die lesbaren Angaben fallen weg; der unlesbare Eintrag bleibt
    p = next(q for q in s1.einsaetze if q.kennung == bin2.kennung)
    assert p.anzahl == 3 and p.extra == {"plaetze": [_platz("f1", 0, 0), _platz("f1", 4, 2, 90)]}
    p = next(q for q in s1.einsaetze if q.kennung == bin1.kennung)
    assert p.anzahl == 1 and p.extra == {"plaetze": [_platz("f1", 6, 0)]}
    assert [q.kennung for q in s1.standardbins] == ["std:kaputt"]
    assert [(q.kennung, q.anzahl) for q in s2.einsaetze] == [("ratschen", 1), (bin2.kennung, 1)]
    assert s2.standardbins == [] and "standardbins" not in json.loads(bestand.pfade["s2"].read_text("utf-8"))
    assert s3.einsaetze == [sb.Posten("ratschen", 2)]


def test_umwandeln_idempotent_und_wiederverwendet(ablage):
    su.umwandeln(ablage)
    vorher = {p: p.read_bytes() for p in (ablage.hauptordner).rglob("*.json")}
    erg = su.umwandeln(ablage)
    assert erg.bins == 0 and erg.neue == [] and erg.schubladen == 0
    assert {p: p.read_bytes() for p in (ablage.hauptordner).rglob("*.json")} == vorher
    # eine alte Datei taucht wieder auf (Sicherung, Abgleich): derselbe Einsatz, Plätze kommen dazu
    bin2 = next(d for d in ab.einsaetze(ablage).dateien if d.daten["herkunft"] == "std:2x1x3:f2x1")
    alt = sb.lesen(ablage.schubladen)
    neu = alt.kopie()
    s2 = neu.finden("s2")
    s2.standardbins.append(sb.Posten("std:2x1x3:f2x1", 2, {"plaetze": [_platz("f1", 5, 5)]}))
    sb.aenderung(ablage.schubladen, alt, neu).anwenden()
    # im Designer gespeichert: die Herkunft bleibt
    e = em.laden(bin2.pfad)
    e.bemerkung = "geändert"
    em.speichern(e, bin2.pfad)
    erg = su.umwandeln(ablage)
    assert erg.bins == 2 and erg.neue == [] and len(ab.einsaetze(ablage).dateien) == 2
    p = next(q for q in sb.lesen(ablage.schubladen).finden("s2").einsaetze if q.kennung == bin2.kennung)
    assert p.anzahl == 3 and p.extra["plaetze"] == [_platz("f1", 1, 1), _platz("f1", 5, 5)]


def test_ohne_standardbins_nichts_zu_tun(tmp_path):
    a = ab.Ablage(tmp_path / "Leer")
    erg = su.umwandeln(a)
    assert erg.bins == 0 and erg.text == "" and not a.einsaetze.exists() and not a.schubladen.exists()


def test_alte_schublade_bleibt_bis_zur_umwandlung_erhalten(ablage):
    """Wer eine Schublade vor der Umwandlung ändert (Reiter Schubladen), verliert die Standard-Bins nicht."""
    alt = sb.lesen(ablage.schubladen)
    neu = alt.kopie()
    neu.finden("s1").bemerkung = "neu"
    sb.aenderung(ablage.schubladen, alt, neu).anwenden()
    roh = json.loads(alt.pfade["s1"].read_text("utf-8"))
    assert [b["kennung"] for b in roh["standardbins"]] == ["std:2x1x3:f2x1", "std:1x1x3:ohnelippe:schrauben",
                                                           "std:kaputt"]
    assert roh["standardbins"][0]["faecher"] == {"x": 2, "y": 1}
    assert su.umwandeln(ablage).bins == 5


@pytest.mark.parametrize("kennung", sorted(ALT_VOLUMEN_MM3))
def test_volumen_wie_der_alte_standardbin(kennung):
    e = su.art(kennung).einsatz(kennung)
    n = nk.netzkern_koerper(e, {}, farben=False)
    assert not n.warnungen
    assert n.teil.volume() == pytest.approx(ALT_VOLUMEN_MM3[kennung], rel=0.001)
