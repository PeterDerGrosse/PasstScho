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

Querschnitt (Block 146, Spur C): Der Knopf „Querschnitt“ im Kopf schaltet eine Ebene quer zu x oder y ein. Eine
schwebende Leiste über der Ansicht wählt Achse und Lage (Schieber rastet an Magnet- und Taschenmitten, Alt: frei;
Zahlenfeld in mm ab dem linken bzw. vorderen Rand). Der Shader verwirft die Seite der Ebene, die der Kamera zugewandt
ist; die Schnittfläche kommt als eigene Dreiecke (`querschnitt.schneiden`, im Rechenprozess) in der Akzentfarbe dazu.
Dazu öffnet sich das 2D-Fenster (`gui_querschnitt.QuerschnittFenster`), es schließt mit dem Querschnitt. Gerechnet
wird der Schnitt mit dem Netz, das der Rechenprozess gerade geliefert hat (`querschnitt.netz_merken`), deshalb wandert
das Netz für einen Schnitt nicht noch einmal über die Prozessgrenze (`QuerschnittSteuerung`).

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
import math
import time
import uuid
import weakref
import multiprocessing
import threading
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import shiboken6
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QMatrix4x4, QPainter, QPen, QPolygonF, QVector3D, QVector4D
from PySide6.QtOpenGL import QOpenGLBuffer, QOpenGLShader, QOpenGLShaderProgram, QOpenGLVertexArrayObject
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import (QApplication, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSlider,
                               QVBoxLayout, QWidget)

from . import querschnitt as qs
from . import sprache
from .einsatzmodell import GRUPPEN_SCHLUESSEL, Einsatz
from .netz3d import ROT, Kamera, Netz, beschriftung
from .anzeigetexte import saetze
from .sprache import tx
from .stil import farbe, symbol

ENTPRELLEN_MS = 100              # so lange nach der letzten Änderung wird gewartet, bevor gerechnet wird
SCHNELL_S = 0.05                 # schnellere Rechnungen: die Vorschau folgt auch beim Ziehen
BODEN_FLACH = "#9fd3c7"          # Farbe der flachsten Böden (S39) …
BODEN_TIEF = "#2b5c9e"           # … und der tiefsten
ZWEITFARBE = "#e8892b"           # Körper in der zweiten Farbe (S27, S27b)
KAPPE = -3.0                     # Stufe der Dreiecke der Schnittfläche (Querschnitt, Block 146)
RAST_PX = 8                      # so nah (Pixel am Schieber) rastet der Querschnitt an einem Ziel
RAND_INNEN_MM = 0.01             # so weit innen endet die Lage an beiden Rändern (genau am Rand wäre der Schnitt
                                 # am linken bzw. vorderen Rand voll, am rechten bzw. hinteren leer)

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
    schnitt_schluessel: str | None = None   # Netz im Rechenprozess gemerkt (Querschnitt, `querschnitt.netz_merken`)
    # Grundtaschen mit Werkzeughöhe zum selben Netz (`querschnitt.werkzeug_taschen`), Linie im 2D-Fenster
    werkzeug_taschen: list = field(default_factory=list)


_prozess: ProcessPoolExecutor | None = None
_prozess_sperre = threading.Lock()


def _im_prozess(einsatz: Einsatz, eintraege: dict, sprache_code: str | None = None):
    """Netzkern; scheitert er, das B-Rep für diesen Stand (build123d erst hier, im Rechenprozess). `sprache_code`: Sprache
    der Oberfläche für die Warnungen; der Rechenprozess kennt sie sonst nicht (Block 123, nicht über die Umgebung)."""
    if sprache_code:
        sprache.setzen(sprache_code)
    from .netzkern import vorschau_netz_manifold
    try:
        v = vorschau_netz_manifold(einsatz, eintraege)
    except Exception as fehler:                      # noqa: BLE001 – dann eben der langsame Weg
        from .einsatz import vorschau_netz
        v = vorschau_netz(einsatz, eintraege)
        v.rueckfall = str(fehler) or type(fehler).__name__
        v.warnungen.insert(0, tx("vorschau3d.rueckfall", fehler=v.rueckfall))
    # für den Querschnitt (Block 146): das Netz bleibt hier, die Oberfläche fragt mit dem Schlüssel
    v.schnitt_schluessel = uuid.uuid4().hex
    try:                                              # Werkzeughöhe im Schnitt: aus demselben Einsatz wie das Netz
        v.werkzeug_taschen = qs.werkzeug_taschen(einsatz, eintraege, getattr(v.schale, "oberkante_mm", None))
    except Exception:                                 # noqa: BLE001 – dann eben ohne Linie, das Netz zählt
        v.werkzeug_taschen = []
    qs.netz_merken(v.schnitt_schluessel, v.netz, v.werkzeug_taschen)   # Auflage der Werkzeuge beim ersten Schnitt
    return v


