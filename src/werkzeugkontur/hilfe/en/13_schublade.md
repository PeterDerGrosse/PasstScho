# Drawer

In the “Drawer” area (<kbd>Ctrl</kbd>+<kbd>4</kbd>) you plan which insert goes where in a drawer. The plan produces the baseplate, the bill of materials and the print job for the whole drawer.

You create a drawer in [Libraries › Drawers](11_bibliotheken.md#schubladen), with location, cabinet and number. There, “Plan” or a double-click opens it here. Nothing works without width and depth in the inner size; you can also enter the size in the inspector of this page.

Page layout: the action bar has the drawer selection and “Save” on the left, and on the right “Export …” for the baseplates and, in blue, “Create print job …”. The “INSERTS” list is on the left, the plan with the floating mode bar in the middle, the inspector on the right.

![Drawer planner](bild:schublade_planer)

## Typical workflow {#schublade_ablauf}

1. Check the inner size: width and depth in mm, measured inside. The usable height is optional.
2. If needed, add dividers and toggle sections, for example for a compartment without a grid.
3. Drag inserts from the list on the left into the plan.
4. “Save” (<kbd>Ctrl</kbd>+<kbd>S</kbd>).
5. “Create print job …” writes everything for printing into one folder.

## Sections and grid {#schublade_felder}

A new drawer is a single Gridfinity section across the whole area. The plan shows the grid as lines. Whatever does not fit in whole units at the edge becomes partial cells, blue with their size. Each partial cell gets the pocket of a whole cell, cut vertically at the plate edge. Remainders under 0.1 mm stay as wall clearance.

A click close to a section edge sets the grid flush there, a second click centers it again. In the inspector you can also choose the alignment per axis: “flush left”, “centered”, “flush right”, and likewise front and back. This way you decide yourself where the partial cells go, for example all to the back, where you rarely reach.

Each section shows its free area in units.

## Modes {#schublade_modi}

The floating bar above the plan has three modes:

“Select” (<kbd>V</kbd>): click a section, divider or insert. You move a divider by the round handle in its middle, a double-click asks for the exact size, <kbd>Del</kbd> removes it.

“Divider” (<kbd>W</kbd>): choose “Vertical” (from front to back) or “Horizontal” (from left to right) in the inspector and click into the section. The divider runs through the whole section, then “Select” is active again.

“Toggle section” (<kbd>F</kbd>): a click switches a section between Gridfinity and free. Free sections get no baseplate. They only accept flat inserts, see [Flat inserts and remaining space](#schublade_restmass), or stay empty for loose small parts.

<kbd>Esc</kbd> returns to “Select”.

## Dividers {#schublade_waende}

A divider splits a section in two. It snaps where a section next to it is exactly whole units wide, that is n × 42 mm plus 2 × 0.5 mm clearance. The label below it gives both sides, for example “left 4 U + 0 mm | right 8 U + 4 mm”. With <kbd>Alt</kbd> it snaps freely in whole mm.

A right-click in the section is faster: “Vertical divider here” or “Horizontal divider here” places the divider at the click position. If the section is too narrow, the entry is gray; a divider needs room on both sides.

A divider can only be removed if there is one section on each side. If it carries other dividers, remove those first.

## Placing inserts {#schublade_einsaetze}

The “INSERTS” list shows all inserts with a preview image and count, for example “2 of 3 placed”. Search and filter work as in the libraries.

Drag an insert into the plan. Its corner snaps to a whole grid cell. <kbd>R</kbd> rotates by 90°, so does a right-click while dragging. You move placed inserts with the mouse.

An insert turns red if it overlaps another, extends beyond the whole cells of the section, hits a divider or is taller than the usable height. It is still allowed. Yellow means: a flat overhang lies over a partial cell or a whole cell; it needs “Base” as its underside there.

The inspector of an insert shows size, height, rotation, position and overhang, plus the buttons:

- “Rotate 90°”
- “Open in insert designer”
- “Suggest overhang …”
- “Clear spot” (<kbd>Del</kbd>): the insert stays in the drawer, just not placed.
- “Take out of drawer”: clears the spot and reduces the count by one.

## Flat inserts and remaining space {#schublade_restmass}

Flat inserts (type “flat” in the designer) only go into free sections, Gridfinity inserts only into Gridfinity sections. If you drag an insert over a section of the wrong kind, a red dashed frame hangs on the mouse, and releasing it does not place the insert there.

In a free section a flat insert is placed freely in mm. Its edges snap flush to the section edges and to the edges of other inserts, without clearance in between; a dashed line shows which edges are aligned. Without snapping it lands on whole mm; with <kbd>Alt</kbd> snapping is off. <kbd>R</kbd> rotates by 90°. If it overlaps another insert or sticks out of the section, it turns red. Because clearance quickly adds up to millimeters with several inserts side by side, the program does not set any. If it gets tight, make the inserts a little smaller in the designer.

The selected insert shows dimension lines in four directions up to the next obstacle, i.e. section edge, divider or another insert. In a Gridfinity section, the number of free whole units follows, for example “253 mm · 6 U”. Remaining spaces under 10 mm are left out together with their line; that is only clearance to the edge. The inspector lists all four values under “Remaining space”.

{{karte:schublade_restmass}}

Right-clicking a dimension line offers “New insert for this gap …”. The gap extends along the line up to the obstacle and across it until something is in the way on the left and right or front and back. In a free section this creates a flat insert of exactly this size, in a Gridfinity section one with the free units. It takes its height from the selected insert. The new insert opens empty in the designer, with the size set to fixed. In the same menu, “Hide remaining space” hides the lines.

## Suggest overhang {#schublade_ueberstand}

Drawers rarely come out in whole units. Instead of a partial cell, an insert can extend beyond its grid and fill the space up to the wall. “Suggest overhang …” measures on each side up to 0.5 mm before the next obstacle, that is a divider, the edge or a neighbor, and after asking passes the value to the insert designer. It is only saved there.

In the planner the overhang may extend over partial cells. It turns red at a divider, at the edge or at another insert. How the overhang looks in the insert is described under [Overhang](12_einsatz.md#ueberstand).

## Context menus {#schublade_menues}

A right-click on an insert, a divider or a section opens a menu with all functions for it. On a section these include “Section Gridfinity” or “Section free”, the grid alignment per axis, “Flush with this edge”, the two dividers and “Export baseplates …”. On a tile of the baseplate, “Print …” prints exactly that tile. Outside the sections there are “Export baseplates …”, “Create print job …” and “Show bill of materials …”.

Right-dragging pans the view, the mouse wheel zooms. The menu opens when you release the button without moving.

## Bill of materials and print job {#schublade_stueckliste}

The “Bill of materials” group in the inspector shows it in short: tiles, inserts, magnets, screws. “Show bill of materials …” shows it in full.

“Create print job …” asks for printer, format (3MF or STL) and folder. It suggests a folder under `Druckauftraege` in the main folder with drawer and date in the name. It writes:

- all tiles of the baseplate with a print list,
- one file per insert with the quantity in the name, for example `Ratsche 2x1x5_3x.3mf`,
- inlays and labels in a separate file next to it,
- the bill of materials as CSV and text, including a rough amount of filament.

Missing inserts or tools are listed as problems in the bill of materials; the other files are created anyway. Afterwards a window shows the files, each with an “Open in slicer” and an “Open folder” button.

“Export …” exports the baseplate alone, see [Baseplate](14_grundplatte.md).

## Saving {#schublade_speichern}

“Save” (<kbd>Ctrl</kbd>+<kbd>S</kbd>) writes the inner size, the plan and the inserts with their spots into the drawer file. If you switch the drawer or the area with unsaved changes, the program asks first. <kbd>Ctrl</kbd>+<kbd>Z</kbd> undoes every step.

Location, cabinet and number are read-only in the inspector. You change them in Libraries › Drawers.
