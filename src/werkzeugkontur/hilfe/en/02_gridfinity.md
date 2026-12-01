# Gridfinity in brief

Gridfinity is an open modular system for drawers and boxes, devised by Zack Freedman. There is no company behind it, only a fixed dimension: everything is built on a grid of 42 × 42 mm. If you stick to this dimension, you can mix parts from very different sources.

## Units {#gridfinity_einheiten}

One unit is 42 mm wide and 42 mm deep. A bin of 3 × 2 units therefore occupies an area of 126 × 84 mm in the grid; on the outside it is slightly smaller so that it fits between its neighbors.

In height, Gridfinity counts in steps of 7 mm. PasstScho writes the height as the number of these steps, e.g. “6 × 7 mm”. Bins with a stacking lip have the lip on top of that.

In the interface, units are often abbreviated as “U”, e.g. “5 × 3 U” on the card of a detected tool.

## Bin {#gridfinity_bin}

A bin is a box that sits in the grid. At the bottom it has a base with one profile per unit that engages the baseplate. At the top it can have a stacking lip on which the next bin snaps in.

PasstScho knows two kinds of bins:

- Inserts with pockets: a solid block into which the outlines of the tools are cut as pockets. This is the main purpose of the program.
- Bins with compartments: hollow, split by dividers, for small parts. You create them in the insert with “Standard bin …”.

The base can have round pockets for magnets and holes for screws. The bin then holds on a baseplate with magnets or can be screwed down.

## Baseplate {#gridfinity_grundplatte}

The baseplate lies on the drawer floor and carries the grid. Each cell has a recess into which the base of a bin fits. Nothing slides around, and every bin can go in any position.

Drawers rarely come out in whole units. PasstScho fills the rest with partial cells: narrower cells at the edge whose recess is cut off vertically. A standard bin still snaps into them if the partial cell is at least half a unit wide. If the baseplate does not fit on the print bed in one piece, the program splits it into tiles, cut along grid lines.

More in [Baseplate](14_grundplatte.md).

## How the parts work together {#gridfinity_ablauf}

The usual way in PasstScho:

1. Photograph tools and determine their outline in [Capture](10_erfassung.md).
2. Collect the outlines in the [Library](11_bibliotheken.md#werkzeuge).
3. In the [Insert](12_einsatz.md), arrange several tools in a bin and print it.
4. In the [Drawer](13_schublade.md), distribute the inserts on the grid and print the matching baseplate.

Drawer by drawer, this gives you a workshop with a fixed place for every tool. If one is missing, the empty pocket shows it.
