# SPDX-License-Identifier: GPL-3.0-or-later
"""Atomares Schreiben mit Wiederholung bei vorübergehenden Windows-Sperren."""

import json
import os

import pytest

from werkzeugkontur import dateien


@pytest.fixture(autouse=True)
def ohne_pause(monkeypatch):
    monkeypatch.setattr(dateien.time, "sleep", lambda s: None)


def _scheitert(anzahl, fehler):
    echt = os.replace
    stand = {"versuche": 0}

    def ersatz(a, b):
        stand["versuche"] += 1
        if stand["versuche"] <= anzahl:
            raise fehler
        echt(a, b)
    return ersatz, stand


def test_zweimal_gesperrt_dann_geschrieben(tmp_path, monkeypatch):
    ziel = tmp_path / "werkzeug.json"
    ziel.write_text("alt", encoding="utf-8")
    ersatz, stand = _scheitert(2, PermissionError(13, "Zugriff verweigert"))
    monkeypatch.setattr(os, "replace", ersatz)
    dateien.schreiben(ziel, "neu", endung=".neu")
    assert ziel.read_text(encoding="utf-8") == "neu"
    assert stand["versuche"] == 3
    assert not (tmp_path / "werkzeug.json.neu").exists()


def test_dauerhaft_gesperrt_wirft_und_raeumt_auf(tmp_path, monkeypatch):
    ziel = tmp_path / "a.json"
    ziel.write_text("alt", encoding="utf-8")
    ersatz, stand = _scheitert(99, PermissionError(13, "Zugriff verweigert"))
    monkeypatch.setattr(os, "replace", ersatz)
    with pytest.raises(PermissionError):
        dateien.schreiben(ziel, "neu")
    assert stand["versuche"] == len(dateien.PAUSEN_S) + 1
    assert ziel.read_text(encoding="utf-8") == "alt"
    assert not (tmp_path / "a.json.tmp").exists()


def test_winerror_32_wird_wiederholt_andere_fehler_nicht(tmp_path, monkeypatch):
    fehler = OSError(13, "verwendet")
    fehler.winerror = 32
    ersatz, stand = _scheitert(1, fehler)
    monkeypatch.setattr(os, "replace", ersatz)
    dateien.schreiben(tmp_path / "b.json", b"x")
    assert stand["versuche"] == 2

    ersatz, stand = _scheitert(5, FileNotFoundError(2, "weg"))
    monkeypatch.setattr(os, "replace", ersatz)
    with pytest.raises(FileNotFoundError):
        dateien.ersetzen(tmp_path / "gibtsnicht", tmp_path / "c")
    assert stand["versuche"] == 1


def test_umbenennen_ueberschreibt_nicht(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_text("a"), b.write_text("b")
    if os.name == "nt":
        with pytest.raises(FileExistsError):
            dateien.umbenennen(a, b)
        assert b.read_text() == "b"


def test_bibliothek_speichern_uebersteht_kurze_sperre(tmp_path, monkeypatch):
    from werkzeugkontur import bibliothek as bib
    ersatz, stand = _scheitert(2, PermissionError(13, "Zugriff verweigert"))
    monkeypatch.setattr(os, "replace", ersatz)
    bib._json_schreiben(tmp_path / "werkzeug.json", {"a": 1})
    assert json.loads((tmp_path / "werkzeug.json").read_text(encoding="utf-8")) == {"a": 1}
    assert stand["versuche"] == 3


def test_einsatz_speichern_uebersteht_kurze_sperre(tmp_path, monkeypatch):
    from werkzeugkontur import einsatzmodell as em
    ersatz, stand = _scheitert(2, PermissionError(13, "Zugriff verweigert"))
    monkeypatch.setattr(os, "replace", ersatz)
    pfad = em.speichern(em.Einsatz(), tmp_path / "e.json")
    assert em.laden(pfad) is not None
    assert stand["versuche"] == 3