def _pool() -> ProcessPoolExecutor:
    global _prozess
    with _prozess_sperre:
        if _prozess is None:
            _prozess = ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn"))
        return _prozess


def _im_pool(funktion, *argumente):
    """Im Rechen-Thread: `funktion` im Rechenprozess ausführen und auf das Ergebnis warten."""
    global _prozess
    pool = _pool()
    try:
        return pool.submit(funktion, *argumente).result()
    except BrokenProcessPool:
        with _prozess_sperre:
            if _prozess is pool:
                _prozess = None
        raise RuntimeError(tx("vorschau3d.prozess_abgestuerzt"))


def _vorschau_rechnen(einsatz: Einsatz, eintraege: dict):
    """Läuft im Rechen-Thread: gibt die Rechnung an den Rechenprozess und wartet (ohne die GIL zu halten).
    Der Prozess bleibt bestehen, damit build123d nur einmal lädt und der Bin-Zwischenspeicher hält."""
    return _im_pool(_im_prozess, einsatz, eintraege, sprache.aktiv())


def _querschnitt_rechnen(schluessel: str | None, netz: Netz, achse: str, lage_mm: float) -> qs.Querschnitt:
    """Läuft im Rechen-Thread: Querschnitt im Rechenprozess, zuerst mit dem dort gemerkten Netz; kennt der Prozess
    den Schlüssel nicht (neu gestartet, inzwischen ein anderes Netz), geht das Netz mit."""
    q = _im_pool(qs.schnitt_im_prozess, schluessel, None, achse, lage_mm) if schluessel else None
    if q is None:
        q = _im_pool(qs.schnitt_im_prozess, schluessel, netz, achse, lage_mm)
    return q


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
                                             getattr(daten, "rueckfall", None),
                                             getattr(daten, "schnitt_schluessel", None),
                                             list(getattr(daten, "werkzeug_taschen", None) or []))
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


def _schnitt_im_thread(rechnen, bote: _Bote, ziel, gen: int, argumente: tuple) -> None:
    try:
        daten, fehler = rechnen(*argumente), None
    except Exception as e:                           # noqa: BLE001
        daten, fehler = None, str(e) or type(e).__name__
    bote.angekommen.emit((ziel, (gen, daten, fehler)))


