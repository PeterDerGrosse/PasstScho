# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 97: Rechts-Ziehen verschiebt die 2D-Ansichten, Rechtsklick ohne Weg öffnet weiter das Menü. Block 126:
im Werkzeug Schnittlinie schließt der Rechtsklick die Linie ab statt das Menü zu öffnen."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QPixmap
from PySide6.QtWidgets import QApplication

from werkzeugkontur import gui_ansicht as ga
from werkzeugkontur.gui import Modus, Vorschau
from werkzeugkontur.gui_einsatz import Draufsicht
from werkzeugkontur.gui_schublade import PlanSicht


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _p(punkt):
    return QPointF(*punkt) if isinstance(punkt, tuple) else QPointF(punkt)


def _maus(view, art, punkt, knopf, gedrueckt):
    punkt = _p(punkt)
    QApplication.sendEvent(view.viewport(), QMouseEvent(
        art, punkt, view.viewport().mapToGlobal(punkt), knopf, gedrueckt, Qt.NoModifier))


def _rechts_ziehen(view, start, weg):
    start = _p(start)
    _maus(view, QEvent.MouseButtonPress, start, Qt.RightButton, Qt.RightButton)
    for bruch in (0.5, 1.0):
        _maus(view, QEvent.MouseMove, start + _p(weg) * bruch, Qt.NoButton, Qt.RightButton)
    _maus(view, QEvent.MouseButtonRelease, start + _p(weg), Qt.RightButton, Qt.NoButton)


def _aufraeumen(view):
    """View am Testende schließen und sofort zerstören (Block 107). Ohne das hält der Zyklus View ↔ RechtsZiehen
    das sichtbare Fenster am Leben, bis die Speicherbereinigung es irgendwann mitten in einem späteren Test löscht."""
    view.close()
    view.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def _zentrum(view):
    r = view.viewport().rect()
    return view.mapToScene(r.center())


class _PlanAnsicht:
    """Minimale Ansicht für PlanSicht: zählt Menü- und Drehaufrufe."""

    def __init__(self):
        self.menue = []
        self.dreht = False
        self.dreher = []

    def anzeige_plan(self):
        return None

    def rechts_dreht(self):
        return self.dreht

    def maus_rechts(self, x, y):
        (self.dreher if self.dreht else self.menue).append((x, y))

    def maus_druck(self, *a):
        pass

    def maus_zug(self, *a):
        pass


@pytest.fixture
def plansicht(app):
    ansicht = _PlanAnsicht()
    v = PlanSicht(ansicht)
    v.resize(600, 400)
    v.einpassen(v.rahmen.__class__(0, 0, 500, 300))
    v.show()
    app.processEvents()
    yield v
    _aufraeumen(v)


def test_plansicht_rechts_ziehen_schiebt_ohne_menue(plansicht):
    v = plansicht
    vorher = _zentrum(v)
    _rechts_ziehen(v, (300, 200), (40, 0))
    assert _zentrum(v).x() < vorher.x() - 1.0           # Inhalt folgt der Maus nach rechts
    assert v.ansicht.menue == [] and v.ansicht.dreher == []
    assert ga.vom_benutzer_bewegt(v)


def test_plansicht_rechtsklick_ohne_weg_menue_beim_loslassen(plansicht):
    v = plansicht
    _maus(v, QEvent.MouseButtonPress, (300, 200), Qt.RightButton, Qt.RightButton)
    assert v.ansicht.menue == []                        # beim Druck noch nichts
    _maus(v, QEvent.MouseButtonRelease, (300, 200), Qt.RightButton, Qt.NoButton)
    assert len(v.ansicht.menue) == 1


def test_plansicht_drehen_beim_ziehen_sofort_beim_druck(plansicht):
    v = plansicht
    v.ansicht.dreht = True
    _maus(v, QEvent.MouseButtonPress, (300, 200), Qt.RightButton, Qt.RightButton)
    assert len(v.ansicht.dreher) == 1 and v.ansicht.menue == []
    _maus(v, QEvent.MouseButtonRelease, (300, 200), Qt.RightButton, Qt.NoButton)
    assert len(v.ansicht.dreher) == 1 and v.ansicht.menue == []


