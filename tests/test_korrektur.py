# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 9: Manuelle Korrektur (Lastenheft 3.8) und Entzerrung ausschaltbar (F5a)."""

import cv2
import numpy as np

from werkzeugkontur import PX_PRO_MM
from werkzeugkontur.entzerrung import bild_laden, skalieren_ueber_quadrat
from werkzeugkontur.erkennung import Parameter, quadrat_finden, werkzeuge_finden
from werkzeugkontur.korrektur import Korrektur, Ziel
from werkzeugkontur import pipeline


def _blatt():
    return np.full((297 * PX_PRO_MM, 210 * PX_PRO_MM, 3), 225, dtype=np.uint8)


def _rechteck(bild, x_mm, y_mm, b_mm, h_mm, farbe):
    cv2.rectangle(bild, (int(x_mm * PX_PRO_MM), int(y_mm * PX_PRO_MM)),
                  (int((x_mm + b_mm) * PX_PRO_MM) - 1, int((y_mm + h_mm) * PX_PRO_MM) - 1), farbe, cv2.FILLED)


def _chrom_mit_spiegelung():
    """Chromstab 20 x 100 mm, an dessen linker Kante eine papierhelle Spiegelung 6 x 10 mm liegt.

    Die Spiegelung hat keine Kante zum Papier; die Automatik frisst dort eine Kerbe ins Werkzeug.
    """
    bild = _blatt()
    _rechteck(bild, 100, 40, 20, 100, (150, 150, 150))
    _rechteck(bild, 100, 80, 6, 10, (225, 225, 225))
    return bild


def _breite_bei(werkzeug, y_mm):
    maske = np.zeros((297 * PX_PRO_MM, 210 * PX_PRO_MM), dtype=np.uint8)
    cv2.drawContours(maske, [werkzeug.aussen], -1, 255, cv2.FILLED)
    xs = np.where(maske[int(y_mm * PX_PRO_MM)] > 0)[0]
    return (xs.max() - xs.min() + 1) / PX_PRO_MM if len(xs) else 0.0


def test_spiegelung_frisst_kerbe_ohne_korrektur():
    werkzeuge = werkzeuge_finden(_chrom_mit_spiegelung(), Parameter(), None)
    assert len(werkzeuge) == 1
    assert _breite_bei(werkzeuge[0], 85) < 15      # Kerbe von 6 mm
    assert abs(_breite_bei(werkzeuge[0], 120) - 20) < 0.5


def test_pinsel_repariert_kerbe():
    bild = _chrom_mit_spiegelung()
    k = Korrektur(*bild.shape[:2])
    assert k.pinsel([(102 * PX_PRO_MM, 78 * PX_PRO_MM), (102 * PX_PRO_MM, 92 * PX_PRO_MM)], 3.0, Ziel.WERKZEUG)
    werkzeuge = werkzeuge_finden(bild, Parameter(), None, korrektur=k)
    assert len(werkzeuge) == 1
    # Pinsel ragt 1 mm über die linke Kante hinaus (Mitte 102, Radius 3): Kerbe zu, Kontur bei 99
    assert 19.8 <= _breite_bei(werkzeuge[0], 85) <= 21.5


def test_wiederholen_nach_rueckgaengig():
    k = Korrektur(100, 100)
    k.pinsel([(50, 50)], 1.0, Ziel.WERKZEUG)
    k.lasso([(10, 10), (30, 10), (30, 30)], Ziel.PAPIER)
    assert not k.wiederholen_moeglich
    assert k.rueckgaengig() and k.wiederholen_moeglich
    assert k.papier[12, 20] == 0
    assert k.wiederholen() and k.papier[12, 20] > 0
    assert not k.wiederholen_moeglich
    assert k.rueckgaengig() and k.rueckgaengig()
    assert k.leer and not k.rueckgaengig_moeglich
    assert k.wiederholen() and k.wiederholen() and not k.wiederholen()
    assert k.werkzeug[50, 50] > 0 and k.papier[12, 20] > 0
    k.rueckgaengig()
    k.pinsel([(80, 80)], 1.0, Ziel.WERKZEUG)       # neuer Schritt verwirft den Wiederholen-Stapel
    assert not k.wiederholen_moeglich
    k.loeschen()
    assert k.leer and k.rueckgaengig() and k.werkzeug[80, 80] > 0


