# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 4: Werkzeuge vom Papier trennen (Lastenheft F12 bis F17, Abnahme A2)."""

import cv2
import numpy as np
import pytest

from conftest import (
    MESSSCHIEBER_BREITE_MM,
    MESSSCHIEBER_GEHAEUSE_MM,
    MESSSCHIEBER_LAENGE_MM,
    TOLERANZ_MM,
)
from werkzeugkontur import PX_PRO_MM
from werkzeugkontur.entzerrung import laden_und_entzerren
from werkzeugkontur.erkennung import (
    Parameter,
    _stabiler_lauf,
    empfindlichkeit_schaetzen,
    hinweise_rechnen,
    hintergrund_schaetzen,
    papier_ausgleichen,
    quadrat_finden,
    werkzeuge_finden,
)


def _blatt(groesse_mm=(210, 297), helligkeit=225):
    return np.full((groesse_mm[1] * PX_PRO_MM, groesse_mm[0] * PX_PRO_MM, 3), helligkeit, dtype=np.uint8)


def _mit_gefaelle(bild):
    """Helligkeitsgefälle von links (dunkler) nach rechts, wie bei seitlichem Licht."""
    gefaelle = np.linspace(0.7, 1.0, bild.shape[1], dtype=np.float32)[None, :, None]
    return np.clip(bild.astype(np.float32) * gefaelle, 0, 255).astype(np.uint8)


def _rechteck(bild, x_mm, y_mm, b_mm, h_mm, farbe):
    cv2.rectangle(bild, (int(x_mm * PX_PRO_MM), int(y_mm * PX_PRO_MM)),
                  (int((x_mm + b_mm) * PX_PRO_MM) - 1, int((y_mm + h_mm) * PX_PRO_MM) - 1), farbe, cv2.FILLED)


def _quadrat(bild, x_mm=30, y_mm=150, kante_mm=50):
    _rechteck(bild, x_mm, y_mm, kante_mm, kante_mm, (25, 25, 25))


def _abmessungen_mm(werkzeug):
    (_, (b, h), _) = cv2.minAreaRect(werkzeug.aussen)
    return max(b, h) / PX_PRO_MM, min(b, h) / PX_PRO_MM


def test_papier_ausgleich_macht_gefaelle_flach():
    bild = _mit_gefaelle(_blatt())
    grau = papier_ausgleichen(bild)
    links, rechts = grau[:, :200].mean(), grau[:, -200:].mean()
    assert abs(links - rechts) < 5
    assert 220 < grau.mean() < 240


def test_dunkles_werkzeug_mit_gefaelle():
    bild = _blatt()
    _quadrat(bild)
    _rechteck(bild, 100, 40, 20, 200, (40, 40, 40))     # dunkler Stab 20 x 200
    bild = _mit_gefaelle(bild)
    q = quadrat_finden(bild)
    werkzeuge = werkzeuge_finden(bild, Parameter(), q)
    assert len(werkzeuge) == 1
    laenge, breite = _abmessungen_mm(werkzeuge[0])
    assert abs(laenge - 200) < 0.5 and abs(breite - 20) < 0.5
    assert not werkzeuge[0].beruehrt_rand and not werkzeuge[0].beruehrt_quadrat


def test_helles_werkzeug_wird_ueber_kanten_gefuellt():
    # Chromfarbenes Werkzeug mit hellem Innenfeld (wie ein Display): fast papierhell, aber scharf berandet.
    bild = _blatt()
    _rechteck(bild, 100, 40, 30, 120, (150, 150, 150))
    _rechteck(bild, 105, 60, 20, 40, (230, 230, 230))    # helles Feld innen
    werkzeuge = werkzeuge_finden(bild, Parameter(), None)
    assert len(werkzeuge) == 1
    laenge, breite = _abmessungen_mm(werkzeuge[0])
    assert abs(laenge - 120) < 0.5 and abs(breite - 30) < 0.5
    assert werkzeuge[0].innen == []


