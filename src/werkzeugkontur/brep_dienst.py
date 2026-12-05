# SPDX-License-Identifier: GPL-3.0-or-later
"""Exaktes Modell (B-Rep) für STEP im Hintergrund (Block 84).

Seit Block 84 zeigt die Vorschau das Netzmodell (`netzkern`), STL und 3MF kommen ebenfalls aus dem Netz. Nur STEP
braucht die exakten Flächen von build123d. Die rechnet ein eigener Prozess unbemerkt nach jeder Änderung:

- Ein Prozess (`spawn`) mit niedriger Priorität (Windows: BELOW_NORMAL über psutil, sonst `SetPriorityClass`) baut
  `einsatz.einsatz_koerper(..., farben=False)`, also den einfarbigen Körper mit sparendem Boden, wie ihn STEP
  bisher bekam. Dazu baut er denselben Körper mit dem Netzkern und vergleicht die Volumen (stille Kontrolle). Das
  Ergebnis ist eine STEP-Datei im Zwischenordner des Dienstes, der Stand-Schlüssel steht im Kopf der Datei.
- Es gilt immer der neueste Stand: Der Generationsstand liegt in einem geteilten `multiprocessing.Value`. Zu Beginn
  jeder Phase (`zeitnahme.phase`) prüft der Prozess ihn und bricht eine überholte Rechnung ab (`Abgebrochen`).
  Hängt eine überholte Rechnung länger als `FRIST_S` in einem einzelnen OCC-Aufruf, wird der Prozess beendet und neu
  gestartet.
- Ergebnisse werden je Stand-Schlüssel gemerkt (`ERGEBNISSE_GRENZE`). Der Designer legt die STEP beim Speichern
  neben die JSON (`ablage.steppfad`) und meldet sie beim Öffnen wieder an (`vorhanden`), wenn der Schlüssel im Kopf
  passt.

Der Stand-Schlüssel (`stand_schluessel`) fasst zusammen, was die Form bestimmt: den Einsatz ohne Name und Kennung,
die benutzten Einträge der Bibliothek und `KERN_STAND` (ändert sich der Körperbau, passen alte STEP-Dateien nicht).
Die Anpassung an einen einfarbigen Drucker (`drucken.fuer_drucker`) ändert den einfarbigen Körper nicht.

`AKTIV` schaltet das Rechnen nach jeder Änderung ab (die Testumgebung tut das, die Tests dieses Dienstes schalten es
an). Dann rechnet `jetzt_rechnen` den Körper beim Export im eigenen Prozess, wie vor Block 84.

Ohne Qt: Der Designer ruft `abholen()` regelmäßig (QTimer) und bekommt fertige Ergebnisse über Rückrufe.
"""

from __future__ import annotations

import atexit
import dataclasses
import hashlib
import json
import multiprocessing
import os
import queue
import shutil
import tempfile
import time
import weakref
from collections import OrderedDict
from pathlib import Path
from typing import Callable

from . import sprache
from .sprache import tx

AKTIV = True
KERN_STAND = "136.3"              # ändern, wenn sich der Bau des Körpers ändert: gespeicherte STEP passen dann nicht
FRIST_S = 60.0                   # so lange darf eine überholte Rechnung in einem OCC-Aufruf hängen
ABWEICHUNG_GRENZE = 0.005        # größere Volumenabweichung zwischen B-Rep und Netz sperrt STEP
ERGEBNISSE_GRENZE = 16
_KOPF_ALT = "FILE_DESCRIPTION(('Open CASCADE Model'),'2;1');"
_KOPF_MARKE = "Werkzeugkontur Stand "
_DIENSTE: "weakref.WeakSet[BrepDienst]" = weakref.WeakSet()


@atexit.register
def _alle_beenden() -> None:
    for d in list(_DIENSTE):
        d.beenden()


# Schlüssel und Datei

