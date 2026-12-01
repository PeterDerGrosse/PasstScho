# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Maus von 3Dconnexion (SpaceMouse) in der 3D-Vorschau und den 2D-Ansichten (Block 100, 112).

Gelesen wird das Gerät direkt über HID mit dem Paket `hidapi` (`import hid`). Das läuft parallel zu
3DxWare, das Gerät wird nicht exklusiv geöffnet. Ohne Paket oder Gerät bleibt die App unverändert, es gibt
nur eine Protokollzeile; ein später eingestecktes Gerät wird alle paar Sekunden gesucht.

Aufbau:
- `Maus3dLeser`: je Schnittstelle ein Lesethread, merkt nur den letzten Ausschlag (`stand`) und wann zuletzt
  die Achse Kippen vorn/hinten ausgelenkt war (`ausgelenkt`).
- `Maus3d`: präziser Timer im GUI-Thread (`RATE_HZ`) holt den Stand, unterdrückt Übersprechen (`DOMINANZ`),
  wendet Kennlinie (`KENNLINIE`, feine kleine Ausschläge) und Tiefpass (`GLAETTUNG_S`) an und bewegt mit der
  echten verstrichenen Zeit (Ausschlag = Geschwindigkeit). Lesen und Bewegen sind entkoppelt.
- `Maus3dVerteiler`: gibt die Bewegung an das Sichtfenster unter dem Mauszeiger, sonst an das zuletzt
  bewegte. NetzAnsicht (3D) dreht das Teil um die Bildschirmachsen, schiebt und zoomt; jede QGraphicsView wird
  über `gui_ansicht` geschoben und gezoomt. Taste 1 passt ein, Taste 2 setzt die Ansicht zurück.
- `RadSperre`: app-weiter Filter, der Mausrad-Ereignisse schluckt, solange die Kappe ausgelenkt ist.

Diagnose 3DxWare (Block 112): 3DxWare legt für unsere App ein Profil an
(%APPDATA%\\3Dconnexion\\3DxWare\\Cfg\\pythonw-KMJ.xml) und bildet darin die Achse HIDMultiAxis_Rx (Kippen
vorn/hinten) auf HIDMouse_Wheel ab, Totzone 0. Ohne Gegenmaßnahme zoomt Kippen deshalb über das Mausrad mit.
Wir lesen weiter roh über hidapi und sperren das Rad, solange diese Rohachse ausgelenkt ist, plus
`RAD_NACHHALTEN_S`. Sauberer wäre die Navigation Library von 3Dconnexion (AUFGABEN, „Offen für später“).