def test_weicher_schatten_bleibt_draussen():
    # Werkzeug 20 mm breit, links davon eine 4 mm breite Schattenrampe von Papier auf halbe Helligkeit.
    bild = _blatt()
    x0 = 100
    rampe = np.linspace(225, 110, int(4 * PX_PRO_MM), dtype=np.uint8)
    for i, wert in enumerate(rampe):
        x = int((x0 - 4) * PX_PRO_MM) + i
        bild[40 * PX_PRO_MM:240 * PX_PRO_MM, x] = (wert, wert, wert)
    _rechteck(bild, x0, 40, 20, 200, (30, 30, 30))
    werkzeuge = werkzeuge_finden(bild, Parameter(), None)
    assert len(werkzeuge) == 1
    laenge, breite = _abmessungen_mm(werkzeuge[0])
    assert abs(breite - 20) < 0.6, f"Breite mit Schatten: {breite:.2f} mm"


def test_mehrere_werkzeuge_und_mindestflaeche():
    bild = _blatt()
    _quadrat(bild)
    _rechteck(bild, 100, 40, 20, 100, (40, 40, 40))
    _rechteck(bild, 150, 40, 40, 40, (40, 40, 40))
    _rechteck(bild, 150, 200, 3, 3, (40, 40, 40))          # 9 mm², unter der Mindestfläche
    werkzeuge = werkzeuge_finden(bild, Parameter(mindestflaeche_mm2=25), quadrat_finden(bild))
    assert len(werkzeuge) == 2
    assert werkzeuge[0].flaeche_px >= werkzeuge[1].flaeche_px   # größtes zuerst


def test_loch_wird_als_innenkontur_erkannt():
    bild = _blatt()
    _rechteck(bild, 100, 40, 60, 60, (40, 40, 40))
    _rechteck(bild, 120, 60, 20, 20, (225, 225, 225))      # Loch 20 x 20
    werkzeuge = werkzeuge_finden(bild, Parameter(innenkonturen=True), None)
    assert len(werkzeuge) == 1
    assert len(werkzeuge[0].innen) == 1
    # Ohne Schalter wird das Loch gefüllt (Standard für Werkzeugschalen).
    assert werkzeuge_finden(bild, Parameter(), None)[0].innen == []
    (_, (b, h), _) = cv2.minAreaRect(werkzeuge[0].innen[0])
    assert abs(max(b, h) / PX_PRO_MM - 20) < 0.5


def test_quadrat_wird_entfernt_und_beruehrung_gemeldet():
    bild = _blatt()
    _quadrat(bild)
    # Grauer Stab direkt neben dem Quadrat (x 80..100, Quadrat 30..80). Ein schwarzer Stab
    # würde mit dem Quadrat zu einer Fläche verschmelzen und die Quadratsuche scheitern lassen;
    # das ist bekannt und wird dann als "Quadrat nicht gefunden" gemeldet.
    _rechteck(bild, 80, 150, 20, 50, (130, 130, 130))
    q = quadrat_finden(bild)
    werkzeuge = werkzeuge_finden(bild, Parameter(), q)
    assert len(werkzeuge) == 1
    assert werkzeuge[0].beruehrt_quadrat
    laenge, _ = _abmessungen_mm(werkzeuge[0])
    assert laenge < 55   # das Quadrat selbst (50 mm) ist nicht Teil der Fläche


def test_randberuehrung():
    bild = _blatt()
    _rechteck(bild, 0, 100, 40, 20, (40, 40, 40))
    werkzeuge = werkzeuge_finden(bild, Parameter(), None)
    assert len(werkzeuge) == 1
    assert werkzeuge[0].beruehrt_rand


def test_leeres_blatt():
    assert werkzeuge_finden(_mit_gefaelle(_blatt()), Parameter(), None) == []


@pytest.fixture(scope="module")
def messschieber(beispielbild_pfad):
    e = laden_und_entzerren(beispielbild_pfad)
    hg = hintergrund_schaetzen(e.bild)
    q = quadrat_finden(e.bild)
    werkzeuge = werkzeuge_finden(e.bild, Parameter(), q, hg)
    assert werkzeuge, "Kein Werkzeug im Beispielbild gefunden"
    return e, werkzeuge


