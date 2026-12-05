# SPDX-License-Identifier: GPL-3.0-or-later
"""PasstScho (Paket werkzeugkontur): Werkzeugsilhouetten aus Handyfotos als DXF für Gridfinity-Schalen.

Module:
    entzerrung  Blatt finden und Perspektive auf 210 x 297 mm entzerren
    erkennung   Kalibrierquadrat und Werkzeuge vom Papier trennen
    verfeinerung  Feinabgleich der Werkzeugmaske mit GrabCut, Kantennachzug
    geometrie   Konturen vereinfachen, Offset, Umrechnung in mm
    export      DXF und SVG schreiben
    bibliothek  Werkzeugbibliothek: ein Ordner je Werkzeug mit JSON und Bild
    pruefung    Prüfbilder und Bericht (python -m werkzeugkontur.pruefung)
    gui         PySide6-Oberfläche
"""

__version__ = "0.6.0"

# Feste Auflösung des entzerrten Blatts. 10 px/mm reicht für 0,2 mm Toleranz
# und hält die Bilder klein (2100 x 2970 Pixel).
PX_PRO_MM = 10

A4_BREITE_MM = 210.0
A4_HOEHE_MM = 297.0

QUADRAT_SOLL_MM = 50.0
GRIDFINITY_RASTER_MM = 42.0