def stand_schluessel(einsatz, eintraege) -> str:
    """Schlüssel des Geometrie-Stands: gleicher Schlüssel, gleicher einfarbiger Körper. Es zählt der wirksame
    Eintrag je Werkzeug (Block 109: übernommener Stand oder Bibliothek) mit den Feldern des Stands und denen des
    Data-Matrix-Codes; Herkunft, Tags und Kategorie zählen nicht. Bei „Einlage separat“ (Block 131) zählen auch die
    globalen Werte Farbschicht und Spiel, bei „mitgedruckt“ mit Griffmulden (Block 132) die Schichtdicke."""
    from . import einsatzmodell as em
    daten = einsatz.nach_json()
    # Tags (Block 104) und Gruppen (Block 141) ändern die Geometrie nicht
    for feld in ("name", "kennung", "tags", *em.GRUPPEN_SCHLUESSEL):
        daten.pop(feld, None)
    for w in daten.get("werkzeuge", []):
        w.pop("stand", None)                         # steckt im wirksamen Eintrag unten
    quelle = eintraege if hasattr(eintraege, "get") or hasattr(eintraege, "eintraege") else {}
    wirksam = em.wirksame_eintraege(einsatz, quelle)
    benutzt = {}
    for k in sorted(wirksam):
        e = wirksam[k]
        try:
            benutzt[k] = [em.stand_daten(e), em.werkzeug_daten(e)]
        except Exception:                                # noqa: BLE001 – Attrappen in Tests
            benutzt[k] = repr((e.aussen, e.innen, e.hoehe_mm, e.offset_enthalten_mm))
    teile = [KERN_STAND, daten, benutzt]
    if getattr(einsatz, "boden_einlage", False):
        # Farbboden als Einlage (Block 131): global, nicht in der Datei, ändert aber den Bin (Vertiefung, Bohrungen);
        # ohne Einlage bleibt der Schlüssel wie bisher, gespeicherte STEP bleiben gültig
        teile.append(["einlage", float(einsatz.farbschicht_mm), float(einsatz.einlage_spiel_mm)])
    elif getattr(einsatz, "boden_farbig", False) and (
            daten.get("mulden") or any(w.get("mulden") for w in daten.get("werkzeuge", []))):
        # mitgedruckt mit Griffmulden (Block 132): eine Mulde knapp unter einem farbigen Boden rückt über ihn, ihre
        # Tiefe hängt an der Schichtdicke (`einsatzmodell.mulden_tiefen`); ohne Mulden bleibt der Schlüssel
        teile.append(["farbig", float(einsatz.farbschicht_mm)])
    text = json.dumps(teile, sort_keys=True, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:24]


def step_mit_stand(quelle: Path, ziel: Path, schluessel: str) -> Path:
    """STEP kopieren und den Stand-Schlüssel in den Kopf schreiben (FILE_DESCRIPTION, zweiter Eintrag)."""
    text = Path(quelle).read_text(encoding="utf-8", errors="replace")
    alt = schluessel_lesen_text(text)
    if alt is None and _KOPF_ALT in text:
        text = text.replace(_KOPF_ALT, f"FILE_DESCRIPTION(('Open CASCADE Model','{_KOPF_MARKE}{schluessel}'),'2;1');",
                            1)
    elif alt is not None and alt != schluessel:
        text = text.replace(f"{_KOPF_MARKE}{alt}", f"{_KOPF_MARKE}{schluessel}", 1)
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    zwischen = ziel.with_name(ziel.name + ".neu")
    zwischen.write_text(text, encoding="utf-8")
    os.replace(zwischen, ziel)
    return ziel


def schluessel_lesen_text(text: str) -> str | None:
    kopf = text[:2000]
    i = kopf.find(_KOPF_MARKE)
    if i < 0:
        return None
    rest = kopf[i + len(_KOPF_MARKE):]
    ende = rest.find("'")
    return rest[:ende] if ende > 0 else None


def schluessel_lesen(pfad: Path) -> str | None:
    """Stand-Schlüssel aus dem Kopf einer STEP-Datei; None, wenn keiner drinsteht oder die Datei fehlt."""
    try:
        with open(pfad, encoding="utf-8", errors="replace") as f:
            return schluessel_lesen_text(f.read(2000))
    except OSError:
        return None


# Ergebnis

