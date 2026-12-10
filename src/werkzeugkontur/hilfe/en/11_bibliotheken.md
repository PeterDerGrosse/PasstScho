# Libraries

The “Libraries” area (<kbd>Ctrl</kbd>+<kbd>2</kbd>) holds everything you have saved: tools, inserts and drawers. This is where you search, filter, rename and delete. Editing happens in the other areas: a tool in Capture, an insert in Insert, a drawer in the planner.

All three sub-tabs have the same layout. The tabs “Tools”, “Inserts” and “Drawers” show the number of entries. Below them is the filter row with a search field and the “Filter” button, the list on the left, and on the right the inspector with the data of the selected entry. The actions for the selection are at the bottom of the inspector, the blue main action first, next to it the red-outlined “Delete …”. Count and folder are shown on the right of the status bar.

Every change in the libraries is a step for <kbd>Ctrl</kbd>+<kbd>Z</kbd>, including deleting, as long as the program is running. <kbd>Del</kbd> in the list works like “Delete …”.

The views reload on their own as soon as something changes in the main folder, also from outside, for example in Explorer or through a sync.

## Search and filter {#bibliothek_filter}

For tools, the search finds name, category, manufacturer, part number, description, size and tags. For inserts and drawers it also finds the tools they contain and gives the reason below the hit, for example “contains: wire stripper”. With several words, all must match; upper and lower case do not matter.

“Filter” opens a panel whose settings take effect immediately and apply in addition to the search. With active filters the button reads, for example, “Filter (2)”. “Reset” clears all of them, and the result is shown at the bottom, for example “3 of 12 tools”. From–to limits are inclusive, “–” means open.

- Tools: category, manufacturer, tags, length and width in mm, “Only unused (in no insert)”, “Height missing” and “Without ‘nicht mehr verwenden’”.
- Inserts: type (All, Gridfinity, Flat), size and height in units, tags, “Only unused (in no drawer)” and compartments. Size and height only apply to Gridfinity bins; with type “Flat” they are locked.
- Drawers: tags and cabinet.

Each list keeps its filter until the program closes. If you jump to an entry hidden by the search or filter, both are reset.

If the mouse rests on an entry for one second, a preview card with a large image and the key data appears next to the list.

## Tools {#werkzeuge}

![Libraries › Tools](bild:bibliothek_werkzeuge)

The list shows all tools as “Tiles” or “List”, grouped by category. Tools from the current session are at the top under “This session”. A tool carries the chip “neu” for 24 hours; you can hide it earlier on the chip.

The inspector shows photo and outline, below them “Name”, “Category”, “Height” and “Tags”. The groups “Catalog” (manufacturer, part number, description, size) and “Origin and default” are collapsed, “Used in” is open.

You enter name, height and size freely. Category, manufacturer, part number, description and tags come from lists; typing jumps to the match. The program creates an unknown value after asking. As soon as a field has changed, “Save” (<kbd>Ctrl</kbd>+<kbd>S</kbd>) and “Discard” appear. If you select another tool with unsaved changes, PasstScho asks first.

The “Height” matters for the inserts: the pocket depth follows from it. If it is missing, the insert asks for it the first time you place the tool.

“Used in” lists every insert and every drawer with this tool. Clicking one shows the entry in its own tab.

### Actions {#werkzeuge_aktionen}

“Export outline …” writes the outline as DXF and SVG with two layers: “Kontur” as saved and “Tasche” with the default offset of the inserts.

“Lists …” at the top right maintains the five lists categories, manufacturers, part numbers, descriptions and tags with “New …”, “Rename …” and “Delete …”. Renaming updates all tools. Deleting clears the field in the tools; a deleted category becomes “Uncategorized”. Beforehand, a prompt states the number of affected tools.

“Catalog …” loads manufacturer catalogs as CSV with the header row `Hersteller;Artikelnummer;Bezeichnung;Größe`, saved from Excel as CSV. Selecting a row and clicking “Link to selected tool” takes over manufacturer, part number, description and size. If the tool still had the suggested name, it gets the description as its name. The program reports rows without a part number with their line number.

Double-clicking a tool opens it in Capture for further editing, see [Continue editing](10_erfassung.md#erfassung_neu_erfassen). “Open photo in Capture” in the context menu opens only the original photo.

If a tool has a default (shapes, split lines and zones that come along when it is placed), “Origin and default” shows it. “Remove default” in the context menu deletes it; existing inserts stay as they are.

The tag “nicht mehr verwenden” is reserved. A tool marked this way can still be placed in inserts, but comes with a notice there.

## Inserts {#einsaetze}

![Libraries › Inserts](bild:bibliothek_einsaetze)

The list shows every saved insert with a preview image, type (“GF” or “Flat”), size and number of tools. Gridfinity bins are shown in units, flat inserts in mm. Inserts with an overhang carry the badge “Overhang”.

The inspector shows “Name”, “Note” and “Tags”, below them “Tools” (the tools it contains) and “Located in” (the drawers). Clicking a tool or a drawer shows it in its own tab. A new name does not change the file name.

Actions:

- “Open” (also <kbd>Enter</kbd> or double-click) opens the insert in the Insert area.
- “Duplicate” creates a copy with a new ID in the Einsätze folder.
- “Print …” writes the selected inserts as 3MF and opens them in the slicer. With <kbd>Ctrl</kbd>- or <kbd>Shift</kbd>-click you can select several; they end up as separate objects in one file.
- “Export copy …” in the context menu writes the insert as JSON to another location, for example to pass it on. Such a file is opened in Insert with “Import …”.

You create a new insert in the [Insert](12_einsatz.md) area.

## Drawers {#schubladen}

![Libraries › Drawers](bild:bibliothek_schubladen)

Drawers are organized in a tree: location, cabinets inside it, numbered drawers inside those. “+ New drawer” at the top right creates one under the next free number. Numbering runs from top to bottom, the top drawer is 1.

Depending on the selection, the inspector shows:

- for a location the name; a new name applies to all drawers there,
- for a cabinet the location, number and note; renumbering changes all drawers of the cabinet in one step,
- for a drawer the position, note, tags, the “Inner size in mm (0 = empty)” with width, depth and usable height, a preview of the plan and the “Content (from the planner)”.

Without width and depth there is no plan and no baseplate. The usable height is optional; if it is set, the program warns about taller inserts.

Only the planner sets the content. The inspector lists the placed inserts with their count; inserts not yet placed are listed as “not placed”.

Actions:

- “Plan” (also double-click) opens the drawer in the [Drawer](13_schublade.md) area.
- “Duplicate” creates a drawer with the same content under the next free number.
- “Bill of materials …” shows the bill of materials of the drawer, the cabinet or the whole location.
- “Print …” opens the baseplate of the drawer as 3MF in the slicer, one object per tile. Without an inner size the button is gray.

## Empty library {#bibliothek_leer}

If a list is empty, it says how entries get in. Tools come from [Capture](10_erfassung.md#erfassung_uebernehmen), inserts from [Insert](12_einsatz.md), drawers via “+ New drawer”. If you are starting from scratch, read [Getting started](01_erste_schritte.md) first.

You bring in libraries from another computer as a ZIP via the [Options](16_optionen.md#optionen_bibliotheken).