def test_beispielbild_ein_werkzeug(messschieber):
    _, werkzeuge = messschieber
    assert len(werkzeuge) == 1
    assert not werkzeuge[0].beruehrt_rand
    assert not werkzeuge[0].beruehrt_quadrat


def test_beispielbild_laenge_a2(messschieber):
    _, werkzeuge = messschieber
    laenge, _ = _abmessungen_mm(werkzeuge[0])
    assert abs(laenge - MESSSCHIEBER_LAENGE_MM) <= TOLERANZ_MM, f"Länge {laenge:.1f} mm"


def test_beispielbild_groesste_breite_a2(messschieber):
    _, werkzeuge = messschieber
    _, breite = _abmessungen_mm(werkzeuge[0])
    assert abs(breite - MESSSCHIEBER_BREITE_MM) <= TOLERANZ_MM, f"Breite {breite:.1f} mm"


@pytest.mark.xfail(strict=True, reason="Foto liefert 32,5 mm, Sollmaß 30 mm vom Meterstab; Gehäuse ist 16 mm hoch (Parallaxe), nachmessen")
def test_beispielbild_gehaeusebreite_a2(messschieber):
    # Gehäusebreite: Median der Zeilenbreiten 28 bis 34 mm unterhalb des oberen Endes,
    # also im Gehäuse oberhalb von Stellrad und Griffmulde.
    e, werkzeuge = messschieber
    maske = np.zeros(e.bild.shape[:2], dtype=np.uint8)
    cv2.drawContours(maske, [werkzeuge[0].aussen], -1, 255, cv2.FILLED)
    _, y, _, _ = cv2.boundingRect(werkzeuge[0].aussen)
    breiten = []
    for d_mm in range(28, 35):
        zeile = maske[y + d_mm * PX_PRO_MM]
        xs = np.where(zeile > 0)[0]
        breiten.append((xs.max() - xs.min() + 1) / PX_PRO_MM)
    gehaeuse = float(np.median(breiten))
    assert abs(gehaeuse - MESSSCHIEBER_GEHAEUSE_MM) <= TOLERANZ_MM, f"Gehäuse {gehaeuse:.1f} mm"


def test_blatt_auf_dunklem_tisch_ist_kein_werkzeug():
    """Foto ohne Entzerrung zeigt den Tisch mit: Die Blattkante ist eine geschlossene Kante,
    trotzdem darf nicht das ganze Blatt zum Werkzeug werden (Flutfüllung startet auch im Blatt)."""
    import cv2
    import numpy as np
    from werkzeugkontur import PX_PRO_MM
    from werkzeugkontur.erkennung import Parameter, werkzeuge_finden
    bild = np.full((297 * PX_PRO_MM, 210 * PX_PRO_MM, 3), 150, dtype=np.uint8)      # grauer Tisch
    cv2.rectangle(bild, (20 * PX_PRO_MM, 30 * PX_PRO_MM), (190 * PX_PRO_MM, 260 * PX_PRO_MM), (225, 225, 225), cv2.FILLED)
    cv2.rectangle(bild, (60 * PX_PRO_MM, 100 * PX_PRO_MM), (140 * PX_PRO_MM, 120 * PX_PRO_MM), (30, 30, 30), cv2.FILLED)
    werkzeuge = werkzeuge_finden(bild, Parameter(), None)
    assert len(werkzeuge) == 1
    x, y, b, h = cv2.boundingRect(werkzeuge[0].aussen)
    assert abs(b / PX_PRO_MM - 80) < 1.5 and abs(h / PX_PRO_MM - 20) < 1.5


