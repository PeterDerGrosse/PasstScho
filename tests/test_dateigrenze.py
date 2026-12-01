# SPDX-License-Identifier: GPL-3.0-or-later
"""Grenze offener Dateiströme (Block 127): lib3mf schreibt auch, wenn viele Ströme der C-Laufzeit offen sind."""
import ctypes
import os

import manifold3d as m
import pytest

from werkzeugkontur import drucker as dr
from werkzeugkontur import netzdatei as nd


@pytest.mark.skipif(os.name != "nt", reason="nur Windows")
def test_3mf_trotz_600_offener_stroeme(tmp_path):
    assert nd.dateigrenze_anheben() >= nd.DATEIGRENZE
    ucrt = ctypes.cdll.ucrtbase
    ucrt.fopen.restype = ctypes.c_void_p
    ucrt.fclose.argtypes = [ctypes.c_void_p]
    offen = [ucrt.fopen(b"NUL", b"r") for _ in range(600)]
    try:
        assert all(offen)
        grund = m.Manifold.cube([40, 30, 5])
        farbe = m.Manifold.cube([20, 10, 0.6]).translate([10, 10, 5])
        pfad = nd.dreimf_zweifarbig("Eins", grund, farbe, tmp_path / "b.3mf", slicer=dr.SLICER_BAMBU)
        assert pfad.stat().st_size > 0
    finally:
        for fp in offen:
            if fp:
                ucrt.fclose(fp)