Achsen im Signal (Konvention des 3Dconnexion-SDK, normiert auf etwa −1 … 1):
tx nach rechts, ty nach oben (Kappe anheben), tz zum Nutzer hin (Kappe heranziehen),
rx um die x-Achse (oben zum Nutzer kippen positiv), ry um die Hochachse (gegen den Uhrzeigersinn drehen
positiv), rz um die z-Achse zum Nutzer (nach links kippen positiv, nach rechts negativ).
Was welche Achse bewirkt, steht in `ZUORDNUNG_3D` und `ZUORDNUNG_2D`.
"""

from __future__ import annotations

import logging
import math
import threading
import time
import weakref

from PySide6.QtCore import QEvent, QObject, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QApplication, QGraphicsView, QWidget

from . import gui_ansicht

log = logging.getLogger("werkzeugkontur")

HERSTELLER = (0x256F, 0x046D)        # 3Dconnexion, ältere Geräte unter Logitech
SKALA = 350.0                         # Rohwert bei vollem Ausschlag
TOTZONE = 0.08                        # Anteil des vollen Ausschlags, darunter null
EMPFINDLICHKEIT = 1.0
KENNLINIE = 1.6                       # Exponent: kleine Ausschläge fein, voller Ausschlag unverändert
GLAETTUNG_S = 0.04                    # Zeitkonstante des Tiefpasses, glättet Sprünge und lässt weich auslaufen
RATE_HZ = 120.0                       # Takt, mit dem die Oberfläche den Stand übernimmt und bewegt
VERALTET_S = 0.2                      # ohne neuen Report so lange: Ausschlag gilt als null
NEUVERSUCH_S = 3.0

# Rohdaten (HID: x rechts, y zum Nutzer, z nach unten) in die SDK-Konvention oben: (Quellindex, Vorzeichen).
# Falls eine Richtung am Gerät verkehrt herum wirkt, hier das Vorzeichen tauschen. HID Ry (Kippen links/rechts)
# landet in SDK rz, HID Rz (Drehen der Kappe) in SDK ry.
ACHSEN = ((0, 1), (2, -1), (1, 1), (3, 1), (5, -1), (4, 1))

# Übersprechen (Block 112): Achsen, deren Betrag unter diesem Anteil der am stärksten ausgelenkten Achse liegt,
# zählen nicht. Wer kippt, schiebt meist etwas mit; das soll nicht mitwirken.
DOMINANZ = 0.3

# Mausrad sperren (Block 112): 3DxWare macht aus Kippen vorn/hinten Mausrad-Ereignisse (siehe oben). Solange die
# Rohachse RAD_ACHSE_ROH (HID Rx, laut KMJ-Profil aufs Rad gelegt) betragsmäßig über RAD_SCHWELLE_ROH liegt und
# noch RAD_NACHHALTEN_S danach, schluckt `RadSperre` jedes Radereignis der App, solange sie im Vordergrund ist.
# Die Schwelle liegt weit unter der Totzone (0,08 × 350 = 28), aber über dem Restversatz einer ruhenden Kappe,
# damit das echte Rad nicht dauerhaft gesperrt bleibt. Hält die Sperre länger als RAD_MELDEN_S am Stück, steht
# einmal eine Zeile im Protokoll (Hinweis auf eine verstellte Kappe oder eine zu kleine Schwelle).
RAD_ACHSE_ROH = 3
RAD_SCHWELLE_ROH = 12
RAD_NACHHALTEN_S = 0.3
RAD_MELDEN_S = 3.0

# Zuordnung der Achsen (Block 112), Objektmodus: der Inhalt folgt der Kappe. Je Achse (Wirkung, Vorzeichen);
# stimmt eine Richtung am Gerät nicht, hier das Vorzeichen tauschen, für eine andere Belegung die Wirkung.
# Wirkungen: "x"/"y" schieben den Inhalt in Bildschirmpixeln (x nach rechts, y nach unten, SCHIEBEN_PX_S),
# "zoom" vergrößert (positiv heran; 3D in Stufen ZOOM_STUFEN_S, 2D um den Mauszeiger mit ZOOM_FAKTOR_S),
# "rx"/"ry"/"rz" drehen das Teil um Bildschirm-x, Bildschirm-hoch und die Blickachse (DREHUNG_GRAD_S, nur 3D),
# None: ohne Wirkung.
ZUORDNUNG_3D = {
    "tx": ("x", 1),         # Kappe nach rechts: Teil nach rechts
    "ty": ("y", -1),        # Kappe anheben: Teil nach oben
    "tz": ("zoom", 1),      # Kappe heranziehen: heranzoomen
    "rx": ("rx", 1),        # oben zum Nutzer kippen: die Oberseite des Teils kippt heran
    "ry": ("ry", 1),        # Kappe drehen: das Teil dreht mit (gegen den Uhrzeigersinn von oben gesehen)
    "rz": ("rz", 1),        # links/rechts kippen: das Teil rollt um die Blickachse mit
}
ZUORDNUNG_2D = {
    "tx": ("x", 1),         # Kappe nach rechts: Inhalt nach rechts
    "ty": ("zoom", 1),      # Kappe anheben: heranzoomen, drücken: wegzoomen (Annahme, am Gerät prüfen)
    "tz": ("y", 1),         # Kappe heranziehen: Inhalt nach unten (zum Nutzer), wegschieben: nach oben
    "rx": ("y", 1),         # oben zum Nutzer kippen: Inhalt nach unten, nach vorn kippen: nach oben (wie tz)
    "ry": None,             # Kappe drehen: ohne Wirkung
    "rz": ("x", -1),        # nach rechts kippen (rz negativ): Inhalt nach rechts (wie tx)
}
_NAMEN = ("tx", "ty", "tz", "rx", "ry", "rz")

# Geschwindigkeiten bei vollem Ausschlag
DREHUNG_GRAD_S = 180.0
SCHIEBEN_PX_S = 900.0
ZOOM_STUFEN_S = 5.0                   # 3D: Stufen der Kamera (je 15 %)
ZOOM_FAKTOR_S = 3.0                   # 2D: Vergrößerung je Sekunde


def _int16(lo: int, hi: int) -> int:
    v = lo | (hi << 8)
    return v - 0x10000 if v & 0x8000 else v


def _achsen(daten, start: int) -> list[int]:
    return [_int16(daten[start + 2 * i], daten[start + 2 * i + 1]) for i in range(3)]


def aufbereiten(roh, totzone: float = TOTZONE, empfindlichkeit: float = EMPFINDLICHKEIT,
                dominanz: float = DOMINANZ) -> tuple[float, ...]:
    """Sechs Rohwerte (HID-Reihenfolge tx, ty, tz, rx, ry, rz) in normierte SDK-Achsen mit Totzone.
    Achsen unter `dominanz` mal der stärksten Achse werden vorher null (Übersprechen). Oberhalb der Totzone
    beginnt der Wert wieder bei null, damit es keinen Sprung gibt."""
    normiert = [max(-1.5, min(1.5, roh[quelle] / SKALA)) for quelle, _ in ACHSEN]
    groesste = max(abs(v) for v in normiert)
    werte = []
    for v, (_quelle, vorzeichen) in zip(normiert, ACHSEN):
        # Nebenachsen laufen ab der Dominanzschwelle weich an (kein Sprung), die stärkste Achse bleibt unverändert
        betrag = max(0.0, abs(v) - dominanz * groesste) / (1 - dominanz) if dominanz < 1 else abs(v)
        if betrag <= totzone:
            werte.append(0.0)
            continue
        anteil = (betrag - totzone) / (1 - totzone)
        werte.append(math.copysign(anteil ** KENNLINIE, v) * vorzeichen * empfindlichkeit)
    return tuple(werte)


def glaetten(alt: tuple, neu: tuple, dt: float, zeitkonstante: float = GLAETTUNG_S) -> tuple[float, ...]:
    """Tiefpass erster Ordnung je Achse. Sehr kleine Reste werden null, damit die Bewegung endet."""
    a = 1.0 - math.exp(-dt / zeitkonstante) if zeitkonstante > 0 else 1.0
    werte = tuple(x + a * (y - x) for x, y in zip(alt, neu))
    return tuple(0.0 if abs(x) < 1e-3 else x for x in werte)


class Maus3dLeser(QObject):
    """Liest jede passende HID-Schnittstelle in einem eigenen Thread mit blockierendem Lesen und merkt nur den
    letzten Stand der Achsen. Die Oberfläche holt ihn im eigenen Takt ab (`stand`). So hängt der Bewegungstakt
    nicht an der Timer-Auflösung von Windows (Lesen mit kurzem Timeout wartet dort real ~16 ms) und nicht an
    der Report-Rate des Geräts (der Universal Receiver schickt tausende Reports pro Sekunde)."""

    taste = Signal(int, bool)                # Nummer ab 0, gedrückt
    verbunden = Signal(bool)                 # Gerät geöffnet bzw. getrennt

    def __init__(self, parent: QObject | None = None, hid_modul=None) -> None:
        super().__init__(parent)
        self._hid = hid_modul
        self._stopp = threading.Event()
        self._thread: threading.Thread | None = None
        self._roh = [0] * 6
        self._zeit = 0.0                     # time.monotonic() des letzten Achsen-Reports
        self._ausgelenkt_zeit = -math.inf    # time.monotonic() des letzten Reports mit ausgelenkter Rad-Achse
        self._sperre_seit = -math.inf        # Beginn der laufenden Phase mit Ausschlag
        self._sperre_gemeldet = False
        self._tasten = 0
        self._erster_report = True

    def starten(self) -> None:
        if self._thread is not None:
            return
        self._stopp.clear()
        self._thread = threading.Thread(target=self._laufen, name="3D-Maus", daemon=True)
        self._thread.start()

    def stoppen(self, timeout_s: float = 2.0) -> None:
        self._stopp.set()
        if self._thread is not None:
            self._thread.join(timeout_s)
            self._thread = None

    def laeuft(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def stand(self, jetzt: float | None = None) -> list[int]:
        """Letzter Rohstand (tx, ty, tz, rx, ry, rz); veraltet (Gerät schweigt) gilt als null."""
        jetzt = time.monotonic() if jetzt is None else jetzt
        if jetzt - self._zeit > VERALTET_S:
            return [0] * 6
        return list(self._roh)

    def ausgelenkt(self, jetzt: float | None = None) -> bool:
        """Ist die Rohachse RAD_ACHSE_ROH über RAD_SCHWELLE_ROH ausgelenkt oder war es vor höchstens
        RAD_NACHHALTEN_S?
        Ein Gerät, das schweigt, gilt nach der Nachhaltezeit als frei."""
        jetzt = time.monotonic() if jetzt is None else jetzt
        return jetzt - self._ausgelenkt_zeit <= RAD_NACHHALTEN_S

    # Threads

    def _suchen(self) -> list:
        geraete = []
        for info in self._hid.enumerate():
            if info.get("vendor_id") not in HERSTELLER:
                continue
            if info.get("usage_page") != 1 or info.get("usage") != 8:     # Multi-axis Controller
                continue
            h = self._hid.device()
            try:
                h.open_path(info["path"])
            except Exception:  # noqa: BLE001 - belegt oder ohne Rechte: nächste Schnittstelle
                continue
            geraete.append((h, info.get("product_string") or "3D-Maus"))
        return geraete

    def _laufen(self) -> None:
        gemeldet = False
        while not self._stopp.is_set():
            try:
                geraete = self._suchen()
            except Exception as e:  # noqa: BLE001
                log.info("3D-Maus: Suche fehlgeschlagen (%s)", e)
                geraete = []
            if not geraete:
                if not gemeldet:
                    log.info("3D-Maus: kein Gerät gefunden, neuer Versuch alle %.0f s", NEUVERSUCH_S)
                    gemeldet = True
                self._stopp.wait(NEUVERSUCH_S)
                continue
            gemeldet = False
            log.info("3D-Maus: %s geöffnet (%d Schnittstellen)", geraete[0][1], len(geraete))
            self.verbunden.emit(True)
            fehler = threading.Event()
            leser = [threading.Thread(target=self._lesen_eine, args=(h, fehler), name=f"3D-Maus {i}", daemon=True)
                     for i, (h, _) in enumerate(geraete)]
            for t in leser:
                t.start()
            while not self._stopp.is_set() and not fehler.is_set():
                self._stopp.wait(0.2)
            fehler.set()                         # die anderen Leser beenden sich beim nächsten Timeout
            for t in leser:
                t.join(1.0)
            for h, _ in geraete:
                try:
                    h.close()
                except Exception:  # noqa: BLE001
                    pass
            self._roh = [0] * 6
            self.verbunden.emit(False)
            if not self._stopp.is_set():
                self._stopp.wait(NEUVERSUCH_S)

    def _lesen_eine(self, h, fehler: threading.Event) -> None:
        """Blockierend lesen (Timeout nur, um Stopp zu bemerken). Jeder Report überschreibt den Stand."""
        while not self._stopp.is_set() and not fehler.is_set():
            try:
                daten = h.read(64, 100)
            except Exception as e:  # noqa: BLE001 - abgezogen o. Ä.
                log.info("3D-Maus: Lesen abgebrochen (%s)", e)
                fehler.set()
                return
            if daten:
                self.report(daten)

    def report(self, daten) -> None:
        """Einen HID-Report auswerten (auch für Tests). ID 1 mit 12 Byte: alle sechs Achsen; ID 1 mit 6 Byte:
        Verschiebung, ID 2: Drehung (ältere Geräte); ID 3: Tasten als Bitfeld."""
        daten = list(daten)
        if not daten:
            return
        if self._erster_report:
            self._erster_report = False
            log.info("3D-Maus: erste Daten empfangen (Report %d)", daten[0])
        kennung = daten[0]
        if kennung == 1 and len(daten) >= 13:
            self._roh = _achsen(daten, 1) + _achsen(daten, 7)
            self._zeit = time.monotonic()
        elif kennung == 1 and len(daten) >= 7:
            self._roh = _achsen(daten, 1) + self._roh[3:6]
            self._zeit = time.monotonic()
        elif kennung == 2 and len(daten) >= 7:
            self._roh = self._roh[0:3] + _achsen(daten, 1)
            self._zeit = time.monotonic()
        if kennung in (1, 2) and abs(self._roh[RAD_ACHSE_ROH]) > RAD_SCHWELLE_ROH:
            if self._zeit - self._ausgelenkt_zeit > RAD_NACHHALTEN_S:      # neue Phase
                self._sperre_seit, self._sperre_gemeldet = self._zeit, False
            self._ausgelenkt_zeit = self._zeit
            if not self._sperre_gemeldet and self._zeit - self._sperre_seit > RAD_MELDEN_S:
                self._sperre_gemeldet = True
                log.info("3D-Maus: Mausrad seit %.0f s gesperrt (Kippen vorn/hinten roh %d)", RAD_MELDEN_S,
                         self._roh[RAD_ACHSE_ROH])
        if kennung == 3:
            bits = 0
            for i, b in enumerate(daten[1:5]):
                bits |= b << (8 * i)
            geaendert = bits ^ self._tasten
            self._tasten = bits
            for nr in range(32):
                if geaendert >> nr & 1:
                    self.taste.emit(nr, bool(bits >> nr & 1))


class Maus3dVerteiler(QObject):
    """Wendet Bewegungen und Tasten der 3D-Maus auf das passende Sichtfenster an."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._zuletzt: weakref.ref | None = None
        self.nur_aktiv = True        # nur bewegen, wenn die App im Vordergrund ist (Raw-HID kennt keinen Fokus)

    @staticmethod
    def _passend(w: QWidget | None) -> QWidget | None:
        from .gui_vorschau3d import NetzAnsicht
        while w is not None:
            if isinstance(w, (NetzAnsicht, QGraphicsView)):
                return w
            w = w.parentWidget()
        return None

    def ziel(self) -> QWidget | None:
        """Widget unter dem Mauszeiger (Elternkette hoch), sonst das zuletzt bewegte, solange es sichtbar ist."""
        w = self._passend(QApplication.widgetAt(QCursor.pos()))
        if w is None and self._zuletzt is not None:
            w = self._zuletzt()
            try:
                if w is not None and not w.isVisible():
                    w = None
            except RuntimeError:          # C++-Objekt schon gelöscht
                w = None
        if w is not None:
            self._zuletzt = weakref.ref(w)
        return w

    def merken(self, w: QWidget) -> None:
        self._zuletzt = weakref.ref(w)

    def _aktiv(self) -> bool:
        return not self.nur_aktiv or QGuiApplication.applicationState() == Qt.ApplicationActive

    def bewegen(self, achsen: tuple, dt: float) -> None:
        if not self._aktiv():
            return
        w = self.ziel()
        if w is not None:
            anwenden(w, achsen, dt)

    def taste(self, nr: int, gedrueckt: bool) -> None:
        if not gedrueckt or nr > 1 or not self._aktiv():
            return
        w = self.ziel()
        if w is not None:
            einpassen(w, zuruecksetzen=nr == 1)