def test_schraubendreher_mit_bezug_quadrat(beispielbild_pfad):
    """Sechs Schraubendreher auf einem Blatt, der Tisch ist mit im Bild, Bezug Kalibrierquadrat."""
    from werkzeugkontur.entzerrung import Referenz
    from werkzeugkontur.pipeline import Einstellungen, analysieren, vorbereiten
    pfad = beispielbild_pfad.with_name("Schraubendreher.jpg")
    if not pfad.exists():                                         # nur im privaten Repository
        pytest.skip(f"Foto fehlt: {pfad.name}")
    v = vorbereiten(pfad, referenz=Referenz.QUADRAT)
    assert v.quadrat is not None and abs(v.quadrat.kante_mm - 50) < 1
    e = analysieren(v, Einstellungen(referenz=Referenz.QUADRAT))
    laengen = sorted(w.abmessungen.laenge_mm for w in e.werkzeuge)
    assert laengen[-1] < 250                                        # kein Werkzeug so groß wie das Blatt
    assert sum(60 <= l <= 200 for l in laengen) >= 6                # Griffe oder ganze Schraubendreher
    # Helligkeitsbereich bis 40 %: die schwarzen Griffe sind sicher dabei
    e2 = analysieren(v, Einstellungen(referenz=Referenz.QUADRAT, helligkeit_an=True, helligkeit_von=0.0, helligkeit_bis=0.4))
    assert sum(60 <= w.abmessungen.laenge_mm <= 200 for w in e2.werkzeuge) >= 6



# Block 22: Hinweise Chromatizität und Textur, Schattenkanten


def test_harter_schatten_bleibt_draussen():
    """Stab 20 mm, links ein 6 mm breiter, tiefer Schatten (160 auf Papier 225).

    Der Schatten hat einen Halbschatten (Gauß σ 0,5 mm) wie im Foto bei 10 px/mm. Eine Kante
    ganz ohne Übergang wäre lokal nicht von einem grauen Werkzeug zu unterscheiden
    (test_helles_werkzeug_wird_ueber_kanten_gefuellt: 150 mit harter Kante).
    """
    bild = _blatt()
    schatten = _blatt()
    _rechteck(schatten, 94, 37, 26, 206, (160, 160, 160))
    bild = cv2.GaussianBlur(schatten, (0, 0), 0.5 * PX_PRO_MM)
    _rechteck(bild, 100, 40, 20, 200, (30, 30, 30))
    werkzeuge = werkzeuge_finden(bild, Parameter(), None)
    assert len(werkzeuge) == 1
    laenge, breite = _abmessungen_mm(werkzeuge[0])
    assert abs(breite - 20) < 0.6, f"Breite mit Schatten: {breite:.2f} mm"
    assert abs(laenge - 200) < 0.6, f"Länge mit Schatten: {laenge:.2f} mm"


def test_gebuerstetes_chrom():
    """Fast papierhell (215 auf 225), aber rau: Rauschen σ 10, leicht unscharf."""
    bild = _blatt()
    rng = np.random.default_rng(0)
    x0, y0, b, h = 100 * PX_PRO_MM, 40 * PX_PRO_MM, 30 * PX_PRO_MM, 120 * PX_PRO_MM
    flaeche = 215 + rng.normal(0, 10, (h, b))
    bild[y0:y0 + h, x0:x0 + b] = np.clip(flaeche, 0, 255).astype(np.uint8)[..., None]
    bild = cv2.GaussianBlur(bild, (0, 0), 0.8)
    werkzeuge = werkzeuge_finden(bild, Parameter(), None)
    assert len(werkzeuge) == 1
    laenge, breite = _abmessungen_mm(werkzeuge[0])
    assert abs(laenge - 120) < 0.8 and abs(breite - 30) < 0.8, f"{laenge:.2f} x {breite:.2f} mm"


@pytest.mark.parametrize("farbe", [(40, 40, 220), (150, 225, 255)], ids=["rot", "papierhell"])
def test_farbiger_griff(farbe):
    """Farbige Griffe über die Chromatizität. (150, 225, 255) hat denselben Grauwert wie das
    Papier (225): weder Helligkeit noch Kanten sehen ihn, nur die Farbe."""
    bild = _blatt()
    _rechteck(bild, 100, 40, 20, 100, farbe)
    werkzeuge = werkzeuge_finden(bild, Parameter(), None)
    assert len(werkzeuge) == 1
    laenge, breite = _abmessungen_mm(werkzeuge[0])
    assert abs(laenge - 100) < 0.6 and abs(breite - 20) < 0.6, f"{laenge:.2f} x {breite:.2f} mm"