class QuerschnittSteuerung(QObject):
    """Querschnitt im Hintergrund (Block 146): höchstens eine Rechnung zugleich; kommen währenddessen neue Lagen,
    wird danach einmal mit der neuesten gerechnet, ältere Ergebnisse werden verworfen. `rechnen(schluessel, netz,
    achse, lage_mm)` liefert einen `querschnitt.Querschnitt` (Standard: im Rechenprozess)."""

    fertig = Signal()

    def __init__(self, rechnen: Callable | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.rechnen = rechnen or _querschnitt_rechnen
        self.ergebnis: qs.Querschnitt | None = None
        self.netz: Netz | None = None
        self.schluessel: str | None = None
        self.wunsch: tuple[str, float] | None = None
        self._generation = 0
        self._laeuft: int | None = None
        self._gestartet = 0
        self._beendet = False
        self._executor: ThreadPoolExecutor | None = None

    @property
    def rechnet(self) -> bool:
        """Läuft eine Rechnung oder startet gleich eine? Ein Wunsch ohne Netz wartet nur, er rechnet nicht."""
        if self._laeuft is not None:
            return True
        return (self.wunsch is not None and self.netz is not None and not self._beendet
                and self._gestartet < self._generation)

    def netz_setzen(self, netz: Netz | None, schluessel: str | None = None, anfordern: bool = True) -> None:
        """Neues Netz der Vorschau: ein gewünschter Schnitt wird damit neu gerechnet (mit `anfordern=False` nicht,
        dann fordert der Aufrufer selbst an)."""
        self.netz, self.schluessel = netz, schluessel
        if anfordern and self.wunsch is not None:
            self.anfordern(*self.wunsch)

    def anfordern(self, achse: str, lage_mm: float) -> None:
        self.wunsch = (achse, float(lage_mm))
        self._generation += 1
        self._starten()

    def aus(self) -> None:
        """Kein Schnitt mehr: eine laufende Rechnung endet, ihr Ergebnis wird verworfen."""
        self.wunsch = None
        self.ergebnis = None
        self._generation += 1

    def beenden(self) -> None:
        self.aus()
        self._beendet = True
        if self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)
            self._executor = None

    def warten(self, timeout_s: float = 60.0) -> bool:
        ende = time.perf_counter() + timeout_s
        while self.rechnet and time.perf_counter() < ende:
            QApplication.processEvents()
            time.sleep(0.005)
        return not self.rechnet

    def _starten(self) -> None:
        if self._beendet or self.wunsch is None or self.netz is None or self._laeuft is not None:
            return
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="querschnitt")
        gen = self._generation
        self._gestartet = self._laeuft = gen
        argumente = (self.schluessel, self.netz, *self.wunsch)
        self._executor.submit(_schnitt_im_thread, self.rechnen, _bote(), weakref.ref(self), gen, argumente)

    def _angekommen(self, paket) -> None:
        gen, daten, fehler = paket
        self._laeuft = None
        if self._beendet:
            return
        if gen == self._generation and self.wunsch is not None:
            if fehler is not None:
                daten = qs.Querschnitt(*self.wunsch, fehler=fehler)
            self.ergebnis = daten
            self.fertig.emit()
        elif self.wunsch is not None:
            self._starten()


# Zeichnen

_SHADER_ECKEN = """
{kopf}
{ein} vec3 lage;
{ein} vec3 normale;
{ein} float stufe;
uniform mat4 mvp;
{aus} vec3 n;
{aus} float s;
{aus} vec3 ort;
void main() {{
    n = normale;
    s = stufe;
    ort = lage;
    gl_Position = mvp * vec4(lage, 1.0);
}}
"""

