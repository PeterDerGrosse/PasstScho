# SPDX-License-Identifier: GPL-3.0-or-later
"""Prüft, dass alle Module importierbar sind und das Beispielbild vorhanden ist."""

import werkzeugkontur
from werkzeugkontur import entzerrung, erkennung, export, geometrie


def test_version():
    assert werkzeugkontur.__version__


def test_module_importierbar():
    assert entzerrung and erkennung and export and geometrie


def test_beispielbild_vorhanden(beispielbild_pfad):
    assert beispielbild_pfad.stat().st_size > 0