def test_eigene_regler_wirken_nur_im_umfeld_des_werkzeugs():
    """Zwei Stäbe mit fast papierheller Spiegelung; nur der rechte bekommt eine eigene Helligkeitsgrenze."""
    from werkzeugkontur.pipeline import Profil, WerkzeugEinstellungen
    bild = _blatt()
    for x in (100, 150):
        _rechteck(bild, x, 40, 20, 100, (170, 170, 170))
        _rechteck(bild, x, 80, 6, 10, (215, 215, 215))
    ohne = werkzeuge_finden(bild, Parameter(), None)
    assert len(ohne) == 2 and all(_breite_bei(w, 85) < 15 for w in ohne)
    rechts = max(ohne, key=lambda w: w.aussen.reshape(-1, 2)[:, 0].mean())
    v = pipeline.Vorbereitet(None, type("E", (), {"bild": bild, "info": ""})(), bild,
                             pipeline.hintergrund_schaetzen(bild), pipeline.papier_ausgleichen(bild), None,
                             Korrektur(*bild.shape[:2]))
    v.profile.append(Profil(pipeline.punkt_im_werkzeug(rechts.aussen),
                            WerkzeugEinstellungen(helligkeit_an=True, helligkeit_bis=0.97, offset_mm=1.0)))
    ergebnis = pipeline.analysieren(v, pipeline.Einstellungen())
    assert len(ergebnis.werkzeuge) == 2
    links_e, rechts_e = sorted(ergebnis.werkzeuge, key=lambda w: w.roh_mm[:, 0].mean())
    assert links_e.profil is None and rechts_e.profil is not None
    assert _breite_bei(links_e.werkzeug, 85) < 15                  # Kerbe bleibt
    assert abs(_breite_bei(rechts_e.werkzeug, 85) - 20) < 1.0      # Kerbe zu
    assert abs(rechts_e.abmessungen.breite_mm - 22) < 0.3           # eigener Offset 1 mm
    assert abs(links_e.abmessungen.breite_mm - 20) < 0.3


def test_lasso_repariert_kerbe_genau():
    bild = _chrom_mit_spiegelung()
    k = Korrektur(*bild.shape[:2])
    ecken = [(100, 79), (107, 79), (107, 91), (100, 91)]
    assert k.lasso([(x * PX_PRO_MM, y * PX_PRO_MM) for x, y in ecken], Ziel.WERKZEUG)
    werkzeuge = werkzeuge_finden(bild, Parameter(), None, korrektur=k)
    assert abs(_breite_bei(werkzeuge[0], 85) - 20) < 0.3


def test_papier_pinsel_entfernt_flaeche():
    bild = _blatt()
    _rechteck(bild, 100, 40, 20, 100, (40, 40, 40))
    _rechteck(bild, 130, 40, 10, 10, (40, 40, 40))       # Schmutzfleck 10 x 10
    k = Korrektur(*bild.shape[:2])
    k.lasso([(128 * PX_PRO_MM, 38 * PX_PRO_MM), (142 * PX_PRO_MM, 38 * PX_PRO_MM),
             (142 * PX_PRO_MM, 52 * PX_PRO_MM), (128 * PX_PRO_MM, 52 * PX_PRO_MM)], Ziel.PAPIER)
    werkzeuge = werkzeuge_finden(bild, Parameter(), None, korrektur=k)
    assert len(werkzeuge) == 1
    assert abs(_breite_bei(werkzeuge[0], 45) - 20) < 0.5


def test_radierer_entfernt_pinsel_und_papier():
    k = Korrektur(100, 100)
    k.pinsel([(20, 50), (80, 50)], 0.5, Ziel.WERKZEUG)
    k.pinsel([(50, 20)], 0.5, Ziel.PAPIER)
    assert k.radieren([(50, 50), (50, 20)], 0.5)
    assert k.werkzeug[50, 50] == 0 and k.papier[20, 50] == 0
    assert k.werkzeug[50, 20] == 255                       # außerhalb des Radierers bleibt der Strich
    assert not k.radieren([(10, 90)], 0.5)                  # dort ist nichts: kein Schritt
    assert k.rueckgaengig()                                  # Radierer zurück
    assert k.werkzeug[50, 50] == 255 and k.papier[20, 50] == 255
    assert k.wiederholen() and k.werkzeug[50, 50] == 0


def test_strich_maske():
    from werkzeugkontur.korrektur import strich_maske
    punkt = strich_maske([(50, 50)], 1.0, (100, 100))
    assert punkt[50, 50] == 255 and punkt[50, 50 + PX_PRO_MM + 2] == 0
    strich = strich_maske([(10, 50), (90, 50)], 1.0, (100, 100))
    assert strich[50, 10:90].min() == 255 and strich[10, 50] == 0
    assert not strich_maske([], 1.0, (100, 100)).any()


def test_rueckgaengig_und_loeschen():
    k = Korrektur(100, 100)
    assert not k.rueckgaengig_moeglich
    k.pinsel([(50, 50)], 1.0, Ziel.WERKZEUG)
    k.pinsel([(20, 20)], 1.0, Ziel.PAPIER)
    assert k.werkzeug[50, 50] == 255 and k.papier[20, 20] == 255
    assert k.rueckgaengig()
    assert k.papier[20, 20] == 0 and k.werkzeug[50, 50] == 255
    k.pinsel([(50, 50)], 1.0, Ziel.PAPIER)                # überschreibt Werkzeug an derselben Stelle
    assert k.werkzeug[50, 50] == 0 and k.papier[50, 50] == 255
    k.loeschen()
    assert k.leer
    assert k.rueckgaengig()
    assert k.papier[50, 50] == 255
    assert k.rueckgaengig() and k.rueckgaengig()
    assert k.leer and not k.rueckgaengig()