def _kerbtiefe_klinge_mm(aussen, form, radius_mm=4):
    """Tiefste Kerbe in der oberen Hälfte (Klinge) einer Kontur, in mm.

    Ein Schließen mit Kreis radius_mm füllt die Kerben; ihre Tiefe ist der Abstand der
    gefüllten Pixel zum Rand der geschlossenen Fläche. Natürliche Einbuchtungen, breiter als
    der Kreis (Klinge zu Griffring), zählen so nicht mit; deshalb nicht convexityDefects.
    """
    maske = np.zeros(form, np.uint8)
    if np.issubdtype(np.asarray(aussen).dtype, np.floating):
        # nachgezogene Kontur (Block 24): auf 1/16 Pixel genau füllen
        cv2.fillPoly(maske, [np.round(np.asarray(aussen).reshape(-1, 2) * 16).astype(np.int32)], 255, cv2.LINE_8, 4)
    else:
        cv2.drawContours(maske, [aussen], -1, 255, cv2.FILLED)
    _, y, _, h = cv2.boundingRect(np.round(np.asarray(aussen)).astype(np.int32).reshape(-1, 1, 2))
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius_mm * PX_PRO_MM + 1,) * 2)
    zu = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, kern)
    tiefe = cv2.distanceTransform(zu, cv2.DIST_L2, 5)
    zone = np.zeros(form, bool)
    zone[y:y + int(0.55 * h)] = True
    werte = tiefe[(zu > 0) & (maske == 0) & zone]
    return float(werte.max()) / PX_PRO_MM if werte.size else 0.0


@pytest.fixture(scope="module")
def schere(beispielbild_pfad):
    from werkzeugkontur.pipeline import Einstellungen, analysieren, vorbereiten
    # Ohne "Umriss vereinfachen" (Block 27): Die Tests messen Kerben der Erkennung und des Nachzugs selbst.
    pfad = beispielbild_pfad.with_name("Schere.jpg")
    if not pfad.exists():                                         # nur im privaten Repository
        pytest.skip(f"Foto fehlt: {pfad.name}")
    e = analysieren(vorbereiten(pfad), Einstellungen(umriss_schliessen_mm=0.0))
    return e


def test_schere_ein_werkzeug(schere):
    """Verchromte Schere (Bezug A4): Spiegelungen sind papierhell, trotzdem eine Fläche."""
    assert len(schere.werkzeuge) == 1
    assert abs(schere.werkzeuge[0].abmessungen.laenge_mm - 266) <= 3
    # Stand Block 22 (grob): tiefste Kerbe an der Klinge 1,2 mm (Basislinie Block 21: 1,3 mm).
    assert _kerbtiefe_klinge_mm(schere.werkzeuge[0].werkzeug.aussen, schere.maske.shape) < 1.5


def test_schere_klinge_glatt(schere):
    """Block 23: der Feinabgleich (GrabCut) legt die Kante in die Helligkeitsrampe der Klinge;
    grob 1,2 mm Kerbtiefe, fein 0,4 mm (die tiefste Stelle liegt jetzt an der Spitze)."""
    assert schere.stufe.value == "fein"
    assert _kerbtiefe_klinge_mm(schere.werkzeuge[0].werkzeug.aussen, schere.maske.shape) < 0.5


def test_schere_nachzug_ohne_neue_kerben(schere):
    """Block 24: der Kantennachzug vertieft keine Kerbe (Maske 0,36 mm, nachgezogen ebenso)
    und die fertige Kontur schneidet sich nicht."""
    from werkzeugkontur.geometrie import selbstschnitte
    w = schere.werkzeuge[0]
    vorher = _kerbtiefe_klinge_mm(w.werkzeug.aussen, schere.maske.shape)
    nachher = _kerbtiefe_klinge_mm(w.aussen_fein_px, schere.maske.shape)
    assert nachher <= vorher + 0.05, f"Kerbtiefe {vorher:.2f} -> {nachher:.2f} mm"
    assert selbstschnitte(w.kontur.punkte) == []


# Block 26: Auto-Empfindlichkeit

