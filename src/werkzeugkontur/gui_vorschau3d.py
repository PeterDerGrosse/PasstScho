# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Vorschau des Einsatzes (Lastenheft der Suite S32).

Drei Teile:

* `VorschauSteuerung` (ohne GL): entprellt Änderungen (ENTPRELLEN_MS), rechnet im Hintergrund-Thread und hält das
  jüngste Ergebnis. Es läuft höchstens eine Rechnung; kommen währenddessen Änderungen, wird danach
  einmal mit dem neuesten Stand gerechnet. Ergebnisse älterer Stände werden verworfen (Generationszähler).
  Gerechnet wird nur, solange die Vorschau sichtbar ist. Blieb die letzte Rechnung unter SCHNELL_S (`schnell`),
  schiebt eine weitere Änderung den Timer nicht mehr hinaus: Die Vorschau folgt dann auch beim Ziehen, höchstens
  alle ENTPRELLEN_MS ein neuer Stand.
* `NetzAnsicht` (QOpenGLWidget): zeichnet das Netz flach schattiert mit zwei Lichtern, Orbit-Kamera aus
  `netz3d`, Einblendung mit QPainter.
* `VorschauFeld`: Kopfzeile, Ansicht und Steuerung zusammen; so baut `gui_einsatz` die Vorschau ein.

Gerechnet wird in einem eigenen Prozess (`_vorschau_rechnen`), der Rechen-Thread wartet nur darauf.
OpenCascade gibt während seiner Aufrufe die GIL nicht frei; im selben Prozess fror die Oberfläche bei großen
Konturen deshalb ein, obwohl im Thread gerechnet wurde. build123d wird erst im Rechenprozess geladen.