_SHADER_FLAECHEN = """
{kopf}
{ein} vec3 n;
{ein} float s;
{ein} vec3 ort;
uniform vec4 ebene;
uniform vec3 schnittfarbe;
uniform vec3 licht1;
uniform vec3 licht2;
uniform vec3 grundfarbe;
uniform vec3 boden_flach;
uniform vec3 boden_tief;
uniform vec3 zweitfarbe;
uniform vec3 fehlerfarbe;
{ziel}
void main() {{
    // Querschnitt (Block 146): die Seite vor der Ebene fällt weg; aus: ebene = (0, 0, 0, 1)
    if (dot(ebene.xyz, ort) > ebene.w) discard;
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
    // Schnittfläche des Querschnitts: s = -3
    f = mix(f, schnittfarbe, step(s, -2.5));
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
        self._daten_netz: np.ndarray | None = None      # ohne Schnittfläche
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
        self.schnitt: tuple[str, float] | None = None   # Querschnitt (Block 146): Achse und Lage in mm, None: aus
        self.querschnitt: qs.Querschnitt | None = None  # zuletzt gerechnete Schnittfläche
        self._kappe: np.ndarray | None = None           # ihre Dreiecke wie `_daten` (Stufe KAPPE)
        self.oben_frei = 0                              # Platz oben für die Leiste des Querschnitts (px)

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
        self._daten_netz = daten
        self._daten_mit_kappe()

    def _daten_mit_kappe(self) -> None:
        """Netz und Schnittfläche zusammen; beim Ziehen des Schiebers ändert sich nur die Schnittfläche."""
        daten = self._daten_netz
        if self._kappe is not None and self.schnitt is not None:
            daten = np.ascontiguousarray(np.vstack([daten, self._kappe]), dtype=np.float32)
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

    # Querschnitt (Block 146)

    def schnitt_setzen(self, achse: str | None, lage_mm: float = 0.0) -> None:
        """Ebene quer zu `achse` bei `lage_mm` (Koordinaten des Bins); None schaltet den Schnitt aus. Die Schnittfläche
        kommt mit `kappe_setzen`; bis dahin bleibt die alte stehen."""
        vorher = self.schnitt
        self.schnitt = None if achse is None else (achse, float(lage_mm))
        if achse is None or (vorher is not None and vorher[0] != achse):
            self.kappe_setzen(None)
        self.update()

    def kappe_setzen(self, q: qs.Querschnitt | None) -> None:
        """Schnittfläche zeigen (gefüllt in der Akzentfarbe); None: keine."""
        self.querschnitt = q
        if q is None or q.leer or len(q.dreiecke) == 0:
            kappe = None
        else:
            ecken = qs.punkte_3d(q.achse, q.lage_mm, q.punkte)[q.dreiecke.reshape(-1)]
            kappe = np.zeros((len(ecken), 7), np.float32)
            kappe[:, :3] = ecken
            kappe[:, 3 + qs.achse_index(q.achse)] = 1.0
            kappe[:, 6] = KAPPE
        if kappe is None and self._kappe is None:
            return
        self._kappe = kappe
        if self.netz is not None and self._daten_netz is not None:
            self._daten_mit_kappe()
        self.update()

    def schnitt_ebene(self) -> tuple[np.ndarray, float] | None:
        """Weggeschnittene Seite als (n, d): Punkte mit n · p > d fallen weg. Weg fällt die Seite, auf der die Kamera
        steht, so liegt die Schnittfläche immer vorn."""
        if self.schnitt is None:
            return None
        achse, lage = self.schnitt
        i = qs.achse_index(achse)
        seite = 1.0 if float(self.kamera.auge()[i]) >= lage else -1.0
        n = np.zeros(3)
        n[i] = seite
        return n, seite * lage + qs.EBENE_TOLERANZ_MM

    def schnitt_kante_mm(self) -> float:
        """Linker bzw. vorderer Rand des Netzes längs der Schnittachse (Nullpunkt der angezeigten Lage)."""
        if self.netz is None or self.schnitt is None:
            return 0.0
        return float(self.netz.rahmen()[0][qs.achse_index(self.schnitt[0])])

    def _weggeschnitten(self) -> tuple[np.ndarray, np.ndarray] | None:
        """Rahmen des weggeschnittenen Teils (kleinste, größte Ecke) oder None."""
        ebene = self.schnitt_ebene()
        if ebene is None or self.netz is None or self.netz.leer:
            return None
        lo, hi = (a.copy() for a in self.netz.rahmen())
        i = qs.achse_index(self.schnitt[0])
        if ebene[0][i] > 0:
            lo[i] = max(lo[i], self.schnitt[1])
        else:
            hi[i] = min(hi[i], self.schnitt[1])
        return (lo, hi) if hi[i] - lo[i] > 1e-6 else None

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
        ebene = self.schnitt_ebene()
        punkt = self.netz.treffer(anfang, richtung, ebene)
        if ebene is not None and self.querschnitt is not None and not self.querschnitt.leer:
            # die Schnittfläche liegt vorn: ein Strahl, der sie trifft, endet dort (nicht an Flächen dahinter)
            n, d = ebene
            o, r = np.asarray(anfang, dtype=float), np.asarray(richtung, dtype=float)
            if abs(float(r @ n)) > 1e-12:
                t = (d - qs.EBENE_TOLERANZ_MM - float(o @ n)) / float(r @ n)
                p = o + t * r
                i = qs.u_index(self.schnitt[0])
                if t > 0 and (punkt is None or t < float(np.linalg.norm(punkt - o)) / float(np.linalg.norm(r))):
                    if qs.messen(self.querschnitt, float(p[i]), float(p[2])) is not None:
                        punkt = p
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
            p.setUniformValue("schnittfarbe", _rgb(farbe("akzent")))
            ebene = self.schnitt_ebene()
            if ebene is None:
                p.setUniformValue("ebene", QVector4D(0.0, 0.0, 0.0, 1.0))
            else:
                n, d = ebene
                p.setUniformValue("ebene", QVector4D(float(n[0]), float(n[1]), float(n[2]), float(d)))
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
        self.weggeschnitten_zeichnen(p, self.width(), self.height())
        rand = 12
        r = QRectF(rand, rand + self.oben_frei, self.width() - 2 * rand, self.height() - 2 * rand - self.oben_frei)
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
        unten = self.meldung or self.bedienung()
        p.setPen(farbe("fehler" if self.meldung_fehler else "warnung") if self.meldung else farbe("text_gedaempft"))
        p.drawText(r, Qt.AlignLeft | Qt.AlignBottom | Qt.TextWordWrap, unten)
        p.end()

    def weggeschnitten_zeichnen(self, p: QPainter, breite: float, hoehe: float) -> None:
        """Weggeschnittener Teil als gestrichelter Rahmen (Entwurf Block 146), auch für `hilfe_bilder.netz_bild`."""
        weg = self._weggeschnitten()
        if weg is None:
            return
        p.setPen(QPen(farbe("text_gedaempft"), 1.0, Qt.DashLine))
        for a, b in quader_kanten(*weg):
            q = self.kamera.projizieren(np.array([a, b]))
            if np.any(np.abs(q[:, 2]) > 1):
                continue
            x = (q[:, 0] + 1) / 2 * breite
            y = (1 - q[:, 1]) / 2 * hoehe
            p.drawLine(QPointF(float(x[0]), float(y[0])), QPointF(float(x[1]), float(y[1])))

    def bedienung(self) -> str:
        """Bedienhinweis unten; mit Querschnitt dessen Lage vorweg."""
        if self.schnitt is None:
            return tx("vorschau3d.bedienung")
        achse, lage = self.schnitt
        return tx("vorschau3d.querschnitt.bedienung", achse=achse.upper(),
                  lage=sprache.zahl(lage - self.schnitt_kante_mm(), 1))


def quader_kanten(lo, hi) -> list[tuple[np.ndarray, np.ndarray]]:
    """Die zwölf Kanten des achsparallelen Quaders."""
    lo, hi = np.asarray(lo, dtype=float), np.asarray(hi, dtype=float)
    ecken = [np.array([(lo, hi)[i >> 0 & 1][0], (lo, hi)[i >> 1 & 1][1], (lo, hi)[i >> 2 & 1][2]]) for i in range(8)]
    return [(ecken[i], ecken[i | 1 << k]) for i in range(8) for k in range(3) if not i >> k & 1]


class QuerschnittLeiste(QFrame):
    """Schwebende Leiste über der Ansicht, nur bei eingeschaltetem Querschnitt: X | Y, Schieber für die Lage (Zehntel
    mm, Koordinaten des Bins) und Zahlenfeld in mm ab dem linken bzw. vorderen Rand."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        from .bausteine import Segmente
        self.setObjectName("schwebeleiste")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_NoMousePropagation, True)
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(8, 4, 8, 4)
        zeile.setSpacing(10)
        self.achse = Segmente(["X", "Y"])
        self.achse.setToolTip(tx("vorschau3d.querschnitt.achse_tipp"))
        self.achse.setAccessibleName(tx("vorschau3d.querschnitt.achse_zugang"))
        zeile.addWidget(self.achse)
        self.schieber = QSlider(Qt.Horizontal)
        self.schieber.setToolTip(tx("vorschau3d.querschnitt.lage_tipp"))
        self.schieber.setAccessibleName(tx("vorschau3d.querschnitt.lage_zugang"))
        zeile.addWidget(self.schieber, 1)
        self.feld = QDoubleSpinBox()
        self.feld.setDecimals(1)
        self.feld.setSingleStep(0.5)
        self.feld.setSuffix(" mm")
        self.feld.setKeyboardTracking(False)
        self.feld.setFixedWidth(96)
        self.feld.setToolTip(tx("vorschau3d.querschnitt.feld_tipp"))
        self.feld.setAccessibleName(tx("vorschau3d.querschnitt.feld_zugang"))
        zeile.addWidget(self.feld)
        self.hide()