@dataclasses.dataclass
class Ergebnis:
    """Exaktes Modell eines Stands: STEP-Datei, Volumen von B-Rep und Netz, Fehler."""

    schluessel: str
    step: Path | None = None
    volumen_brep: float | None = None
    volumen_netz: float | None = None
    fehler: str | None = None
    warnungen: list[str] = dataclasses.field(default_factory=list)
    dauer_s: float = 0.0

    @property
    def abweichung(self) -> float | None:
        if self.volumen_brep is None or self.volumen_netz is None or self.volumen_netz <= 0:
            return None
        return abs(self.volumen_brep - self.volumen_netz) / self.volumen_netz

    @property
    def step_ok(self) -> bool:
        a = self.abweichung
        return self.fehler is None and self.step is not None and (a is None or a <= ABWEICHUNG_GRENZE)

    @property
    def hinweis(self) -> str:
        """Satz für die Statuszeile; leer, wenn alles passt."""
        if self.fehler is not None:
            return tx("befunde.step.gesperrt_fehler", fehler=self.fehler)
        a = self.abweichung
        if a is not None and a > ABWEICHUNG_GRENZE:
            return tx("befunde.step.gesperrt_abweichung", abweichung=sprache.zahl(a * 100, 2),
                      grenze=sprache.zahl(ABWEICHUNG_GRENZE * 100, 1))
        return ""


# Rechnen (im Hintergrundprozess oder, mit `jetzt_rechnen`, im eigenen)

def koerper_rechnen(einsatz, eintraege, schluessel: str, ordner: Path) -> Ergebnis:
    """B-Rep bauen, als STEP schreiben, gegen den Netzkern vergleichen."""
    import math
    from . import einsatzmodell as em
    from . import gridfinity as g
    from .einsatz import einsatz_koerper
    from .netzkern import netzkern_koerper
    start = time.perf_counter()
    k = einsatz_koerper(einsatz, eintraege, em.Druckbett("unbegrenzt", math.inf, math.inf), farben=False)
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    roh = ordner / f"{schluessel}.roh.step"
    g.step_schreiben(k.teil, roh)
    ziel = step_mit_stand(roh, ordner / f"{schluessel}.step", schluessel)
    roh.unlink(missing_ok=True)
    v_brep = float(k.teil.volume)
    try:
        v_netz = float(netzkern_koerper(einsatz, eintraege, farben=False, sparen=True).teil.volume())
    except Exception:                                    # noqa: BLE001 – ohne Netz kein Vergleich
        v_netz = None
    return Ergebnis(schluessel, ziel, v_brep, v_netz, None, list(k.warnungen), time.perf_counter() - start)


def _prioritaet_senken() -> None:
    """Prozess unter die Bedienung stellen: Windows BELOW_NORMAL, sonst nice 10."""
    try:
        import psutil
        p = psutil.Process()
        p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 10)
        return
    except Exception:                                    # noqa: BLE001 – psutil fehlt oder darf nicht
        pass
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
        else:
            os.nice(10)
    except Exception:                                    # noqa: BLE001
        pass


def _arbeiter(auftraege, antworten, stand, ordner: str, sprache_code: str | None = None) -> None:
    """Hauptschleife des Hintergrundprozesses. `sprache_code`: Sprache der Oberfläche für Warnungen und Fehlertexte
    des Körpers (Block 123, ausdrücklich übergeben statt über die Umgebung)."""
    if sprache_code:
        sprache.setzen(sprache_code)
    _prioritaet_senken()
    from . import zeitnahme
    while True:
        auftrag = auftraege.get()
        if auftrag is None:
            return
        try:                                             # nur der neueste Auftrag zählt
            while True:
                neuer = auftraege.get_nowait()
                if neuer is None:
                    return
                auftrag = neuer
        except queue.Empty:
            pass
        gen, schluessel, einsatz, eintraege = auftrag
        if stand.value != gen:
            continue
        antworten.put(("start", gen, schluessel, None))

        def pruefen(gen=gen) -> None:
            if stand.value != gen:
                raise zeitnahme.Abgebrochen()

        zeitnahme.pruefer_setzen(pruefen)
        try:
            erg = koerper_rechnen(einsatz, eintraege, schluessel, Path(ordner))
            antworten.put(("fertig", gen, schluessel, erg))
        except zeitnahme.Abgebrochen:
            antworten.put(("abgebrochen", gen, schluessel, None))
        except Exception as fehler:                      # noqa: BLE001 – Geometriekern meldet vieles
            antworten.put(("fertig", gen, schluessel, Ergebnis(schluessel, fehler=str(fehler) or type(fehler).__name__)))
        finally:
            zeitnahme.pruefer_setzen(None)


