# Baseplate

The baseplate lies on the bottom of the drawer and carries the Gridfinity grid. PasstScho calculates it from the drawer plan: Gridfinity sections get a baseplate, free sections do not. It has no page of its own; everything is in the [Drawer](13_schublade.md) area.

![Baseplate with tiles in the planner](bild:grundplatte)

## Settings {#grundplatte_variante}

The drawer inspector has the group “Baseplate”.

“Variant” has three values:

- “slim”: only the grid, the lightest and quickest to print.
- “with magnet holes”: round pockets under every cell, diameter and depth are set below. Matches inserts with [magnet holes](12_einsatz.md#magnete).
- “with screw countersinks”: a bore with a 90° countersink on top, for screwing the plate down in the drawer.

“Wall clearance” is the gap between the plate and the drawer wall on each side. Some clearance is needed so the plate goes in without force; wooden drawers are rarely exactly square.

## Partial cells {#grundplatte_teilzellen}

Whatever does not fit in whole units at the edge becomes a partial cell. Each partial cell, even a narrow remainder, gets the pocket of a whole cell, cut vertically at the plate edge. A standard bin snaps into it if the partial cell is at least half a unit wide. An insert with an [overhang](12_einsatz.md#ueberstand) and the underside “Base” also sits in it with its cut base.

A section narrower than one unit gets no baseplate.

## Tiles {#grundplatte_kacheln}

If the plate does not fit on the print bed of the default printer, PasstScho splits it into tiles. The plan shows them dashed with a number (T1, T2 …). Cuts are made only on grid lines.

The tiles fill the bed: full tiles from the front left, the remainder at the back right, in the bed orientation that needs fewer tiles. An example: at 10 × 8 units on the H2D, the full tile is 296.5 × 296.5 mm.

The print bed comes from the [Options](16_optionen.md#optionen_drucker). With several printers, the print job asks which one to cut for.

## Export {#grundplatte_export}

“Export …” in the drawer's action bar, or “Export baseplates …” in the context menu, opens the export dialog. You can choose STL (for any slicer), 3MF (project file for the slicer) and STEP (exact model for CAD), plus folder and name.

The dialog lists all files beforehand and writes one per tile, for example `Werkstatt-S1-1_FeldF1_Kachel2_6,1x4.stl`. In addition there is a print list as CSV with number, size in units, dimensions in mm and position in the drawer. When laying the tiles in, it tells you which tile goes where. This also works for a drawer that does not contain any inserts yet.

To print directly, “Print …” in Libraries › Drawers opens the whole baseplate as 3MF in the slicer, one object per tile. In the planner, right-clicking a tile prints only that one.

## Tips {#grundplatte_tipps}

Measure the inner size at several points and take the smallest. For a large drawer, print one tile first and try it before printing all of them. With magnets in both baseplate and bins, the bins stay in place even when the drawer is jerked open.