def test_plansicht_resize_nach_verschieben_passt_nicht_neu_ein(plansicht, app):
    v = plansicht
    _rechts_ziehen(v, (300, 200), (60, 30))
    zentrum = _zentrum(v)
    skala = v.transform().m11()
    v.resize(700, 450)
    app.processEvents()
    assert v.transform().m11() == pytest.approx(skala)
    assert ga.vom_benutzer_bewegt(v)
    ga.einpassen(v)                                     # Einpassen-Aktion setzt den Merker zurück
    assert not ga.vom_benutzer_bewegt(v)
    gross = v.transform().m11()
    v.resize(600, 400)
    app.processEvents()
    assert v.transform().m11() < gross * 0.99           # passt wieder ein (kleineres Fenster, kleinerer Maßstab)


def test_plansicht_resize_ohne_benutzeraktion_passt_ein(plansicht, app):
    v = plansicht
    skala = v.transform().m11()
    v.resize(900, 600)
    app.processEvents()
    assert v.transform().m11() > skala


def test_3dmaus_schieben_setzt_merker(plansicht):
    assert not ga.vom_benutzer_bewegt(plansicht)
    ga.schieben(plansicht, 10, 5)
    assert ga.vom_benutzer_bewegt(plansicht)


@pytest.fixture
def draufsicht(app):
    v = Draufsicht()
    v.resize(600, 400)
    v.show()
    app.processEvents()
    yield v
    _aufraeumen(v)


def test_draufsicht_rechts_ziehen_schiebt_ohne_menue(draufsicht):
    v = draufsicht
    menues = []
    v.rechtsklick.connect(menues.append)
    vorher = _zentrum(v)
    _rechts_ziehen(v, (300, 200), (-40, 0))
    assert _zentrum(v).x() > vorher.x() + 1.0
    assert menues == []
    assert v.viewport().cursor().shape() != Qt.ClosedHandCursor


def test_draufsicht_rechtsklick_ohne_weg_sendet_signal(draufsicht):
    v = draufsicht
    menues = []
    v.rechtsklick.connect(menues.append)
    _rechts_ziehen(v, (300, 200), (0, 0))
    assert len(menues) == 1


def _links_klick(view, punkt):
    _maus(view, QEvent.MouseButtonPress, punkt, Qt.LeftButton, Qt.LeftButton)
    _maus(view, QEvent.MouseButtonRelease, punkt, Qt.LeftButton, Qt.NoButton)


def test_schnittlinie_rechtsklick_beendet_wie_enter(draufsicht):
    """Block 126 (Peter): Rechtsklick ohne Ziehen schließt die Schnittlinie ab, wie Enter oder Doppelklick; kein
    Kontextmenü, solange das Werkzeug läuft."""
    v = draufsicht
    menues, linien = [], []
    v.rechtsklick.connect(menues.append)
    v.linie_gezeichnet.connect(linien.append)
    v.linien_modus_setzen(True)
    _links_klick(v, (200, 200))
    _links_klick(v, (320, 140))
    _links_klick(v, (420, 260))
    _rechts_ziehen(v, (500, 300), (0, 0))
    assert len(linien) == 1 and len(linien[0]) == 3          # drei Punkte, der Rechtsklick setzt keinen vierten
    assert not v.linien_modus and menues == []
    # nach dem Werkzeug öffnet der Rechtsklick wieder das Menü
    _rechts_ziehen(v, (300, 200), (0, 0))
    assert len(menues) == 1


@pytest.mark.parametrize("punkte", [0, 1])
def test_schnittlinie_rechtsklick_mit_zu_wenig_punkten_bricht_ab(draufsicht, punkte):
    v = draufsicht
    menues, linien = [], []
    v.rechtsklick.connect(menues.append)
    v.linie_gezeichnet.connect(linien.append)
    v.linien_modus_setzen(True)
    for i in range(punkte):
        _links_klick(v, (200 + 50 * i, 200))
    _rechts_ziehen(v, (300, 250), (0, 0))
    assert linien == [] and menues == [] and not v.linien_modus and v._linie_neu is None