def _schaetzen(bild, quadrat=None):
    """Scan ohne Zeitbudget: Unter Last (ganze Suite) rechnete er sonst weniger Stützstellen, und die
    Tests auf die Kurve schlugen fehl. Das Budget selbst gehört zur Oberfläche, nicht zu diesen Tests."""
    from werkzeugkontur import erkennung
    hg = hintergrund_schaetzen(bild)
    hinweise = hinweise_rechnen(bild, hg)
    budget, erkennung.SCAN_ZEIT_MAX_S = erkennung.SCAN_ZEIT_MAX_S, float("inf")
    try:
        return empfindlichkeit_schaetzen(bild, hinweise, None, quadrat)
    finally:
        erkennung.SCAN_ZEIT_MAX_S = budget


def test_empfindlichkeit_dunkler_stab_glattes_blatt():
    bild = _blatt()
    _rechteck(bild, 100, 40, 20, 200, (40, 40, 40))
    vorschlag, kurve = _schaetzen(bild)
    assert 0.3 <= vorschlag <= 0.7
    assert len(kurve) >= 6 and all(n == 1 for _, n, _ in kurve[:4])


def test_empfindlichkeit_stab_auf_rauschendem_blatt():
    """Papier mit Rauschen σ 8: die Erkennung ist dagegen robust, der Vorschlag bleibt in der Mitte."""
    rng = np.random.default_rng(1)
    bild = _blatt().astype(np.float32) + rng.normal(0, 8, (297 * PX_PRO_MM, 210 * PX_PRO_MM, 1))
    bild = np.clip(bild, 0, 255).astype(np.uint8)
    _rechteck(bild, 100, 40, 20, 200, (40, 40, 40))
    vorschlag, kurve = _schaetzen(bild)
    assert 0.3 <= vorschlag <= 0.7, kurve
    assert all(n == 1 for _, n, _ in kurve)


def test_stabiler_lauf_meidet_den_bereich_mit_zusatzobjekten():
    """Wo hohe Empfindlichkeit Körner zu Objekten macht (Anzahl steigt), liegt der Vorschlag darunter."""
    kurve = [(s / 10, 1 if s < 6 else 1 + s, 4000.0 + 5 * s) for s in range(11)]
    assert _stabiler_lauf(kurve) < 0.5


def test_empfindlichkeit_leeres_blatt_bleibt_bei_halb():
    vorschlag, kurve = _schaetzen(_blatt())
    assert vorschlag == 0.5
    assert all(n == 0 for _, n, _ in kurve)


def test_empfindlichkeit_messschieber(beispielbild_pfad):
    e = laden_und_entzerren(beispielbild_pfad)
    hg = hintergrund_schaetzen(e.bild)
    q = quadrat_finden(e.bild)
    vorschlag, _ = empfindlichkeit_schaetzen(e.bild, hinweise_rechnen(e.bild, hg), None, q)
    parameter = Parameter(empfindlichkeit=vorschlag)
    werkzeuge = werkzeuge_finden(e.bild, parameter, q, hg, hinweise=hinweise_rechnen(e.bild, hg))
    assert len(werkzeuge) == 1
    laenge, breite = _abmessungen_mm(werkzeuge[0])
    assert abs(laenge - MESSSCHIEBER_LAENGE_MM) < TOLERANZ_MM and abs(breite - MESSSCHIEBER_BREITE_MM) < TOLERANZ_MM


def test_stabiler_lauf_bevorzugt_laengsten_und_groesseren_lauf():
    assert _stabiler_lauf([(0.0, 1, 100.0), (0.5, 2, 100.0), (1.0, 3, 100.0)]) is None
    kurve = [(0.0, 3, 100.0), (0.1, 2, 100.0), (0.2, 2, 100.0), (0.3, 2, 100.0), (0.4, 1, 100.0),
             (0.5, 1, 200.0), (0.6, 1, 200.0), (0.7, 1, 200.0)]
    assert _stabiler_lauf(kurve) == pytest.approx(0.6)           # zwei Läufe zu je 3 Stützstellen: der mit mehr Fläche