def test_speichern_und_laden(tmp_path):
    k = Korrektur(120, 80)
    k.pinsel([(10, 10), (30, 10)], 0.3, Ziel.WERKZEUG)
    k.lasso([(50, 50), (70, 50), (70, 90)], Ziel.PAPIER)
    datei = Korrektur.dateipfad(tmp_path / "Zange.jpeg")
    assert datei.name == "Zange.korrektur.png"
    k.speichern(datei)
    geladen = Korrektur.laden(datei, 120, 80)
    assert np.array_equal(geladen.werkzeug, k.werkzeug) and np.array_equal(geladen.papier, k.papier)
    assert Korrektur.laden(datei, 100, 80).leer                 # falsche Größe: leer
    assert Korrektur.laden(tmp_path / "fehlt.png", 120, 80).leer
    Korrektur(120, 80).speichern(datei)                          # leere Korrektur löscht die Datei
    assert not datei.exists()


def test_luecken_schliessen_regler():
    # Kleine Spiegelung 6 x 3 mm an der Kante: Lücke in der Kante ist 3 mm lang.
    bild = _blatt()
    _rechteck(bild, 100, 40, 20, 100, (150, 150, 150))
    _rechteck(bild, 100, 80, 6, 3, (225, 225, 225))
    ohne = werkzeuge_finden(bild, Parameter(), None)
    assert _breite_bei(ohne[0], 81.5) < 15
    mit = werkzeuge_finden(bild, Parameter(luecken_schliessen_mm=4.0), None)
    assert len(mit) == 1
    assert abs(_breite_bei(mit[0], 81.5) - 20) < 1.0
    assert abs(_breite_bei(mit[0], 120) - 20) < 0.5


def test_helligkeitsgrenze_regler():
    # Spiegelung fast papierhell (215 von 225, also 95,6 %): zu schwach für eine Kante, aber unter 97 %.
    bild = _blatt()
    _rechteck(bild, 100, 40, 20, 100, (170, 170, 170))    # 75 % der Papierhelligkeit
    _rechteck(bild, 100, 80, 6, 10, (215, 215, 215))
    ohne = werkzeuge_finden(bild, Parameter(), None)
    assert _breite_bei(ohne[0], 85) < 15
    mit = werkzeuge_finden(bild, Parameter(helligkeit_bis=0.97), None)
    assert abs(_breite_bei(mit[0], 85) - 20) < 1.0
    # Untere Grenze: Bereich 80 bis 97 % trifft nur die Spiegelung, nicht den Stab (75 %); Kerbe bleibt
    nur_spiegelung = werkzeuge_finden(bild, Parameter(helligkeit_von=0.8, helligkeit_bis=0.97), None)
    assert abs(_breite_bei(nur_spiegelung[0], 85) - 20) < 1.0      # Spiegelung selbst ist markiert
    mit = werkzeuge_finden(bild, Parameter(helligkeit_von=0.0, helligkeit_bis=0.97), None)
    assert abs(_breite_bei(mit[0], 85) - 20) < 1.0


def test_skalieren_ueber_quadrat_beispielbild(beispielbild_pfad):
    bild = bild_laden(beispielbild_pfad)
    e = skalieren_ueber_quadrat(bild, 50.0)
    assert e.quelle == "skaliert"
    assert abs(e.bild.shape[1] / e.bild.shape[0] - bild.shape[1] / bild.shape[0]) < 0.01   # Seitenverhältnis bleibt
    q = quadrat_finden(e.bild)
    assert q is not None and abs(q.kante_mm - 50.0) < 0.2


def test_pipeline_ohne_entzerrung(beispielbild_pfad):
    from werkzeugkontur.entzerrung import Referenz
    v = pipeline.vorbereiten(beispielbild_pfad, referenz=Referenz.QUADRAT)
    e = pipeline.analysieren(v, pipeline.Einstellungen(referenz=Referenz.QUADRAT))
    assert not any("Keine Entzerrung" in w for w in e.warnungen)
    groesstes = e.werkzeuge[0]
    assert abs(groesstes.abmessungen.laenge_mm - 238.0) <= 2.0
    assert abs(groesstes.abmessungen.breite_mm - 77.0) <= 2.0


def test_pipeline_korrektur_wird_geladen(tmp_path, beispielbild_pfad):
    import shutil
    bild = tmp_path / "Messschieber.jpeg"
    shutil.copy(beispielbild_pfad, bild)
    v = pipeline.vorbereiten(bild)
    assert v.korrektur.leer
    v.korrektur.lasso([(10 * PX_PRO_MM, 10 * PX_PRO_MM), (40 * PX_PRO_MM, 10 * PX_PRO_MM), (40 * PX_PRO_MM, 40 * PX_PRO_MM)], Ziel.WERKZEUG)
    v.korrektur_speichern()
    assert Korrektur.dateipfad(bild).exists()
    v2 = pipeline.vorbereiten(bild)
    assert not v2.korrektur.leer
    e = pipeline.analysieren(v2, pipeline.Einstellungen())
    assert len(e.werkzeuge) == 2       # Messschieber und das gemalte Dreieck