def test_schnittlinie_rechts_ziehen_schiebt_und_schliesst_nicht_ab(draufsicht):
    v = draufsicht
    menues, linien = [], []
    v.rechtsklick.connect(menues.append)
    v.linie_gezeichnet.connect(linien.append)
    v.linien_modus_setzen(True)
    _links_klick(v, (200, 200))
    _links_klick(v, (320, 140))
    vorher = _zentrum(v)
    _rechts_ziehen(v, (300, 200), (-40, 0))
    assert _zentrum(v).x() > vorher.x() + 1.0                  # verschoben
    assert v.linien_modus and linien == [] and menues == []    # Linie läuft weiter
    assert len(v._linie_neu["punkte"]) == 2
    _rechts_ziehen(v, (300, 200), (0, 0))                      # danach beendet ein Rechtsklick
    assert len(linien) == 1 and not v.linien_modus and menues == []


def test_draufsicht_resize_nach_verschieben(draufsicht, app):
    v = draufsicht
    _rechts_ziehen(v, (300, 200), (50, 50))
    skala = v.transform().m11()
    v.resize(800, 500)
    app.processEvents()
    assert v.transform().m11() == pytest.approx(skala)


class _Fenster:
    def __init__(self):
        self.radiert = []
        self.messung = []
        self.punkt = []

    def strich_radius_mm(self, art):
        return 1.0

    def radieren(self, punkte):
        self.radiert.append(punkte)

    def messung_menue(self, x, y):              # Block 134: Rechtsklick auf eine Strecke öffnet ein Menü
        self.messung.append((x, y))

    def bezug_treffer(self, x, y, r):
        return None

    def bezug_pfeil(self, dx, dy):
        return False

    def bezug_pfeile_abschliessen(self):
        pass

    def feinschliff_rechtsklick(self, x, y, r):     # Block 145: Punkt entfernen oder Bogen gerade machen
        self.punkt.append((x, y))


@pytest.fixture
def vorschau(app):
    f = _Fenster()
    v = Vorschau(f)
    v.resize(600, 400)
    pm = QPixmap(2000, 1500)
    pm.fill(Qt.white)
    v.bild_setzen(pm)
    v.show()
    app.processEvents()
    v.scale(3, 3)                                       # herangezoomt, damit Schieben Platz hat
    v.centerOn(1000, 750)
    yield v
    _aufraeumen(v)


def test_vorschau_zeiger_rechts_ziehen_schiebt(vorschau):
    v = vorschau
    vorher = _zentrum(v)
    _rechts_ziehen(v, (300, 200), (40, 0))
    assert _zentrum(v).x() < vorher.x() - 1.0


def test_vorschau_pinsel_rechts_radiert_weiter(vorschau):
    v = vorschau
    v.modus_setzen(Modus.PINSEL)
    vorher = _zentrum(v)
    _rechts_ziehen(v, (300, 200), (40, 0))
    assert len(v.fenster.radiert) == 1
    assert _zentrum(v) == vorher


def test_vorschau_messen_klick_menue_ziehen_schiebt(vorschau):
    v = vorschau
    v.modus_setzen(Modus.MESSEN)
    _rechts_ziehen(v, (300, 200), (0, 0))
    assert len(v.fenster.messung) == 1
    vorher = _zentrum(v)
    _rechts_ziehen(v, (300, 200), (40, 0))
    assert len(v.fenster.messung) == 1 and _zentrum(v).x() < vorher.x() - 1.0


def test_vorschau_feinschliff_klick_loescht_ziehen_schiebt(vorschau):
    v = vorschau
    v.modus_setzen(Modus.FEINSCHLIFF)
    _rechts_ziehen(v, (300, 200), (0, 0))
    assert len(v.fenster.punkt) == 1
    _rechts_ziehen(v, (300, 200), (40, 0))
    assert len(v.fenster.punkt) == 1


def test_vorschau_einpassen_nach_zoom_abseits_der_mitte_ohne_scrollbalken(vorschau, app):
    """Block 101a: Zoomen um einen Punkt am Rand erweitert das sceneRect; Einpassen setzt es zurück aufs Bild,
    es bleiben keine Scrollbalken stehen."""
    v = vorschau
    v.einpassen()
    app.processEvents()
    for _ in range(3):
        ga.zoomen(v, 0.6, QPointF(5, 5))                 # weg von der Ecke: der Ausschnitt reicht über das Bild
    app.processEvents()
    assert v.szene.sceneRect() != v.bild_item.boundingRect()
    v.einpassen()
    app.processEvents()
    assert v.szene.sceneRect() == v.bild_item.boundingRect()
    assert v.horizontalScrollBar().maximum() == 0 and v.verticalScrollBar().maximum() == 0