class VorschauFeld(QWidget):
    """Kopfzeile mit „Ansicht zurücksetzen“, darunter die Ansicht. Rechnet nur, solange es sichtbar ist.

    Mit `kopf_aussen` steht die Kopfzeile (`kopf`, mit `kopf_layout`) nicht im Feld: Die Seite setzt sie selbst
    darüber, so bleibt sie stehen, wenn das Feld ausgeblendet wird (Einsatz, Block 116: Schalter „anzeigen“)."""

    def __init__(self, rechnen: Callable[[Einsatz, dict], object] | None = None,
                 parent: QWidget | None = None, kopf_aussen: bool = False,
                 schnitt_rechnen: Callable | None = None) -> None:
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
        # Querschnitt (Block 146): Knopf vor „Ansicht zurücksetzen“, „Schnitt“ heißt schon ein Werkzeug
        self.knopf_querschnitt = QPushButton(tx("vorschau3d.querschnitt.knopf"))
        self.knopf_querschnitt.setCheckable(True)
        self.knopf_querschnitt.setIcon(symbol("querschnitt", farbe_name="text_hell", farbe_an="auf_akzent", groesse=16))
        self.knopf_querschnitt.setToolTip(tx("vorschau3d.querschnitt.knopf_tipp"))
        self.knopf_querschnitt.setAccessibleName(tx("vorschau3d.querschnitt.knopf_zugang"))
        kopf.addWidget(self.knopf_querschnitt)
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
        # Querschnitt
        self.schnitt_steuerung = QuerschnittSteuerung(schnitt_rechnen, self)
        self.schnitt_steuerung.fertig.connect(self._schnitt_da)
        self.leiste = QuerschnittLeiste(self.ansicht)
        self.fenster = None                              # gui_querschnitt.QuerschnittFenster, beim ersten Einschalten
        self.rastpunkte: list[tuple[float, float]] = []   # Magnet- und Taschenmitten (x, y) im Bin
        # liefert die Rastpunkte erst, wenn sie gebraucht werden (`rastpunkte_veraltet`), etwa aus dem Einsatz
        self.rastpunkte_quelle: Callable[[], list] | None = None
        self._rast_veraltet = False
        self.steg_mm = 2.0                                # Grenze der Wandstärke im 2D-Fenster
        self.fenster_start: Callable[[QSize], QPoint | None] | None = None   # Startplatz im Hauptfenster
        self.modifikatoren: Callable[[], object] = QApplication.keyboardModifiers   # Alt: frei (in Tests ersetzbar)
        self.achse = "x"
        self.lage_mm = 0.0
        self.knopf_querschnitt.toggled.connect(self.querschnitt_schalten)
        self.leiste.achse.gewaehlt.connect(lambda i: self.achse_setzen(qs.ACHSEN[i]))
        self.leiste.schieber.valueChanged.connect(self._schieber_bewegt)
        self.leiste.feld.valueChanged.connect(self._feld_geaendert)
        self.ansicht.installEventFilter(self)
        self._zustand_zeigen()

    def anstossen(self, einsatz: Einsatz, eintraege: dict) -> None:
        self.steuerung.anstossen(einsatz, eintraege)

    def beenden(self) -> None:
        self.querschnitt_schalten(False)
        self.schnitt_steuerung.beenden()
        self.steuerung.beenden()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.steuerung.nachholen()

    def hideEvent(self, event) -> None:  # noqa: N802
        """Ausgeblendet (Schalter „3D-Vorschau anzeigen“, anderer Bereich): der Querschnitt endet samt 2D-Fenster."""
        super().hideEvent(event)
        if not event.spontaneous():
            self.querschnitt_schalten(False)

    def _netz_da(self) -> None:
        e = self.steuerung.ergebnis
        self.ansicht.netz_setzen(e.netz, e.beschriftung, e.oben_mm)
        # aktiv fordert `_lage_setzen` den Schnitt an (mit der eingegrenzten Lage), nicht noch einmal netz_setzen
        self.schnitt_steuerung.netz_setzen(e.netz, e.schnitt_schluessel, anfordern=not self.aktiv)
        if self.aktiv:
            self._schieber_bereich()
            self._lage_setzen(self.lage_mm)

    # Querschnitt (Block 146)

    @property
    def aktiv(self) -> bool:
        return self.ansicht.schnitt is not None

    def rastpunkte_setzen(self, punkte, steg_mm: float | None = None) -> None:
        """Rastziele des Schiebers: Magnet- und Taschenmitten (x, y) in Koordinaten des Bins; dazu der Mindeststeg als
        Grenze der Wandstärke im 2D-Fenster."""
        self.rastpunkte = [(float(x), float(y)) for x, y in punkte]
        self._rast_veraltet = False
        if steg_mm is not None:
            self.steg_mm = float(steg_mm)
            if self.fenster is not None:
                self.fenster.bild.steg_mm = self.steg_mm

    def querschnitt_schalten(self, an: bool) -> None:
        """Querschnitt ein (Ebene durch die Mitte oder das nächste Rastziel dort, Leiste und 2D-Fenster) oder aus."""
        an = bool(an)
        if self.knopf_querschnitt.isChecked() != an:
            self.knopf_querschnitt.blockSignals(True)
            self.knopf_querschnitt.setChecked(an)
            self.knopf_querschnitt.blockSignals(False)
        if an == self.aktiv:
            return
        if not an:
            self.schnitt_steuerung.aus()
            self.ansicht.schnitt_setzen(None)
            self.ansicht.oben_frei = 0
            self.leiste.hide()
            if self.fenster is not None:
                self.fenster.hide()
            self._zustand_zeigen()
            return
        self.ansicht.schnitt_setzen(self.achse, self.lage_mm)
        self._schieber_bereich(mitte=True)
        self.leiste.show()
        self._leiste_legen()
        self._fenster_zeigen()
        self._lage_setzen(self.lage_mm, neu_einpassen=True)

    def achse_setzen(self, achse: str) -> None:
        if achse not in qs.ACHSEN:
            raise ValueError(achse)
        self.leiste.achse.waehlen(qs.ACHSEN.index(achse))
        if achse == self.achse:
            return
        self.achse = achse
        if self.aktiv:
            self.ansicht.schnitt_setzen(achse, self.lage_mm)
            self._schieber_bereich(mitte=True)
            self._lage_setzen(self.lage_mm, neu_einpassen=True)

    def rastpunkte_veraltet(self, steg_mm: float | None = None) -> None:
        """Rastpunkte neu aus `rastpunkte_quelle` holen, sobald sie gebraucht werden (Querschnitt an); der Mindeststeg
        gilt gleich. So rechnet eine Änderung am Einsatz nichts dafür, solange der Querschnitt aus ist."""
        self._rast_veraltet = True
        if steg_mm is not None:
            self.steg_mm = float(steg_mm)
            if self.fenster is not None:
                self.fenster.bild.steg_mm = self.steg_mm

    def rastziele(self) -> list[float]:
        if self._rast_veraltet and self.rastpunkte_quelle is not None:
            self.rastpunkte_setzen(self.rastpunkte_quelle())
        return qs.rastziele(self.rastpunkte, self.achse)

    def _bereich(self) -> tuple[float, float]:
        """Rahmen des Netzes längs der Achse; ohne Netz ±10 mm."""
        netz = self.ansicht.netz
        if netz is None or netz.leer:
            return -10.0, 10.0
        lo, hi = netz.rahmen()
        i = qs.achse_index(self.achse)
        return float(lo[i]), float(hi[i])

    def _grenzen(self) -> tuple[float, float]:
        """Erlaubte Lagen: der Rahmen, an beiden Rändern RAND_INNEN_MM nach innen (gleich an beiden Seiten)."""
        lo, hi = self._bereich()
        rand = min(RAND_INNEN_MM, (hi - lo) / 4)
        return lo + rand, hi - rand

    def _schieber_bereich(self, mitte: bool = False) -> None:
        """Schieber auf den Rahmen des Netzes (Zehntel mm); mit `mitte` die Lage auf die Mitte oder ein Rastziel
        nahe der Mitte, sonst die Lage nur eingrenzen."""
        lo, hi = self._bereich()
        s, f = self.leiste.schieber, self.leiste.feld
        for w in (s, f):
            w.blockSignals(True)
        s.setRange(math.floor(lo * 10), math.ceil(hi * 10))
        s.setPageStep(100)
        f.setRange(0.0, hi - lo)
        for w in (s, f):
            w.blockSignals(False)
        if mitte:
            m = (lo + hi) / 2
            self.lage_mm = qs.einrasten(m, self.rastziele(), (hi - lo) / 4)
        g0, g1 = self._grenzen()
        self.lage_mm = min(max(self.lage_mm, g0), g1)

    def fang_mm(self) -> float:
        """Fangweite des Schiebers in mm: RAST_PX auf seiner Breite."""
        lo, hi = self._bereich()
        return RAST_PX * (hi - lo) / max(self.leiste.schieber.width() - 16, 50)

    def _schieber_bewegt(self, wert: int) -> None:
        """Gerastet wird nur beim Ziehen mit der Maus: Pfeiltasten und Rad gehen in Zehntel-mm-Schritten weiter,
        sonst spränge ein Schritt neben einem Ziel gleich wieder darauf zurück."""
        lage = wert / 10
        if self.leiste.schieber.isSliderDown() and not (self.modifikatoren() & Qt.AltModifier):
            lage = qs.einrasten(lage, self.rastziele(), self.fang_mm())
        self._lage_setzen(lage)

    def _feld_geaendert(self, wert: float) -> None:
        self._lage_setzen(self._bereich()[0] + float(wert))

    def _lage_setzen(self, lage_mm: float, neu_einpassen: bool = False) -> None:
        lo = self._bereich()[0]
        g0, g1 = self._grenzen()
        self.lage_mm = min(max(float(lage_mm), g0), g1)
        s, f = self.leiste.schieber, self.leiste.feld
        for w in (s, f):
            w.blockSignals(True)
        s.setValue(round(self.lage_mm * 10))
        f.setValue(self.lage_mm - lo)
        for w in (s, f):
            w.blockSignals(False)
        if not self.aktiv:
            return
        self.ansicht.schnitt_setzen(self.achse, self.lage_mm)
        if self.fenster is not None:
            self.fenster.titel_setzen(self.achse, self.lage_mm - lo)
            if neu_einpassen:
                self.fenster.bild._eingepasst = False
        self.schnitt_steuerung.anfordern(self.achse, self.lage_mm)
        self._zustand_zeigen()

    def _schnitt_da(self) -> None:
        q = self.schnitt_steuerung.ergebnis
        if q is None or not self.aktiv:
            return
        self.ansicht.kappe_setzen(None if q.fehler else q)
        if self.fenster is not None:
            netz = self.ansicht.netz
            lo = netz.rahmen()[0] if netz is not None else np.zeros(3)
            self.fenster.bild.meldung = ""
            e = self.steuerung.ergebnis
            marken = qs.werkzeug_marken(q, e.werkzeug_taschen if e is not None else [])
            self.fenster.bild.setzen(q, float(lo[qs.u_index(q.achse)]), float(lo[2]), marken=marken)

    def _fenster_zeigen(self) -> None:
        from .gui_querschnitt import QuerschnittFenster
        eltern = self.window()
        if self.fenster is None or self.fenster.parentWidget() is not eltern:
            if self.fenster is not None:
                self.fenster.deleteLater()
            self.fenster = QuerschnittFenster(eltern)
            self.fenster.geschlossen.connect(lambda: self.querschnitt_schalten(False))
            self.fenster.bild.steg_mm = self.steg_mm
        self.fenster.bild.meldung = tx("vorschau3d.querschnitt.rechnet")
        self.fenster.bild._eingepasst = False
        self.fenster.titel_setzen(self.achse, self.lage_mm - self._bereich()[0])
        start = self.fenster_start(self.fenster.size()) if self.fenster_start is not None else None
        if start is None:
            # links neben der 3D-Vorschau, unten (dort liegt im Einsatz die Draufsicht)
            unten_links = self.mapTo(eltern, QPoint(0, self.height()))
            start = QPoint(unten_links.x() - self.fenster.width() - 24, unten_links.y() - self.fenster.height() - 24)
        self.fenster.zeigen(start)

    def _leiste_legen(self) -> None:
        a = self.ansicht
        hoehe = self.leiste.sizeHint().height()
        self.leiste.setGeometry(12, 8, max(a.width() - 24, 120), hoehe)
        a.oben_frei = hoehe + 4 if self.leiste.isVisible() else 0
        a.update()

    def eventFilter(self, objekt, event) -> bool:  # noqa: N802
        if objekt is self.ansicht and event.type() == QEvent.Resize and self.leiste.isVisible():
            self._leiste_legen()
        return super().eventFilter(objekt, event)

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