# Dienst (GUI-Seite)

class BrepDienst:
    """Hintergrundprozess und gemerkte Ergebnisse. `anstossen` nach jeder Änderung, `abholen` regelmäßig aus der
    Ereignisschleife; `fertig` (Liste von Rückrufen `f(ergebnis)`) meldet jedes neue Ergebnis."""

    def __init__(self, ordner: Path | None = None) -> None:
        self.ordner = Path(ordner) if ordner is not None else Path(tempfile.mkdtemp(prefix="werkzeugkontur_brep_"))
        self._eigener_ordner = ordner is None
        self.ergebnisse: OrderedDict[str, Ergebnis] = OrderedDict()
        self.fertig: list[Callable[[Ergebnis], None]] = []
        self.frist_s = FRIST_S
        self.neustarts = 0
        self.abgebrochen = 0                 # Rechnungen, die der Prozess als überholt abgebrochen hat
        self.gestartet = 0
        self._ctx = multiprocessing.get_context("spawn")
        self._stand = self._ctx.Value("q", 0)
        self._gen = 0
        self._prozess = None
        self._auftraege = None
        self._antworten = None
        self._auftrag: tuple | None = None   # (gen, schluessel, einsatz, eintraege) des neuesten Stands
        self._laeuft: tuple[int, str, float] | None = None    # Generation, Schlüssel, Startzeit
        self._beendet = False
        _DIENSTE.add(self)

    # Stand

    @property
    def schluessel(self) -> str | None:
        """Schlüssel des zuletzt angestoßenen Stands."""
        return None if self._auftrag is None else self._auftrag[1]

    @property
    def rechnet(self) -> bool:
        """Wartet der neueste Stand noch auf sein Ergebnis?"""
        return self._auftrag is not None and self._auftrag[1] not in self.ergebnisse

    @property
    def laufzeit_s(self) -> float:
        """Wie lange die laufende Rechnung schon dauert (0 ohne Rechnung)."""
        return 0.0 if self._laeuft is None else time.perf_counter() - self._laeuft[2]

    def ergebnis(self, schluessel: str | None) -> Ergebnis | None:
        e = self.ergebnisse.get(schluessel) if schluessel is not None else None
        if e is not None:
            self.ergebnisse.move_to_end(schluessel)
        return e

    def _merken(self, erg: Ergebnis) -> None:
        self.ergebnisse[erg.schluessel] = erg
        self.ergebnisse.move_to_end(erg.schluessel)
        while len(self.ergebnisse) > ERGEBNISSE_GRENZE:
            _s, alt = self.ergebnisse.popitem(last=False)
            if alt.step is not None and alt.step.parent == self.ordner:
                alt.step.unlink(missing_ok=True)

    def vorhanden(self, schluessel: str, step: Path) -> Ergebnis:
        """Eine STEP-Datei mit passendem Stand (neben der JSON gespeichert) als fertiges Ergebnis anmelden."""
        kopie = self.ordner / f"{schluessel}.step"
        self.ordner.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(step, kopie)
        erg = Ergebnis(schluessel, kopie)
        self._merken(erg)
        return erg

    # Rechnen

    def anstossen(self, einsatz, eintraege, schluessel: str | None = None) -> bool:
        """Neuen Stand melden. Gemerkte Stände werden nicht neu gerechnet. Ohne `AKTIV` wird nur der Stand gemerkt."""
        if self._beendet:
            return False
        schluessel = schluessel or stand_schluessel(einsatz, eintraege)
        if self._auftrag is not None and self._auftrag[1] == schluessel:
            return False
        self._gen += 1
        self._stand.value = self._gen                    # eine laufende Rechnung bricht in der nächsten Phase ab
        self._auftrag = (self._gen, schluessel, einsatz, eintraege)
        if schluessel in self.ergebnisse:
            return False
        if AKTIV:
            self._senden()
        return True

    def starten(self) -> None:
        """Den neuesten Stand rechnen lassen, auch ohne `AKTIV` (Export wartet darauf)."""
        if self._auftrag is not None and self.rechnet and (self._laeuft is None or
                                                           self._laeuft[0] != self._auftrag[0]):
            self._senden()

    def _senden(self) -> None:
        self._prozess_sicher()
        self._auftraege.put(self._auftrag)

    def _prozess_sicher(self) -> None:
        if self._prozess is not None and self._prozess.is_alive():
            return
        self._auftraege = self._ctx.Queue()
        self._antworten = self._ctx.Queue()
        self._prozess = self._ctx.Process(target=_arbeiter, args=(self._auftraege, self._antworten, self._stand,
                                                                  str(self.ordner), sprache.aktiv()),
                                          name="werkzeugkontur-brep", daemon=True)
        self._prozess.start()
        self._laeuft = None

    def _neu_starten(self) -> None:
        """Hängenden oder abgestürzten Prozess ersetzen und den neuesten Stand erneut schicken."""
        p = self._prozess
        self._prozess = None
        if p is not None and p.is_alive():
            p.terminate()
            p.join(2)
        self.neustarts += 1
        self._laeuft = None
        if self.rechnet:
            self._senden()

    def abholen(self) -> list[Ergebnis]:
        """Antworten des Prozesses verarbeiten (nicht blockierend) und die Frist überwachen. Liefert neue Ergebnisse."""
        neu: list[Ergebnis] = []
        if self._antworten is not None:
            while True:
                try:
                    art, gen, schluessel, erg = self._antworten.get_nowait()
                except (queue.Empty, OSError, EOFError, ValueError):
                    break
                if art == "start":
                    self._laeuft = (gen, schluessel, time.perf_counter())
                    self.gestartet += 1
                    continue
                self._laeuft = None
                if art == "abgebrochen":
                    self.abgebrochen += 1
                    continue
                self._merken(erg)
                neu.append(erg)
        if self._laeuft is not None:
            gen, _s, start = self._laeuft
            if gen != self._stand.value and time.perf_counter() - start > self.frist_s:
                self._neu_starten()                      # überholt und hängt in einem langen OCC-Aufruf
        if self._prozess is not None and not self._prozess.is_alive() and not self._beendet:
            self._neu_starten()                          # abgestürzt
        for erg in neu:
            for f in list(self.fertig):
                f(erg)
        return neu

    def warten(self, schluessel: str | None = None, timeout_s: float = 120.0,
               zwischendurch: Callable[[], None] | None = None) -> Ergebnis | None:
        """Für Tests und den Export: abholen, bis das Ergebnis des Stands da ist (oder die Zeit um ist)."""
        schluessel = schluessel or self.schluessel
        ende = time.perf_counter() + timeout_s
        while time.perf_counter() < ende:
            self.abholen()
            erg = self.ergebnis(schluessel)
            if erg is not None:
                return erg
            if zwischendurch is not None:
                zwischendurch()
            time.sleep(0.02)
        return None

    def jetzt_rechnen(self, einsatz, eintraege, schluessel: str | None = None) -> Ergebnis:
        """Im eigenen Prozess rechnen und merken (ohne Hintergrundprozess, wie vor Block 84)."""
        schluessel = schluessel or stand_schluessel(einsatz, eintraege)
        erg = self.ergebnis(schluessel)
        if erg is not None:
            return erg
        try:
            erg = koerper_rechnen(einsatz, eintraege, schluessel, self.ordner)
        except Exception as fehler:                      # noqa: BLE001
            erg = Ergebnis(schluessel, fehler=str(fehler) or type(fehler).__name__)
        self._merken(erg)
        for f in list(self.fertig):
            f(erg)
        return erg

    def beenden(self) -> None:
        """Prozess beenden (ohne auf eine Rechnung zu warten) und den eigenen Zwischenordner löschen."""
        if self._beendet:
            return
        self._beendet = True
        self._stand.value = -1
        p, self._prozess = self._prozess, None
        if p is not None:
            try:
                self._auftraege.put(None)
            except Exception:                            # noqa: BLE001
                pass
            p.join(0.5)
            if p.is_alive():
                p.terminate()
                p.join(2)
        if self._eigener_ordner:
            shutil.rmtree(self.ordner, ignore_errors=True)