def _wirkungen(achsen: tuple, zuordnung: dict) -> dict[str, float]:
    """Achswerte nach der Zuordnung zu Wirkungen aufsummiert, z. B. {"x": …, "y": …, "zoom": …}."""
    summe: dict[str, float] = {}
    for name, wert in zip(_NAMEN, achsen):
        eintrag = zuordnung.get(name)
        if eintrag is None or not wert:
            continue
        wirkung, vorzeichen = eintrag
        summe[wirkung] = summe.get(wirkung, 0.0) + vorzeichen * wert
    return summe


def anwenden(w: QWidget, achsen: tuple, dt: float) -> None:
    """Bewegung (SDK-Achsen, normiert) für den Zeitschritt `dt` auf ein Sichtfenster anwenden, nach
    ZUORDNUNG_3D bzw. ZUORDNUNG_2D (Objektmodus: der Inhalt folgt der Kappe)."""
    from .gui_vorschau3d import NetzAnsicht
    if isinstance(w, NetzAnsicht):
        e = _wirkungen(achsen, ZUORDNUNG_3D)
        drehung = DREHUNG_GRAD_S * dt
        w.maus3d(e.get("rx", 0.0) * drehung, e.get("ry", 0.0) * drehung, e.get("rz", 0.0) * drehung,
                 e.get("x", 0.0) * SCHIEBEN_PX_S * dt, e.get("y", 0.0) * SCHIEBEN_PX_S * dt,
                 e.get("zoom", 0.0) * ZOOM_STUFEN_S * dt)
    elif isinstance(w, QGraphicsView):
        e = _wirkungen(achsen, ZUORDNUNG_2D)
        dx, dy = e.get("x", 0.0) * SCHIEBEN_PX_S * dt, e.get("y", 0.0) * SCHIEBEN_PX_S * dt
        if dx or dy:
            gui_ansicht.schieben(w, dx, dy)
        zoom = e.get("zoom", 0.0)
        if zoom:
            anker = None
            unter = w.viewport().mapFromGlobal(QCursor.pos())
            if w.viewport().rect().contains(unter):
                anker = QPointF(unter)
            gui_ansicht.zoomen(w, ZOOM_FAKTOR_S ** (zoom * dt), anker)