Seit Block 84 rechnet der Prozess mit dem Netzkern (`netzkern.vorschau_netz_manifold`); build123d liefert dort nur
noch die Bins, je Größe einmal tesselliert. Scheitert der Netzkern, kommt dieser Stand aus dem B-Rep
(`einsatz.vorschau_netz`), und die Einblendung sagt es (`VorschauErgebnis.rueckfall`).
Ohne GL-Kontext (z. B. Qt-Plattform „offscreen“) wird nichts gezeichnet; Netz, Einblendung und Zustand
stehen trotzdem in den Objekten und sind prüfbar.
"""

from __future__ import annotations

import copy
import json
import time
import weakref
import multiprocessing
import threading
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import shiboken6
from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QMatrix4x4, QPainter, QPen, QPolygonF, QVector3D
from PySide6.QtOpenGL import QOpenGLBuffer, QOpenGLShader, QOpenGLShaderProgram, QOpenGLVertexArrayObject
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import sprache
from .einsatzmodell import GRUPPEN_SCHLUESSEL, Einsatz
from .netz3d import ROT, Kamera, Netz, beschriftung
from .anzeigetexte import saetze
from .sprache import tx
from .stil import farbe

ENTPRELLEN_MS = 100              # so lange nach der letzten Änderung wird gewartet, bevor gerechnet wird
SCHNELL_S = 0.05                 # schnellere Rechnungen: die Vorschau folgt auch beim Ziehen
BODEN_FLACH = "#9fd3c7"          # Farbe der flachsten Böden (S39) …
BODEN_TIEF = "#2b5c9e"           # … und der tiefsten
ZWEITFARBE = "#e8892b"           # Körper in der zweiten Farbe (S27, S27b)

# OpenGL-Konstanten (PySide6 bringt keine mit)
GL_FLOAT = 0x1406
GL_TRIANGLES = 0x0004
GL_DEPTH_TEST = 0x0B71
GL_CULL_FACE = 0x0B44
GL_LEQUAL = 0x0203
GL_COLOR_BUFFER_BIT = 0x4000
GL_DEPTH_BUFFER_BIT = 0x0100


# Rechnen im Hintergrund

@dataclass
class VorschauErgebnis:
    generation: int
    netz: Netz
    beschriftung: str
    warnungen: list[str] = field(default_factory=list)
    dauer_s: float = 0.0             # Rechnung im Thread
    latenz_s: float = 0.0            # letzte Änderung bis Ergebnis in der Oberfläche
    oben_mm: float | None = None     # Oberkante des Bins: Böden darunter werden nach Tiefe gefärbt (S39)
    rueckfall: str | None = None     # Netzkern gescheitert, dieser Stand kommt aus dem B-Rep (Grund)


_prozess: ProcessPoolExecutor | None = None
_prozess_sperre = threading.Lock()


def _im_prozess(einsatz: Einsatz, eintraege: dict, sprache_code: str | None = None):
    """Netzkern; scheitert er, das B-Rep für diesen Stand (build123d erst hier, im Rechenprozess). `sprache_code`: Sprache
    der Oberfläche für die Warnungen; der Rechenprozess kennt sie sonst nicht (Block 123, nicht über die Umgebung)."""
    if sprache_code:
        sprache.setzen(sprache_code)
    from .netzkern import vorschau_netz_manifold
    try:
        return vorschau_netz_manifold(einsatz, eintraege)
    except Exception as fehler:                      # noqa: BLE001 – dann eben der langsame Weg
        from .einsatz import vorschau_netz
        v = vorschau_netz(einsatz, eintraege)
        v.rueckfall = str(fehler) or type(fehler).__name__
        v.warnungen.insert(0, tx("vorschau3d.rueckfall", fehler=v.rueckfall))
        return v


def _vorschau_rechnen(einsatz: Einsatz, eintraege: dict):
    """Läuft im Rechen-Thread: gibt die Rechnung an den Rechenprozess und wartet (ohne die GIL zu halten).
    Der Prozess bleibt bestehen, damit build123d nur einmal lädt und der Bin-Zwischenspeicher hält."""
    global _prozess
    with _prozess_sperre:
        if _prozess is None:
            _prozess = ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn"))
        pool = _prozess
    try:
        return pool.submit(_im_prozess, einsatz, eintraege, sprache.aktiv()).result()
    except BrokenProcessPool:
        with _prozess_sperre:
            if _prozess is pool:
                _prozess = None
        raise RuntimeError(tx("vorschau3d.prozess_abgestuerzt"))


def rechenprozess_beenden() -> None:
    """Beim Schließen: den Rechenprozess hart beenden, eine laufende Rechnung wird nicht abgewartet."""
    global _prozess
    with _prozess_sperre:
        pool, _prozess = _prozess, None
    if pool is None:
        return
    for prozess in list(getattr(pool, "_processes", {}).values()):
        prozess.terminate()
    pool.shutdown(wait=False, cancel_futures=True)


def _geometrie_stand(einsatz: Einsatz, eintraege: dict) -> tuple[str, dict]:
    """Was die Form des Körpers bestimmt: Einsatz ohne Name und Kennung, dazu die benutzten Einträge."""
    daten = einsatz.nach_json()
    # Tags (Block 104) und Gruppen (Block 141) ändern die Geometrie nicht
    for schluessel in ("name", "kennung", "tags", *GRUPPEN_SCHLUESSEL):
        daten.pop(schluessel, None)
    # globale Einstellung, nicht in der Datei (Block 93): Umschalten muss die Vorschau neu rechnen (Block 93a)
    daten["boden_farbig"], daten["farbschicht_mm"] = einsatz.boden_farbig, einsatz.farbschicht_mm
    daten["boden_einlage"], daten["einlage_spiel_mm"] = einsatz.boden_einlage, einsatz.einlage_spiel_mm   # Block 131
    for w in daten.get("werkzeuge", []):
        w.pop("stand", None)                         # steckt im wirksamen Eintrag (Block 109)
    from .einsatzmodell import wirksame_eintraege
    benutzt = wirksame_eintraege(einsatz, eintraege)
    return json.dumps(daten, sort_keys=True, default=str), benutzt


def _linie(e) -> tuple | None:
    """Was von der Linienebene den Körper bestimmt (Block 144): Kontur und Einzug; None ohne Linie."""
    linie = getattr(e, "linie", None)
    return None if linie is None else (linie.kontur, float(linie.einzug_enthalten_mm))


def _gleiche_eintraege(a: dict, b: dict) -> bool:
    if a.keys() != b.keys():
        return False
    try:
        return all((e.aussen, e.innen, e.hoehe_mm, e.offset_enthalten_mm, _linie(e)) ==
                   (b[k].aussen, b[k].innen, b[k].hoehe_mm, b[k].offset_enthalten_mm, _linie(b[k]))
                   for k, e in a.items())
    except (AttributeError, ValueError):          # z. B. Arrays in einer Kontur: lieber neu rechnen
        return False


class _Bote(QObject):
    """Bringt Ergebnisse aus dem Rechen-Thread in den GUI-Thread. Lebt bis zum Programmende: Ein Signal auf
    ein Objekt, das der GUI-Thread gerade zerstört, wäre ein Absturz; deshalb sendet der Thread nur hierauf,
    und erst im GUI-Thread wird die Steuerung über eine schwache Referenz gesucht."""

    angekommen = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.angekommen.connect(self._weiter, Qt.QueuedConnection)

    @staticmethod
    def _weiter(paket) -> None:
        ziel, inhalt = paket
        steuerung = ziel()
        if steuerung is not None and shiboken6.isValid(steuerung):
            steuerung._angekommen(inhalt)


_BOTE: _Bote | None = None


def _bote() -> _Bote:
    """Im GUI-Thread anlegen (beim ersten Start einer Rechnung), damit er dort lebt."""
    global _BOTE
    if _BOTE is None:
        _BOTE = _Bote()
    return _BOTE


class VorschauSteuerung(QObject):
    """Entprellen, Rechnen im Hintergrund, neuestes Ergebnis. Ohne GL, deshalb auch offscreen prüfbar.

    `rechnen(einsatz, eintraege)` läuft im Thread und liefert ein Objekt mit `netz`, `schale` und
    `warnungen` (Standard: `einsatz.vorschau_netz`). `ist_sichtbar()` entscheidet beim Start einer
    Rechnung, ob überhaupt gerechnet wird.
    """

    netz_da = Signal()                 # neues Ergebnis angenommen
    zustand_geaendert = Signal()

    def __init__(self, rechnen: Callable[[Einsatz, dict], object] | None = None,
                 ist_sichtbar: Callable[[], bool] = lambda: True, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.rechnen = rechnen or _vorschau_rechnen
        self.ist_sichtbar = ist_sichtbar
        self.ergebnis: VorschauErgebnis | None = None
        self.fehler: str | None = None
        self.rechnungen = 0                # gestartete Rechnungen
        self.verworfen = 0                 # Ergebnisse, die bei Ankunft schon veraltet waren
        self._generation = 0               # Stand der jüngsten Änderung
        self._gestartet = 0                # Generation der zuletzt gestarteten Rechnung
        self._laeuft: int | None = None    # Generation der laufenden Rechnung
        self._auftrag: tuple[Einsatz, dict] | None = None
        self._stand: tuple[str, dict] | None = None
        self._zeit_aenderung = 0.0
        self._beendet = False
        self._executor: ThreadPoolExecutor | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._starten)
        self.verzoegerung_ms = ENTPRELLEN_MS

    @property
    def rechnet(self) -> bool:
        """Läuft eine Rechnung oder wartet eine Änderung darauf?"""
        return self._laeuft is not None or self._gestartet < self._generation

    @property
    def veraltet(self) -> bool:
        return self._gestartet < self._generation

    @property
    def schnell(self) -> bool:
        """Blieb die letzte Rechnung unter SCHNELL_S? Dann folgt die Vorschau auch beim Ziehen."""
        return self.ergebnis is not None and self.ergebnis.dauer_s < SCHNELL_S

    def anstossen(self, einsatz: Einsatz, eintraege: dict) -> bool:
        """Neuen Stand melden. Gerechnet wird nach der Entprellzeit; gleiche Geometrie wird nicht neu gerechnet."""
        if self._beendet:
            return False
        stand = _geometrie_stand(einsatz, eintraege)
        if self._stand is not None and stand[0] == self._stand[0] and _gleiche_eintraege(stand[1], self._stand[1]):
            return False
        # Schnappschuss im GUI-Thread: der Rechen-Thread liest nie den lebenden Einsatz oder die Bibliothek
        benutzt = copy.deepcopy(stand[1])
        self._stand = (stand[0], benutzt)
        self._auftrag = (Einsatz.aus_json(einsatz.nach_json()), benutzt)
        self._generation += 1
        self._zeit_aenderung = time.perf_counter()
        if not (self.schnell and self._timer.isActive()):
            self._timer.start(self.verzoegerung_ms)      # langsam: entprellen; schnell: gedrosselt mitlaufen
        self.zustand_geaendert.emit()
        return True

    def nachholen(self) -> None:
        """Beim Einblenden: einen veralteten Stand sofort rechnen."""
        if self.veraltet and not self._timer.isActive():
            self._timer.start(0)

    def beenden(self) -> None:
        """Timer stoppen, keine Ergebnisse mehr annehmen. Eine laufende Rechnung endet von selbst."""
        self._beendet = True
        self._timer.stop()
        if self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)
            self._executor = None

    def warten(self, timeout_s: float = 60.0) -> bool:
        """Für Tests und Skripte: Ereignisse verarbeiten, bis nichts mehr rechnet."""
        from PySide6.QtWidgets import QApplication
        ende = time.perf_counter() + timeout_s
        while self.rechnet and time.perf_counter() < ende:
            QApplication.processEvents()
            time.sleep(0.005)
        return not self.rechnet

    def _starten(self) -> None:
        if self._beendet or self._auftrag is None or not self.veraltet:
            return
        if not self.ist_sichtbar():
            return                                    # bleibt veraltet; `nachholen` beim Einblenden
        if self._laeuft is not None:
            return                                    # nach dem Ende der laufenden Rechnung
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vorschau3d")
        gen = self._generation
        einsatz, eintraege = self._auftrag
        self._gestartet = self._laeuft = gen
        self.rechnungen += 1
        # der Thread bekommt nur die Rechnung, den Boten und eine schwache Referenz, nie die Steuerung selbst
        self._executor.submit(_im_thread, self.rechnen, _bote(), weakref.ref(self), gen, einsatz, eintraege)
        self.zustand_geaendert.emit()

    def _angekommen(self, paket) -> None:
        gen, daten, fehler, dauer = paket
        self._laeuft = None
        if self._beendet:
            return
        if gen != self._generation:
            self.verworfen += 1
        elif fehler is not None:
            self.fehler = fehler
        else:
            self.fehler = None
            self.ergebnis = VorschauErgebnis(gen, daten.netz, beschriftung(daten.schale), list(daten.warnungen),
                                             dauer, time.perf_counter() - self._zeit_aenderung,
                                             getattr(daten.schale, "oberkante_mm", None),
                                             getattr(daten, "rueckfall", None))
            self.netz_da.emit()
        if self.veraltet and not self._timer.isActive():
            self._starten()                           # Entprellzeit ist schon vorbei
        self.zustand_geaendert.emit()


def _im_thread(rechnen, bote: _Bote, ziel, gen: int, einsatz: Einsatz, eintraege: dict) -> None:
    start = time.perf_counter()
    try:
        daten, fehler = rechnen(einsatz, eintraege), None
    except Exception as e:                           # noqa: BLE001 – Geometriekern meldet vieles
        daten, fehler = None, str(e) or type(e).__name__
    bote.angekommen.emit((ziel, (gen, daten, fehler, time.perf_counter() - start)))


# Zeichnen

_SHADER_ECKEN = """
{kopf}
{ein} vec3 lage;
{ein} vec3 normale;
{ein} float stufe;
uniform mat4 mvp;
{aus} vec3 n;
{aus} float s;
void main() {{
    n = normale;
    s = stufe;
    gl_Position = mvp * vec4(lage, 1.0);
}}
"""

_SHADER_FLAECHEN = """
{kopf}
{ein} vec3 n;
{ein} float s;
uniform vec3 licht1;
uniform vec3 licht2;
uniform vec3 grundfarbe;
uniform vec3 boden_flach;
uniform vec3 boden_tief;
uniform vec3 zweitfarbe;
uniform vec3 fehlerfarbe;
{ziel}
void main() {{
    vec3 nn = normalize(n);
    // beidseitig: die Windungsrichtung umgedrehter Flächen ist nicht verlässlich
    float hell = 0.28 + 0.62 * abs(dot(nn, licht1)) + 0.22 * abs(dot(nn, licht2));
    // Böden unter der Oberkante nach Tiefe gefärbt (s > 0), alles andere in der Grundfarbe
    vec3 boden = mix(boden_flach, boden_tief, clamp(s, 0.0, 1.0));
    vec3 f = mix(grundfarbe, boden, step(0.001, s));
    // Körper der zweiten Farbe (S27): s = -1
    f = mix(f, zweitfarbe, step(s, -0.5));
    // fehlerhafte Taschen (Block 102): s = -2, rot wie in der Draufsicht
    f = mix(f, fehlerfarbe, step(s, -1.5));
    {farbe} = vec4(f * min(hell, 1.15), 1.0);
}}
"""

_GLSL = {
    "330": dict(ecken=dict(kopf="#version 330 core", ein="in", aus="out"),
                flaechen=dict(kopf="#version 330 core", ein="in", ziel="out vec4 fragfarbe;", farbe="fragfarbe")),
    "120": dict(ecken=dict(kopf="#version 120", ein="attribute", aus="varying"),
                flaechen=dict(kopf="#version 120", ein="varying", ziel="", farbe="gl_FragColor")),
}


def _matrix(m: np.ndarray) -> QMatrix4x4:
    return QMatrix4x4(*[float(x) for x in np.asarray(m).reshape(16)])      # zeilenweise


def _vektor(v) -> QVector3D:
    return QVector3D(float(v[0]), float(v[1]), float(v[2]))


def _gleiche_bereiche(a: list[tuple], b: list[tuple]) -> bool:
    if len(a) != len(b):
        return False
    return all(np.shape(u1) == np.shape(u2) and np.allclose(u1, u2) and (r1, z01, z11) == (r2, z02, z12)
               for (u1, r1, z01, z11), (u2, r2, z02, z12) in zip(a, b))


def _rgb(f: QColor) -> QVector3D:
    return QVector3D(f.redF(), f.greenF(), f.blueF())


class NetzAnsicht(QOpenGLWidget):
    """Netz flach schattiert. Linke Maus dreht, Rad zoomt, rechte oder mittlere Maus verschiebt,
    Doppelklick setzt die Ansicht zurück. Ein Klick ohne Ziehen meldet den getroffenen Punkt des Netzes
    (`angeklickt`): so wählt die Einsatz-Ansicht die Kante einer Öffnung (S24)."""

    KLICK_PX = 4.0                     # weniger Mausweg gilt als Klick

    angeklickt = Signal(float, float, float, bool)      # Punkt im Netz in mm, Strg gedrückt
    rechtsklick = Signal(object)                        # Rechtsklick ohne Ziehen (S88): Treffer (x, y, z) oder None

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(220, 180)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setAccessibleName(tx("vorschau3d.zugang"))
        self.kamera = Kamera()
        self.netz: Netz | None = None
        self.titel = ""                    # Einblendung oben links (Größe, Außenmaß, Höhe)
        self.zustand = ""                  # oben rechts: „rechnet …“ oder leer
        self.meldung = ""                  # unten: Fehler oder Warnungen
        self.meldung_fehler = False
        self.gl_fehler: str | None = None
        self._daten: np.ndarray | None = None
        self._anzahl = 0
        self._hochladen = False
        self._programm: QOpenGLShaderProgram | None = None
        self._vao: QOpenGLVertexArrayObject | None = None
        self._vbo: QOpenGLBuffer | None = None
        self._maus: QPointF | None = None
        self._druck: QPointF | None = None             # Stelle des Drückens, für den Klick ohne Ziehen
        self._rechts_druck: QPointF | None = None       # dasselbe für die rechte Maus (Menü ohne Ziehen, S88)
        self.markierungen: list[np.ndarray] = []     # hervorgehobene Kanten (N, 3) in mm, über dem Netz gezeichnet
        self.rote_bereiche: list[tuple] = []          # fehlerhafte Taschen (Block 102), siehe `rot_setzen`
        self._oben_mm: float | None = None

    # Daten

    def markierungen_setzen(self, linien: list[np.ndarray]) -> None:
        """Geschlossene Linienzüge (je (N, 3) in mm) hervorheben, etwa die Kanten gewählter Öffnungen."""
        self.markierungen = [np.asarray(l, dtype=float) for l in linien]
        self.update()

    def rot_setzen(self, bereiche: list[tuple]) -> None:
        """Fehlerhafte Taschen rot zeigen wie in der Draufsicht (Block 102): je Bereich (Umriss (K, 2) in mm, Rand
        in mm, z von, z bis), siehe `Netz.in_bereichen`. Gilt auch für später ankommende Netze."""
        if _gleiche_bereiche(bereiche, self.rote_bereiche):
            return
        self.rote_bereiche = [(np.asarray(u, dtype=float), float(r), float(z0), float(z1))
                              for u, r, z0, z1 in bereiche]
        if self.netz is not None:
            self._daten_bauen()
            self.update()

    def _daten_bauen(self) -> None:
        daten = self.netz.flach_mit_stufen(self._oben_mm)
        if self.rote_bereiche:
            rot = self.netz.in_bereichen(self.rote_bereiche)
            daten[np.repeat(rot, 3), 6] = ROT
        self._daten = daten
        self._anzahl = len(daten)
        self._hochladen = True

    def netz_setzen(self, netz: Netz, titel: str, oben_mm: float | None = None) -> None:
        """Neues Netz zeigen. Die Kamera bleibt, außer beim ersten Netz oder wenn sich der Bin in der Größe ändert.
        Mit `oben_mm` sind die Böden nach ihrer Tiefe gefärbt."""
        vorher = self.netz
        self.netz = netz
        self.titel = titel
        kleinste, groesste = netz.rahmen()
        if vorher is None or not np.allclose(np.subtract(*vorher.rahmen()[::-1]), groesste - kleinste, atol=0.5):
            self.kamera.einpassen(kleinste, groesste)
        self._oben_mm = oben_mm
        self._daten_bauen()
        self.update()

    def zustand_setzen(self, zustand: str, meldung: str = "", fehler: bool = False) -> None:
        self.zustand, self.meldung, self.meldung_fehler = zustand, meldung, fehler
        self.update()

    def ansicht_zuruecksetzen(self) -> None:
        if self.netz is not None:
            self.kamera.zuruecksetzen(*self.netz.rahmen())
        else:
            self.kamera = Kamera(seitenverhaeltnis=self.kamera.seitenverhaeltnis)
        self.update()

    def einpassen(self) -> None:
        """Netz ganz zeigen, Blickwinkel bleiben (Taste 1 der 3D-Maus)."""
        if self.netz is not None:
            self.kamera.einpassen(*self.netz.rahmen())
            self.update()

    def maus3d(self, rx_grad: float, ry_grad: float, rz_grad: float, dx_px: float, dy_px: float,
               zoom_stufen: float) -> None:
        """Ein Schritt der 3D-Maus (Block 100, 112): das Teil um die Bildschirmachsen drehen (Grad, rx um
        Bildschirm-x, ry um die Hochachse, rz um die Blickachse), verschieben in Pixeln (y nach unten), zoomen in
        Stufen (positiv heran)."""
        if rx_grad or ry_grad or rz_grad:
            self.kamera.drehen_bild(rx_grad, ry_grad, rz_grad)
        if dx_px or dy_px:
            self.kamera.verschieben(dx_px, dy_px, self.height())
        if zoom_stufen:
            self.kamera.zoomen(zoom_stufen)
        self.update()

    # Maus

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self._maus = event.position()
        self._druck = event.position() if event.button() == Qt.LeftButton else None
        self._rechts_druck = event.position() if event.button() == Qt.RightButton else None
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._maus is None:
            return
        d = event.position() - self._maus
        self._maus = event.position()
        if self._rechts_druck is not None:
            weg = event.position() - self._rechts_druck
            if abs(weg.x()) + abs(weg.y()) > self.KLICK_PX:
                self._rechts_druck = None           # gezogen: kein Menü mehr, auch wenn die Maus zurückkehrt
        knoepfe = event.buttons()
        if knoepfe & Qt.LeftButton:
            self.kamera.drehen(-d.x() * 0.4, d.y() * 0.4)
        elif knoepfe & (Qt.RightButton | Qt.MiddleButton):
            self.kamera.verschieben(d.x(), d.y(), self.height())
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._maus = None
        if event.button() == Qt.RightButton:
            # Rechtsklick ohne Ziehen öffnet das Menü (S88); mit Ziehen hat die rechte Maus verschoben
            rechts, self._rechts_druck = self._rechts_druck, None
            if rechts is not None:
                weg = event.position() - rechts
                if abs(weg.x()) + abs(weg.y()) <= self.KLICK_PX:
                    self.rechtsklick.emit(self.treffer(event.position().x(), event.position().y()))
            return
        druck, self._druck = self._druck, None
        if druck is None or event.button() != Qt.LeftButton:
            return
        weg = event.position() - druck
        if abs(weg.x()) + abs(weg.y()) <= self.KLICK_PX:
            self.klicken(event.position().x(), event.position().y(),
                         bool(event.modifiers() & Qt.ControlModifier))

    def treffer(self, x_px: float, y_px: float) -> tuple[float, float, float] | None:
        """Sehstrahl durch den Bildpunkt mit dem Netz geschnitten: Punkt in mm oder None."""
        if self.netz is None:
            return None
        anfang, richtung = self.kamera.strahl(x_px, y_px, self.width(), self.height())
        punkt = self.netz.treffer(anfang, richtung)
        return None if punkt is None else (float(punkt[0]), float(punkt[1]), float(punkt[2]))

    def klicken(self, x_px: float, y_px: float, mehrfach: bool = False) -> bool:
        """Sehstrahl durch den Bildpunkt mit dem Netz schneiden und den Treffer melden; False ohne Treffer."""
        punkt = self.treffer(x_px, y_px)
        if punkt is None:
            return False
        self.angeklickt.emit(float(punkt[0]), float(punkt[1]), float(punkt[2]), mehrfach)
        return True

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.ansicht_zuruecksetzen()

    def wheelEvent(self, event) -> None:  # noqa: N802
        self.kamera.zoomen(event.angleDelta().y() / 120)
        self.update()

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        event.accept()                                # Menü kommt aus mouseReleaseEvent (Rechtsklick ohne Ziehen)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.kamera.seitenverhaeltnis = max(self.width(), 1) / max(self.height(), 1)

    # OpenGL

    def initializeGL(self) -> None:  # noqa: N802
        self.gl_fehler = None
        try:
            self._programm = self._programm_bauen()
            self._vao = QOpenGLVertexArrayObject(self)
            self._vao.create()
            self._vbo = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
            self._vbo.create()
            self._hochladen = self._daten is not None
        except RuntimeError as fehler:
            self.gl_fehler = str(fehler)
            self._programm = None
        self.context().aboutToBeDestroyed.connect(self._gl_aufraeumen)

    def _programm_bauen(self) -> QOpenGLShaderProgram:
        letzter = ""
        for teile in _GLSL.values():
            p = QOpenGLShaderProgram(self)
            ok = (p.addShaderFromSourceCode(QOpenGLShader.Vertex, _SHADER_ECKEN.format(**teile["ecken"])) and
                  p.addShaderFromSourceCode(QOpenGLShader.Fragment, _SHADER_FLAECHEN.format(**teile["flaechen"])))
            if ok:
                p.bindAttributeLocation("lage", 0)
                p.bindAttributeLocation("normale", 1)
                p.bindAttributeLocation("stufe", 2)
                if p.link():
                    return p
            letzter = p.log()
        raise RuntimeError(tx("vorschau3d.shader_fehler", fehler=letzter.strip()[:200]))

    def _gl_aufraeumen(self) -> None:
        self.makeCurrent()
        if self._vbo is not None:
            self._vbo.destroy()
        if self._vao is not None:
            self._vao.destroy()
        self._programm = self._vbo = self._vao = None
        self.doneCurrent()

    def _hochladen_jetzt(self) -> None:
        self._vao.bind()
        self._vbo.bind()
        self._vbo.allocate(self._daten.tobytes(), self._daten.nbytes)
        p = self._programm
        schritt = 4 * self._daten.shape[1]          # x, y, z, nx, ny, nz, Stufe
        p.enableAttributeArray(0)
        p.setAttributeBuffer(0, GL_FLOAT, 0, 3, schritt)
        p.enableAttributeArray(1)
        p.setAttributeBuffer(1, GL_FLOAT, 12, 3, schritt)
        p.enableAttributeArray(2)
        p.setAttributeBuffer(2, GL_FLOAT, 24, 1, schritt)
        self._vbo.release()
        self._vao.release()
        self._hochladen = False

    def paintGL(self) -> None:  # noqa: N802
        f = self.context().functions()
        hg = farbe("bildflaeche")
        f.glClearColor(hg.redF(), hg.greenF(), hg.blueF(), 1.0)
        f.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        if self._programm is not None and self._daten is not None and self._anzahl:
            dpr = self.devicePixelRatioF()
            f.glViewport(0, 0, int(self.width() * dpr), int(self.height() * dpr))
            f.glEnable(GL_DEPTH_TEST)
            f.glDepthFunc(GL_LEQUAL)
            f.glDisable(GL_CULL_FACE)
            if self._hochladen:
                self._hochladen_jetzt()
            k = self.kamera
            m = k.ansicht()
            rechts, hoch = m[0, :3], m[1, :3]
            blick = k.auge() - k.ziel
            licht1 = blick + (rechts * 0.35 + hoch * 0.6) * k.abstand    # Kopflicht etwas rechts oben
            licht2 = np.array([-0.4, 0.3, 1.0])                          # von oben, fest im Raum
            p = self._programm
            p.bind()
            p.setUniformValue("mvp", _matrix(k.matrix()))
            p.setUniformValue("licht1", _vektor(licht1 / np.linalg.norm(licht1)))
            p.setUniformValue("licht2", _vektor(licht2 / np.linalg.norm(licht2)))
            p.setUniformValue("grundfarbe", _rgb(farbe("text_gedaempft")))
            p.setUniformValue("boden_flach", _rgb(QColor(BODEN_FLACH)))
            p.setUniformValue("boden_tief", _rgb(QColor(BODEN_TIEF)))
            p.setUniformValue("zweitfarbe", _rgb(QColor(ZWEITFARBE)))
            p.setUniformValue("fehlerfarbe", _rgb(farbe("fehler")))
            self._vao.bind()
            f.glDrawArrays(GL_TRIANGLES, 0, self._anzahl)
            self._vao.release()
            p.release()
            f.glDisable(GL_DEPTH_TEST)                # QPainter zeichnet danach in denselben Puffer
        self._einblenden()

    def _einblenden(self) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        if self.markierungen and self.netz is not None:
            # über dem Netz, ohne Verdeckung: die gewählte Kante bleibt sichtbar, auch wenn Material davor liegt
            stift = QPen(farbe("akzent"), 2.5)
            p.setPen(stift)
            for linie in self.markierungen:
                q = self.kamera.projizieren(linie)
                if len(q) < 2 or np.any(np.abs(q[:, 2]) > 1):
                    continue
                x = (q[:, 0] + 1) / 2 * self.width()
                y = (1 - q[:, 1]) / 2 * self.height()
                p.drawPolygon(QPolygonF([QPointF(float(a), float(b)) for a, b in zip(x, y)]))
        rand = 12
        r = QRectF(rand, rand, self.width() - 2 * rand, self.height() - 2 * rand)
        schrift = QFont(self.font())
        p.setFont(schrift)
        p.setPen(farbe("text"))
        if self.zustand:                              # oben rechts, der Titel bricht davor um
            p.setPen(farbe("akzent_text"))
            platz = p.boundingRect(r, Qt.AlignRight | Qt.AlignTop, self.zustand)
            p.drawText(r, Qt.AlignRight | Qt.AlignTop, self.zustand)
            r_titel = r.adjusted(0, 0, -platz.width() - 12, 0)
        else:
            r_titel = r
        if self.titel:
            p.setPen(farbe("text"))
            p.drawText(r_titel, Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, self.titel)
        if self.gl_fehler:
            p.setPen(farbe("fehler"))
            p.drawText(r, Qt.AlignCenter | Qt.TextWordWrap, tx("vorschau3d.nicht_verfuegbar", fehler=self.gl_fehler))
        unten = self.meldung or tx("vorschau3d.bedienung")
        p.setPen(farbe("fehler" if self.meldung_fehler else "warnung") if self.meldung else farbe("text_gedaempft"))
        p.drawText(r, Qt.AlignLeft | Qt.AlignBottom | Qt.TextWordWrap, unten)
        p.end()


class VorschauFeld(QWidget):
    """Kopfzeile mit „Ansicht zurücksetzen“, darunter die Ansicht. Rechnet nur, solange es sichtbar ist.

    Mit `kopf_aussen` steht die Kopfzeile (`kopf`, mit `kopf_layout`) nicht im Feld: Die Seite setzt sie selbst
    darüber, so bleibt sie stehen, wenn das Feld ausgeblendet wird (Einsatz, Block 116: Schalter „anzeigen“)."""

    def __init__(self, rechnen: Callable[[Einsatz, dict], object] | None = None,
                 parent: QWidget | None = None, kopf_aussen: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("vorschau3d")
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(8)
        self.kopf = QWidget()
        kopf = QHBoxLayout(self.kopf)
        kopf.setContentsMargins(0, 0, 0, 0)
        kopf.setSpacing(8)
        self.kopf_layout = kopf
        self.label_titel = QLabel(tx("vorschau3d.titel"))
        self.label_titel.setProperty("rolle", "ueberschrift")
        kopf.addWidget(self.label_titel)
        kopf.addStretch(1)
        self.knopf_zuruecksetzen = QPushButton(tx("vorschau3d.zuruecksetzen"))
        self.knopf_zuruecksetzen.setToolTip(tx("vorschau3d.zuruecksetzen_tipp"))
        kopf.addWidget(self.knopf_zuruecksetzen)
        if not kopf_aussen:
            spalte.addWidget(self.kopf)
        self.ansicht = NetzAnsicht()
        spalte.addWidget(self.ansicht, 1)
        self.knopf_zuruecksetzen.clicked.connect(self.ansicht.ansicht_zuruecksetzen)
        self.steuerung = VorschauSteuerung(rechnen, self.isVisible, self)
        self.steuerung.netz_da.connect(self._netz_da)
        self.steuerung.zustand_geaendert.connect(self._zustand_zeigen)
        self._zustand_zeigen()

    def anstossen(self, einsatz: Einsatz, eintraege: dict) -> None:
        self.steuerung.anstossen(einsatz, eintraege)

    def beenden(self) -> None:
        self.steuerung.beenden()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.steuerung.nachholen()

    def _netz_da(self) -> None:
        e = self.steuerung.ergebnis
        self.ansicht.netz_setzen(e.netz, e.beschriftung, e.oben_mm)

    def _zustand_zeigen(self) -> None:
        s = self.steuerung
        if s.rechnet:
            zustand = tx("vorschau3d.rechnet") if s.ergebnis is not None else tx("vorschau3d.rechnet_erster_start")
        else:
            zustand = ""
        if s.fehler:
            self.ansicht.zustand_setzen(zustand, tx("vorschau3d.fehlgeschlagen", fehler=s.fehler), fehler=True)
        elif s.ergebnis is not None and s.ergebnis.warnungen:
            self.ansicht.zustand_setzen(zustand, saetze(*s.ergebnis.warnungen))
        else:
            self.ansicht.zustand_setzen(zustand)