def einpassen(w: QWidget, zuruecksetzen: bool = False) -> None:
    from .gui_vorschau3d import NetzAnsicht
    if isinstance(w, NetzAnsicht):
        if zuruecksetzen:
            w.ansicht_zuruecksetzen()
        else:
            w.einpassen()
    elif isinstance(w, QGraphicsView):
        gui_ansicht.einpassen(w)


class RadSperre(QObject):
    """App-weiter Filter (Block 112): schluckt jedes Mausrad-Ereignis, solange der Leser eine ausgelenkte Achse
    meldet. Liegt an der Anwendung und sieht so auch die Radereignisse, die `gui_rad.RadFilter` per sendEvent an
    einen Scrollbereich weiterreicht, egal in welcher Reihenfolge die Filter installiert wurden."""

    def __init__(self, leser: Maus3dLeser, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._leser = leser
        self.nur_aktiv = True        # nur sperren, wenn die App im Vordergrund ist (Raw-HID kennt keinen Fokus)

    def eventFilter(self, _watched, event) -> bool:  # noqa: N802
        if event.type() != QEvent.Wheel:
            return False
        if self.nur_aktiv and QGuiApplication.applicationState() != Qt.ApplicationActive:
            return False
        return self._leser.ausgelenkt()


class Maus3d(QObject):
    """Leser und Verteiler zusammen, so wie `einrichten` sie anlegt."""

    def __init__(self, hid_modul, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.leser = Maus3dLeser(self, hid_modul)
        self.verteiler = Maus3dVerteiler(self)
        self.leser.taste.connect(self.verteiler.taste)
        self.leser.verbunden.connect(self._verbunden)
        self.rad_sperre: RadSperre | None = None          # legt `einrichten` an der Anwendung an
        self._glatt = (0.0,) * 6
        self._letzt = time.perf_counter()
        self.takt = QTimer(self)
        self.takt.setTimerType(Qt.PreciseTimer)
        self.takt.setInterval(round(1000 / RATE_HZ))
        self.takt.timeout.connect(self.schritt)

    def _verbunden(self, an: bool) -> None:
        self._glatt = (0.0,) * 6
        self._letzt = time.perf_counter()
        if an:
            self.takt.start()
        else:
            self.takt.stop()

    def schritt(self, dt: float | None = None) -> None:
        """Ein Takt: Stand holen, Kennlinie, Tiefpass, mit der echten verstrichenen Zeit bewegen."""
        jetzt = time.perf_counter()
        if dt is None:
            dt = min(jetzt - self._letzt, 0.05)
        self._letzt = jetzt
        self._glatt = glaetten(self._glatt, aufbereiten(self.leser.stand()), dt)
        if any(self._glatt):
            self.verteiler.bewegen(self._glatt, dt)

    def stoppen(self) -> None:
        self.takt.stop()
        self.leser.stoppen()


def _hid_laden():
    try:
        import hid
    except ImportError:
        return None
    if not hasattr(hid, "device") or not hasattr(hid, "enumerate"):     # anderes Paket gleichen Namens
        return None
    return hid


def einrichten(app: QApplication | None = None) -> Maus3d | None:
    """3D-Maus einschalten, falls `hidapi` da ist. Stoppt beim Beenden der App von selbst."""
    hid = _hid_laden()
    if hid is None:
        log.info("3D-Maus: Paket hidapi nicht installiert, ohne 3D-Maus")
        return None
    app = app or QApplication.instance()
    maus = Maus3d(hid, app)
    if app is not None:
        app.aboutToQuit.connect(maus.stoppen)
        maus.rad_sperre = RadSperre(maus.leser, maus)       # Kippen soll nicht über das Rad zoomen
        app.installEventFilter(maus.rad_sperre)
    maus.leser.starten()
    return maus
