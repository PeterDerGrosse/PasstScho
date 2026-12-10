# Insert

In the “Insert” area (<kbd>Ctrl</kbd>+<kbd>3</kbd>) you arrange tools from the library in a Gridfinity bin. Each tool gets a pocket in its shape. On top of that come finger notches, shapes without a photo, labels and, if you like, a colored pocket floor. The result is a printable part as STL, 3MF or STEP.

Page layout: The action bar has “New”, “Open …”, “Save”, “Import …” and “Standard bin …” on the left, and on the right the switch “Show 3D preview”, “Print …” and the main action “Export …”. On the left you see either the library tools or your saved inserts, in the middle the top view with the drawing bar, next to it the 3D preview. The inspector on the right has two tabs: “Insert” with the settings of the whole bin and “Selection” with the fields of the selected element. When you select something, it switches to “Selection”; a click on empty space takes you back.

![Empty insert](bild:einsatz_leer)

If the mouse rests for one second on a row of the inspector or a button of the drawing bar, a help card appears with a title, one sentence and a small graphic. From there, <kbd>F1</kbd> jumps to the matching section below.

## Typical workflow {#einsatz_ablauf}

1. “New” starts an empty insert.
2. Drag tools from the list on the left onto the top view or double-click them. If a tool's height is missing, the program asks for it and saves it in the library.
3. With “Auto size”, PasstScho chooses the smallest fitting size. “Arrange” places several tools in a space-saving way.
4. Place finger notches (<kbd>G</kbd>), and texts (<kbd>T</kbd>) or codes (<kbd>D</kbd>) if needed.
5. Under “Pockets”, check offset, chamfer and minimum wall.
6. “Save” (<kbd>Ctrl</kbd>+<kbd>S</kbd>), then “Print …” or “Export …”.

![Insert with the wire stripper](bild:einsatz_zange)

## Left panel: tools or inserts {#einsatzbibliothek}

{{karte:einsatzbibliothek}}

Above the list on the left you switch between “Tools” and “Inserts”. The choice is kept, even after a restart.

“Tools” shows the library for placing in the bin. “Inserts” shows all saved inserts with a small image, name, dimensions and number of tools. Gridfinity bins carry “GF” and their size in units, flat inserts “Flat” and their size in mm. The insert you are editing has a blue background. Long names are shortened; the preview card shows the full name after one second.

Double-clicking an insert opens it, as do <kbd>Enter</kbd> and “Open” at the bottom. If the open insert has unsaved changes, the program asks first. Search and filter apply only to this list; the filter offers the same options as in the Libraries › Inserts tab, plus the type.

## Tools in the top view {#einsatz_werkzeuge}

The top view draws the tool outline in orange and the cutout with offset in green; at offset 0 the tool outline is green as well. Under each outline lies the tool's photo, semi-transparent. <kbd>B</kbd> shows and hides the photos, the “Photos” slider in the “Display” group sets the opacity. A legend at the bottom left names the colors.

You move a selected tool with the mouse or the arrow keys: 1 mm per press, with <kbd>Shift</kbd> 0.1 mm. At the top it has a round rotation handle: dragging rotates it around its center in whole degrees and snaps at multiples of 5°, with <kbd>Shift</kbd> without snapping. <kbd>Ctrl</kbd>+<kbd>D</kbd> duplicates, <kbd>Del</kbd> removes.

Pockets that fall below the minimum wall or stick out of the bin turn red, already while dragging and also in the 3D preview. A badge on the tool and the status bar name the problem. It is not forbidden; the program asks before exporting.

If a tool changes in the library, e.g. through a new photo, the insert asks when opening whether to apply the new version. Tools with an old version show “(old version)”; right-click, “Apply library version” fetches the new one.

## Multiple selection {#einsatz_mehrfachauswahl}

You select several elements with a selection box: drag with the left mouse button on empty space. As in Fusion 360, the direction matters. From left to right the box is solid and selects only what lies completely inside; a tool counts with its pocket including offset. From right to left it is dashed, and touching an element is enough. In the bin with compartments a click still selects the compartment; only dragging opens the box. With <kbd>Shift</kbd> there is no box: dragging from a divider still draws a new one.

Selectable are tools, free finger notches, shapes, texts, codes and pegs. Dividers, compartments, split lines and zones are not included. Whatever is attached to a tool, i.e. lines, zones, codes and attached shapes, notches and texts, moves with the tool.

A box replaces the previous selection, with <kbd>Ctrl</kbd> it adds to it. <kbd>Ctrl</kbd>+click adds a single element or removes it again, also a code or a shape on a tool. <kbd>Ctrl</kbd>+<kbd>A</kbd> selects all.

Dragging a selected element moves the whole selection. If you drag a tool with <kbd>Ctrl</kbd>, it is added and moves along. The selection snaps with its common bounding rectangle, <kbd>Alt</kbd> keeps it free. The arrow keys move by 1 mm, with <kbd>Shift</kbd> by 0.1 mm. <kbd>Del</kbd> removes everything selected, <kbd>Ctrl</kbd>+<kbd>D</kbd> places a copy 10 mm to the lower right and selects it. Each of these actions is one undo step. A click without dragging on a selected element selects only that one.

If several elements are selected and not only tools, the tab “Selection · Multiple” shows the count per type with “Duplicate” and “Remove”, and the right-click menu offers only these two. Rotate, mirror and align are not available for such a selection; the status bar says so. Pegs are only copied together with their pocket or shape. If only tools are selected, everything stays as usual, with rotate, mirror and “Align”.

## Groups {#einsatz_gruppen}

Elements that should always stay together are combined into a group: select them, then <kbd>Ctrl</kbd>+<kbd>G</kbd> or “Group” in the right-click menu. Tools, free finger notches, shapes, texts, codes and pegs can go into a group. Whatever is attached to a tool belongs to it via the tool. The group is saved with the insert.

Every group has a dashed purple frame at 2 mm distance. A click on a member selects the whole group; the frame then becomes solid and thicker. Dragging and the arrow keys move the group as a whole, each in one step. <kbd>Ctrl</kbd>+click adds or removes the whole group. A selection box catches the whole group as soon as it catches one member.

Double-clicking a member takes you into the group: only this element is selected, with its handles and its right-click menu, and you can move it on its own. <kbd>Esc</kbd> or a click beside it selects the whole group again, another click beside it clears the selection.

Groups are flat. If you group a selection that already contains groups, a single new group is created. Each element belongs to at most one group. If only one member is left after removing, the group dissolves. Pegs stay members even when they are currently not visible because the colored floor is not printed “as inlay”; they move with the group. <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>G</kbd> or “Ungroup” dissolves it by hand, the elements stay selected.

<kbd>Del</kbd> removes all members, <kbd>Ctrl</kbd>+<kbd>D</kbd> creates a copy that is again a group. “Arrange” moves a group as a fixed block and does not rotate it. Rotate, mirror and align are not available for groups. A new “Grid …” is a group right away. The frames are only visible in the top view, not in the 3D preview, the export, the PDF or the preview image.

## Cross-section {#querschnitt}

{{karte:querschnitt}}

“Cross-section” in the header of the 3D preview cuts the insert open vertically. In the bar above it you choose “X” or “Y” and move the plane with the slider. While dragging, it snaps to the centers of the magnet holes and pockets; with <kbd>Alt</kbd> held down it moves freely, and the arrow keys move it in steps of 0.1 mm. The field next to it shows the position in mm from the left or front edge, and you can also type it there. The side facing you is removed, the cut face is filled blue. Closed cavities, such as embedded magnets, remain visible in it as holes.

A small window also opens, showing the section to scale on a millimeter grid. Drag it by its header to another place, change its size at the bottom right corner; the mouse wheel zooms, the right mouse button pans the view, and a double-click fits the section again. Under the mouse you see the thickness of the wall, the floor, the floor below an embedded magnet or the ceiling above it. If it is below the minimum wall (wall), 1 mm (floor) or 0.6 mm (below and above the magnet), it is red. Above every cut pocket, a dashed line shows how high the tool sits in it: the highest point of its pocket that it rests on (for example a pedestal; it bridges notches and grooves), plus the height from the library. Next to it is the distance to the top edge: “Protrudes” if it sticks out, “Sunk” if it lies lower, otherwise “flush”; without a height in the library there is no line. “✕” closes the window and turns the cross-section off.

## “Insert” tab {#einsatz_reiter}

The “Insert” tab has the groups “Size and height”, “Colors”, “Base”, “Pockets”, “Overhang and underside”, “Compartments”, “Display”, “Label” and “Tools in the insert”. Each group can be collapsed and then shows a summary in its header.

## Type {#einsatz_bauart}

At the very top of the “Insert” tab you choose the type: “Gridfinity” is the bin with base, grid and dimensions in units. “Flat” is a block with a smooth underside for drawers without a baseplate, with no base, no stacking lip and no overhang. You can switch the type at any time; every change is a step in the history. After “Flat” the size stays as it was. Switching back to Gridfinity rounds up to whole units and to 7 mm steps in height. A bin with compartments stays Gridfinity. What new inserts start with is set in the [Options](16_optionen.md) under “Default for new inserts”.

With “Flat”, “Size and height” shows the outer size in mm. With “auto” it follows from the content plus “Margin” (default 6 mm) and is rounded up to whole mm. “Set as default …” takes over the margin for new inserts. Without the checkmark the size is a target size; the pockets stay where they are. The height is also in mm: at the very bottom is “auto”, which means floor plus deepest pocket, rounded up to whole mm. Below it you see whether the insert fits on the print bed of the default printer, straight or rotated by 90°. If it is larger, a warning appears; you can still export, but then you have to split it in the slicer.

Magnets and screws are also available with “Flat”. The group is then called “Magnets”; the holes sit only in the four corners, each 8 mm from the edge, even on long sides. If the insert is so narrow that two holes side by side would not fit, one sits in the middle in that direction.

## Size and height {#einsatz_groesse}

“Size” is width × depth in units, 1 to 20 each. With “auto” (default), the program chooses the smallest size after every change to the tools and centers the tools. When you move them, they stay where you dragged them as long as they fit in the bin. Entering a dimension by hand switches the automatic off.

“Height” counts in 7 mm units. “auto” takes the smallest height in which the deepest pocket plus floor fits. With a fixed height, the check reports pockets that are too deep.

The header of the 3D preview shows size, outer dimensions and print height.

### Arrange {#anordnen}

{{karte:anordnen}}

With “auto” for the size, “Arrange” looks for the smallest size; otherwise it arranges within the set size. The minimum wall stays between all pockets. Finger notches, shapes and texts on a tool move with it.

If the program finds nothing better, the status bar says “No better arrangement found. The insert is unchanged.” If the tools do not fit at a fixed size, it suggests switching on “Auto size” or increasing the size.

### Stacking lip {#lippe}

{{karte:lippe}}

The lip is 4.4 mm high and, with an overhang, runs to its outer edge. Without a lip the bin is flat on top. This saves some height and material, and raised text on the surface then counts towards the total height. In a drawer with little height, this can make the difference.

Inlays are trimmed to the clear opening of the lip so that they can be inserted from above, see [Colored floor](#zweifarbig).

## Colors {#farben}

{{karte:farben}}

Printing uses two filaments: filament 1 is the main body, filament 2 gets everything that should be colored. The “Colors” group shows this in one place. The settings are the same as in the “Pockets” and “Label” groups and in the [Options](16_optionen.md#optionen_einsatz); what you change here also changes there, and vice versa.

- “Printer” names the default printer and whether it prints in two colors. You choose it in the options; the link below leads there. With a single-color printer, “integrated” is locked, “as inlay” always works.
- “Colored floor”, “Color layer” and “Clearance” as under [Colored floor](#zweifarbig) and [Clearance](#spiel). “Auto pegs” is only in “Pockets”.
- “Text” with “in second color” (only when raised) and “Separate label” as under [Label](#einsatz_beschriftung).
- “Shapes” counts the recessed shapes with a colored floor. “all on” and “all off” switch the “Colored floor” checkbox of all recessed shapes in one step, also in a bin with compartments and in grids. Pedestals get no color layer and are not counted.

The summary in the header reads, for example, “Floor: as inlay · Text: raised, color 2 · 3 shapes colored”; with a single-color printer, “single-color” comes first.

## Base {#einsatz_fuss}

The base is the profile under the bin that engages the baseplate. New inserts have no magnet holes; older files without this setting are still read with magnets.

### Magnet holes {#magnete}

{{karte:magnete}}

The default is Ø 6.5 mm and 2.4 mm depth, suitable for 6 × 2 mm disc magnets. Allowed are Ø 1 to 20 mm and 0.2 to 10 mm depth. The baseplate then needs the variant “with magnet holes”, see [Baseplate](14_grundplatte.md#grundplatte_variante).

> **Rule of thumb:** a drop of glue usually holds the magnets.

Magnet and screw holes do not go together with pegs in the same place. What is dropped in that case is described under [Peg](#zapfen).

### Embedded magnets {#magnete_eingedrueckt}

{{karte:magnete_eingedrueckt}}

Under “Mounting” you choose how the magnets get into the bin: “open from below” as before, glued into open holes, or “embedded”. Then each magnet lies in a closed cavity in the floor. Below it remains “Floor below” (default 0.6 mm), above it a ceiling of at least 0.6 mm. Cavity and ceiling lie on the 0.2 mm layer grid.

The printer has to pause before it prints the ceiling. The line below “Floor below” gives the pause height, and so does the export dialog. PrusaSlicer gets the pause included in the 3MF; it takes effect when you open the file as a project. In Bambu Studio you add the pause by hand in the layer slider of the preview, at the layer with the given height. The height applies to 0.2 mm layers.

**Polarity:** Insert all magnets with the same side facing up. A magnet lying the wrong way round repels its neighbor, and you only notice once the ceiling is closed. The easiest way is to hold the magnets as a stack and slide off the bottom one each time.

With embedded magnets the floor is closed at the bottom. Screw holes are not possible then; the “Screws” switch is locked, but its values are kept and apply again with “open from below”.

### Screw holes {#schrauben}

{{karte:schrauben}}

The default is Ø 3 mm and 6 mm depth. Allowed are Ø 1 to 10 mm and 0.5 to 20 mm depth. To screw the bin down, the baseplate needs the variant “with screw countersinks”.

### Hole pattern {#lochmuster}

{{karte:lochmuster}}

“four per unit” is the usual Gridfinity way. “bin corners only” saves magnets on large bins: a 4 × 3 bin then needs four instead of 48. The selection is gray as long as neither magnet nor screw holes are on.

## Pockets {#einsatz_taschen}

The “Pockets” group applies to all pockets of the insert. “Pocket depth” defaults to “Tool height”, i.e. the height of the tool from the library; the tool then sits flush with the top edge. Below the field you see the tool height the insert works with (the version of the tool in the insert); with several tools of different heights, the smallest and the largest. In the “Selection” tab, the height of the selected tool appears below its depth, so even after a change you can see what it actually needs. If the library now has a different height, it follows, for example “Tool height 10.0 mm · Library 14.0 mm”; if the tool was deleted there, it says “not in the library”. Depth and offset can be overridden per tool in the “Selection” tab; own values appear bold and blue in the “Tools in the insert” list, and “Reset to default” resets them.

### Floor {#boden}

{{karte:boden}}

The default is 2 mm, allowed 0.4 to 20 mm. More floor makes the bin stiffer and heavier.

### Offset {#offset}

{{karte:offset}}

The default is 0.5 mm per side, allowed 0 to 5 mm.

![Offset all around between tool and pocket wall, top view](bild:offset)

> **Rule of thumb:** for smooth metal tools, 0.5 to 1 mm is usually enough. Soft handles or an inaccurate photo need more. If in doubt, try a small test print or the [PDF 1:1](15_export_drucken.md#export_pdf) to lay the tool on.

You change the offset per tool in the “Selection” tab under “Pocket of this tool”.

### Chamfer {#fase}

{{karte:fase}}

The default is 0.5 mm, allowed 0 to 3 mm, at an angle of 45°. 0 means no chamfer. You can set an own value per opening: click the edge in the top view or the 3D preview, <kbd>Ctrl</kbd> selects several. The “Selection” tab then shows “Chamfer of the opening”, and “Reset to default” discards the own value. The right-click menu of an edge has “Chamfer …” and “Reset chamfer to default”.

If the wall is shallower than the chamfer, the program limits the chamfer and says so in the check.

### Minimum wall {#steg}

{{karte:steg}}

The default is 2 mm, allowed 0 to 10 mm.

> **Rule of thumb:** below about 1.2 mm, walls become thin when printed and break easily. This depends on nozzle and material.

The minimum wall also applies when arranging and snapping: two pockets snap to each other at the distance of the wall, not on contact.

### Colored floor {#zweifarbig}

{{karte:zweifarbig}}

The selection has three levels:

- “off”: no colored floor.
- “integrated”: The second nozzle prints the color layer in the bin. This only works with a two-color default printer; with a single-color one the level is locked, and the reason is shown on the entry.
- “as inlay”: The color layer becomes a separate part. The bin gets a recess of the layer thickness there; you print the inlay separately and insert it. This works with any printer.

“Color layer” is the thickness, 0.2 to 3 mm, default 0.6 mm. The layer lies in the floors of the tool pockets including their zones. Finger notches stay in the base color. A shape only gets the color layer if the “Colored floor” checkbox is checked in its properties, e.g. the circle for a socket.

The setting applies to all inserts; the same one is in the [Options](16_optionen.md#optionen_einsatz) and in the “Standard bin” dialog.

About the inlays:

- Areas that touch form one part. If colored areas lie at different floor heights, e.g. due to zones or deeper shapes, each height gets its own flat inlay.
- The inlay is printed upside down, with the visible side on the bed.
- Small remnants into which a 2 mm circle does not fit stay in the base color.
- Texts and codes in the colored floor go into the inlay. With “two-color filled”, the inlay gets two colors: the text sits flush in it in the base color, which needs a printer with two colors. With “recessed”, the text is recessed into the inlay from the visible side, at most color layer − 0.2 mm. If the color layer is thinner than 0.4 mm, the text is cut out. Raised text is cut out as before.
- As STL or STEP, a two-color inlay is single-color, with the text recessed in it.
- Export and printing write inlays to a second file, see [Inlays and labels](15_export_drucken.md#export_einlagen).

### Tool line {#werkzeuglinie}

If a tool in the library has a line layer, for example the real outline under a rubber-band pocket, the insert prints this outline as a line into the integrated colored floor of the pocket. The three rows are in the “Pockets” group below “Clearance” and are only visible in expert mode:

- “Tool line” turns the line on or off for all tools with a line layer, default on. Next to it on the right, it says how many tools in the insert have a line layer.
- “Width” is the width of the line, default 1.0 mm.
- “Distance” is the inward inset from the line outline, default 1.0 mm, minimum 0.1 mm. An inset that the line layer already has in Capture is added: measured from the tool edge, the line lies inside by the inset of the line layer plus the distance.

How it is printed:

- “integrated”: the line is cut out of the color layer and filled flush in the base color, like text in the colored floor.
- “as inlay” and “off”: no line. The inlay stays one piece, the rows are gray, the values stay.

Between the two sides of the line there is always at least one line width of color. Where the tool is too narrow for that (below twice the distance plus three times the width, 5 mm with the default values), the line is missing. At a tip, the two sides meet in a small arc. Leftover pieces shorter than 3 mm are dropped; a piece that runs across a zone boundary counts as a whole. If the pocket has zones or shapes with a colored floor at a different height, the line lies there too, each on its own floor. Anything beyond the colored floor is cut off, and text or code in the floor interrupts the line.

In the top view a thin lime green stroke marks its center; in the 3D preview it is in the base color, as it will be printed. Per tool, switch, width and distance can be changed under “Pocket of this tool” in the “Selection” tab; custom values are bold, “Reset to default” takes them back. If the width is smaller than the printer's minimum module, a yellow notice appears. It is printed anyway. For this, the drawing (DXF, SVG, PDF) has the layer “Linie” with the edges of the line. Without an integrated colored floor, it shows the line outline of the tool for information.

### Clearance {#spiel}

{{karte:spiel}}

The clearance applies per side: 0 to 0.5 mm, default 0.1 mm. The hole for a peg is Ø 2 mm plus twice the clearance. The field is only available with “as inlay” or “Separate label”, otherwise gray.

> **Rule of thumb:** if the inlay jams after the first print, try 0.15 or 0.2 mm. If it falls out, less clearance or a peg helps.

## Overhang and underside {#einsatz_ueberstand}

### Overhang {#ueberstand}

{{karte:ueberstand}}

The overhang is 0 to 41 mm per side, i.e. less than one unit; more would be a larger bin. It is meant for drawers whose edge does not come out in whole units: the insert then fills the rest next to the grid.

Under each overhang you choose the “Underside”:

- “base” (default) continues the base pattern in the grid and cuts it off straight 0.25 mm before the edge. This way the insert sits in a partial cell of the baseplate.
- “flat” ends at the height of the baseplate, e.g. above a free section. It needs supports when printing.

Above the base the overhang is solid, and pockets in it have the full depth. In the planner, “Suggest overhang …” suggests the matching value, see [Drawer](13_schublade.md#schublade_ueberstand). Export files carry “_Ueberstand” in their name.

## Compartments and standard bin {#einsatz_faecher}

“Standard bin …” in the action bar creates a new bin. The dialog asks for the type, size (1 to 20 units), height, compartments, stacking lip, holes, overhang and “Colored floor”.

- Type “Compartments”: a hollow bin with dividers, e.g. for screws or small parts. It does not take tools or finger notches, but it does take shapes, texts, codes and pegs, see [Shapes, texts and codes in a compartment](#form_hoehe).
- Type “solid”: a solid insert with fixed size and height. You place tools from the library, shapes and grids in it, e.g. holes for bits.

For a bin with compartments, the top view shows the dividers and the clear size in each compartment. A click selects a divider including the aligned segments, <kbd>Ctrl</kbd>+click only the clicked segment. Dragging moves the divider; it snaps to equal division and to the line of other dividers, with <kbd>Alt</kbd> freely in whole mm. A double-click or “Divider position …” asks for the clear width. <kbd>Del</kbd> removes the selected divider. “Vertical divider” and “Horizontal divider” in the “Compartments” group place a new divider in the compartment with a click.

### Split into equal compartments {#faecher}

{{karte:faecher}}

“Split equally …” in the “Compartments” group asks for x × y, 1 to 10 each. If you have changed dividers by hand, the program asks first. No compartment becomes narrower than 5 mm. For an insert without compartments, the group only shows a hint to “Standard bin …”.

### Divider thickness {#trennwand}

{{karte:trennwand}}

The “Dividers” row in the “Standard bin …” dialog, in “Split equally …” and in the “Compartments” group sets the thickness of all dividers, 0.8 to 3.0 mm, default 1.2 mm. The dividers stay on their center line, and the compartments get narrower accordingly; evenly split compartments are split evenly again with the new thickness. “Set as default …” on a bin with compartments makes thickness and radius the default for new standard bins.

### Divider radius {#wandradius}

{{karte:wandradius}}

The radius next to it rounds the vertical edges wherever two dividers meet or a divider meets the outer wall, 0 to 10 mm. Towards the floor the edge stays sharp, and the corners of the interior keep their rounding. A narrow compartment takes at most half its clear width; there the program builds the smaller radius and says so in yellow.

### Shapes, texts and codes in a compartment {#form_hoehe}

{{karte:form_hoehe}}

In a bin with compartments you place circle, rectangle, slot, hexagon, “Grid …”, text, code and peg as in a solid bin, also via a right-click in the compartment. “Grid …” places the grid centered in the selected compartment. Finger notch, split line and tools from the library stay locked.

The “Height” of a shape counts from the compartment floor: negative recessed, positive raised as a pedestal. A recess only goes into the compartment floor, 0.8 mm remain below it, with “Colored floor” below the color layer. Above a magnet or screw hole the 0.8 mm count from its top; if no room remains, the shape is not built. A pedestal reaches at most up to the top edge of the dividers. Anything more is limited, and a yellow hint names the floor needed. Texts and codes lie on the compartment floor in the style of the insert, with the same limit; in a colored floor they go into the inlay. A code carries the name of the insert.

Each element lies entirely in one compartment. A pedestal may touch a divider and merges with it, at most up to the middle of the divider. It must not lie on the ramp of a scoop either. Otherwise the element is shown with red dashes and is not built, already while dragging; the reason is shown in the status bar and on the selection page. If you move dividers or split anew, the elements stay where they are. When moved, they also snap to the center and edge of the compartment.

### Scoop {#scoop}

{{karte:scoop}}

A scoop is a rounded ramp between the compartment floor and a compartment wall. You push small parts such as screws out of the compartment over it with your finger instead of scraping them out of the corner. Right-click in the compartment, then “Scoop”: wall front, back, left or right; “No scoop” turns it off, “Radius …” asks for the radius. The same works on the “Compartment” page in the “Selection” tab.

The radius is 10 mm unless you change it, at least 3 mm. It does not get higher than the compartment or wider than half the compartment width across the wall: then the program builds the smaller radius and names the reason in yellow. If less than 3 mm remain, the scoop is left out.

If you split a compartment with a scoop by hand, the half at the scoop wall keeps it; if the new divider runs across the scoop wall, both halves keep it. “Split equally …” removes all scoops and asks first. Nothing may lie on the ramp: a peg there is left out, shapes, texts and codes are shown with red dashes and not built. With a colored floor there is no color layer under the ramp, the inlay ends at its foot.

A recessed rectangle can also get a scoop, in a solid bin free or on a pocket, and in a bin with compartments: on the “Shape” page in the “Selection” tab in the “Scoop” row, or by right-clicking the rectangle. The wall is one side of the rectangle, “front” being the side that is at the front without rotation; if you rotate the rectangle, the ramp rotates with it. The radius does not get higher than the depth of the shape (on a pocket: than the step below the pocket floor) or wider than half its width across the wall. The chamfer of the opening also runs around the scoop side; in return the ramp ends just below the chamfer, and if it lacks more than 1 mm, a yellow hint says so. The colored floor of the shape ends before the ramp. If you set the rectangle to raised, the scoop stays saved but is not built; “none” turns it off. Circle, slot and hexagon have none.

## Label {#einsatz_beschriftung}

The “Label” group sets the style of all texts and codes of the insert:

- “recessed”: depth 0.2 to 3 mm.
- “two-color filled (flush)”: The text is filled with the second color and ends flush. In the 3MF it is a separate part “Color”.
- “raised”: height 0.2 to 2 mm, optionally “in second color”.

A new insert starts with “two-color filled (flush)” and 0.2 mm, with a single-color default printer with “recessed” and 0.6 mm. If the space above the base is not enough for the full depth, a yellow hint says what it is limited to.

You place the texts and codes themselves with the drawing bar, see [Text](#text) and [Code](#code).

### Separate label {#label_separat}

{{karte:label_separat}}

The bin gets a flat pocket per text or code, 1.2 mm deep, with rounded corners and a 1 mm margin around the text. The label is a small plate, smaller than the pocket by the clearance, flush with the top of the bin. The text is raised on it by the set depth.

On a single-color printer, the label gets a color change where the text begins. On a two-color printer, plate and text use the two filaments. Labels and inlays go into the same second file, see [Inlays and labels](15_export_drucken.md#export_einlagen).

“Separate label” is independent of the colored floor. It is worthwhile, for example, if you want the text in a different color but only have a single-color printer.

### Set as default {#einsatz_standard}

{{karte:einsatz_standard}}

The “Set as default …” button is below the “Label” group, and also in the right-click menu of the empty top view. It opens a dialog with one checkbox per setting: stacking lip, holes, floor, pocket depth, offset, chamfer, minimum wall, font and “Separate label”. Each row shows the value, and below it “previously …” if the default was different. “All” and “None” toggle the checkboxes together, “Apply” makes only the checked ones the default.

New inserts, “New insert from capture” and standard bins start with it. Saved inserts do not change. For a bin with compartments, only lip, holes, floor and dividers are available; without compartments the dividers are locked. “Reset default …” in the [Options](16_optionen.md#optionen_einsatz) restores the built-in default.

## “Selection” tab {#einsatz_auswahl}

The “Selection” tab shows the fields of the selected element: tool, finger notch, shape, zone, split line, text, code, peg, divider or the edge of an opening. For a tool these are position, rotation, “Mirror”, “Pocket of this tool” with depth, offset and, for a tool with a line layer, the [tool line](#werkzeuglinie), “Save as tool default”, “Duplicate” and “Remove”.

“Save as tool default” writes the shapes, split lines, zones and texts of this tool to the library. The next time you place it, they come along as a copy. An existing default is replaced after confirmation.

### Position {#lage}

{{karte:lage}}

“Position x” and “Position y” are accurate to 0.1 mm, x to the right, y upwards. The arrow keys move by 1 mm, with <kbd>Shift</kbd> by 0.1 mm. If several tools are selected, the right-click menu has an “Align” submenu, see [Grid and alignment](#einsatz_rastung).

### Rotation {#drehung}

{{karte:drehung}}

The “Rotation” field shows the angle in degrees, counterclockwise. The buttons “↺ 90°” and “↻ 90°” rotate by 90°. With the rotation handle in the top view, the tool rotates in whole degrees and snaps at multiples of 5°, with <kbd>Shift</kbd> without snapping. Shapes, texts, lines and zones on the tool rotate with it.

### Mirror {#spiegeln}

{{karte:spiegeln}}

The photo shows the tool from above. If it lies in the drawer with the other side up, e.g. pliers with a bent handle, the pocket must be mirrored. Arrange never mirrors on its own.

## Drawing bar {#einsatz_zeichenleiste}

The drawing bar stands vertically at the top left of the top view: “Select”, “Finger notch”, circle, rectangle, slot, hexagon, “Grid …”, “Split”, “Text”, “Code” and, only with “as inlay”, “Peg”. A second click on the same button or <kbd>Esc</kbd> ends the tool. While one is active, its steps are shown in the status bar.

If a drawing tool is active and a handle is under the mouse, the handle takes precedence: dragging rotates or moves instead of creating a new element.

### Finger notch (G) {#griffmulde}

{{karte:griffmulde}}

Dragging creates an elongated notch from A to B, a click places a round one. The “Selection” tab has “Width”, “Length” (0 means round), “Angle”, “Depth” and “Rounding”. The depth defaults to “as pocket”; set freely, it goes down to just above the floor. “Reset” takes the pocket depth again. An elongated notch has a rotation handle that rotates it around its center.

A notch on a tool moves with it. If a wall next to the notch remains narrower than twice the rounding, the program removes it straight in the body, as the top view shows. Notches stay in the base color in the colored floor.

### Circle (K) {#kreis}

{{karte:kreis}}

A click places Ø 10 mm. For many identical holes, e.g. bits, “Grid …” is more convenient: in one step it creates columns × rows of identical shapes, with clearance and wall in between. Preset are ten 6.35 mm hexagons for 1/4" bits. The new grid is a [group](#einsatz_gruppen) that you can ungroup if needed.

For all shapes: if the center lies over a tool, the shape is attached to it and moves with it. Its “Relative height” then counts from the pocket floor, negative deeper, positive as a pedestal. Without a tool underneath, the shape is free, counts from the top edge, gets the chamfer at the top and only goes down. In a bin with compartments it counts from the compartment floor and may also be raised, see [Shapes, texts and codes in a compartment](#form_hoehe). The top view colors shapes by depth. If a shape reaches too deep or a pedestal goes above the top edge, it is limited and shown with yellow dashes.

The handle in the center moves, the one at the corner changes the size, the knob above rotates in whole degrees and snaps at multiples of 5° (<kbd>Shift</kbd> without snapping).

### Rectangle (E) {#rechteck}

{{karte:rechteck}}

You draw it from corner to corner, a click places 20 × 10 mm. The “Selection” tab shows the dimensions to 0.1 mm, “Corners” (corner radius, at most half the shorter side), “Equal sides”, rotation and height. A rectangle on a tool is suitable, for example, for the square drive of a ratchet that sits deeper than the rest.

### Slot (O) {#langloch}

{{karte:langloch}}

You draw it from corner to corner, a click places 20 × 8 mm. The ends are always semicircular. It rotates like the rectangle.

### Hexagon (H) {#sechskant}

{{karte:sechskant}}

You draw it from the center to the flat, a click places 6.35 mm across flats for 1/4" bits. The dimension is across flats (AF), the flats are on the left and right. For a bit holder, add some clearance in the grid dialog; the default is 0.2 mm, i.e. 6.55 mm.

### Split line (L) {#schnitt}

{{karte:schnitt}}

Clicks place points; double-click, <kbd>Enter</kbd> or right-click ends the line, <kbd>Esc</kbd> cancels. Right-dragging still pans the view meanwhile.

The points snap to the corners of the green cutout outline and to the start, middle and end of arcs. Segments that deviate at most 2° from horizontal or vertical are aligned; a badge shows e.g. “horizontal · 45 mm”. <kbd>Alt</kbd> switches snapping and alignment off. An end inside the pocket continues straight in the calculation up to the first edge. If the line does not reach the pocket, it stays red and dashed and has no effect.

After that, a click on a part of the pocket selects it as a zone. The “Selection” tab then shows “Relative height”: positive as a higher support, e.g. for a handle, negative deeper. Shapes take precedence over zones. Lines and zones move with the tool. <kbd>Esc</kbd> goes back from the zone to the tool, <kbd>Del</kbd> removes line or zone.

### Text (T) {#text}

{{karte:text}}

A new text carries the name of the nearest tool, and the text field has focus right away with the content selected. At most two lines; <kbd>Ctrl</kbd>+<kbd>Enter</kbd> applies. “Cap height” goes from 4 to 20 mm. With the rotation handle, the text rotates in 15° steps, with <kbd>Alt</kbd> or <kbd>Shift</kbd> freely.

“Font” chooses an installed TrueType or OpenType font per text; the default is Atkinson Hyperlegible Bold. The list is built the first time it is opened and takes a few seconds for that. If a font is missing on the computer, it is shown as “Name (missing)”, and Atkinson is used instead.

How the text is printed is described under [Label](#einsatz_beschriftung). If a text lies over an edge between two levels, characters are dropped; the check says how many.

### Code (D) {#code}

{{karte:code}}

The code carries manufacturer and part number from the tool's catalog, one line per field. Without catalog data it stays empty, and the check names the missing field. A phone camera reads the printed code.

The edge is set to “auto”: the smallest that the content and the printer's minimum module allow, 5 to 60 mm. Changing it by hand switches this off. If the code is too small for the minimum module, it turns red and the check names the required size. You set the minimum module per printer in the [Options](16_optionen.md#optionen_drucker), default 1.0 mm.

### Peg (Z) {#zapfen}

{{karte:zapfen}}

The “Peg” tool exists only with “Colored floor: as inlay”. A peg is Ø 2 mm and 1 mm high; underneath it, the bin gets a hole, Ø 2 mm plus twice the clearance, 1.2 mm deep. In a bin with compartments, the tool is also in the right-click menu of a compartment. A click only places a peg where it is allowed; otherwise it places nothing, and the status bar names the reason. The mode stays active until <kbd>Esc</kbd>.

“Auto pegs” in the “Pockets” group places two pegs per inlay as far apart as possible and replaces the existing ones. For very small inlays, one goes in the middle or none.

A peg is allowed if its hole lies completely in a colored area inside the stacking lip. It is dropped if the hole hits a magnet or screw hole or recessed or cut-out text, or if too little floor remains underneath. Under two-color filled text it may sit. The top view then shows it red and dashed, and a click on it names the reason. If it sits close to the edge of the inlay, a hint appears.

You move pegs like other elements, <kbd>Del</kbd> removes them. With a different level of the colored floor they are hidden, not deleted.

## Grid and alignment {#einsatz_rastung}

Tools, shapes, texts, codes, finger notches and pegs snap when moved and created, not while you hold the <kbd>Alt</kbd> key. The reference is the bounding rectangle of the element, for a tool the pocket with offset.

The bar below the top view has four switches with icons. While dragging, a green dashed line shows what the element is currently snapping to: a circle at a center, a square at an edge. If all switches are off, everything is free. The settings apply per computer. In a bin with compartments, the center also snaps to the compartment center (with “Center lines”), the edges to the compartment edge (with “Alignment guides”).

If several tools are selected, the right-click menu has an “Align” submenu with “Align left”, “Align right”, “Align top”, “Align bottom”, “Centers on one horizontal line”, “Centers on one vertical line” and, from three tools on, “Distribute horizontally” and “Distribute vertically”. Each is one step for <kbd>Ctrl</kbd>+<kbd>Z</kbd>.

### Grid {#rast_raster}

{{karte:rast_raster}}

You can choose 1, 2, 2.5, 5 and 10 mm as well as 42/2, 42/3, 42/4 and 42/6, default 5 mm. With the grid on, the top view shows it as fine dots, and the center always jumps to the nearest dot. Alignment guides, center lines and spacing take precedence if they are at most half a grid step away. x and y snap independently.

The size handle of a shape places the edge on a grid line as long as the shape is rotated by a multiple of 90°. For circle and hexagon, diameter and across flats go in grid steps, with <kbd>Shift</kbd> in 0.5 mm.

### Alignment guides {#rast_fluchten}

{{karte:rast_fluchten}}

An alignment guide takes effect as soon as the edge or center is at most 8 pixels away on the screen. Two pockets keep the minimum wall in the process. The edge of the bin is not a snapping type. Alignment guides stay available with “Auto size” too.

### Center lines {#rast_mitte}

{{karte:rast_mitte}}

Useful for placing a single tool or a text exactly in the center. With an overhang, the center lines lie in the middle of the base area, not of the whole bin.

### Equal spacing {#rast_abstaende}

{{karte:rast_abstaende}}

Good for a row of screwdrivers: you set the first gap by hand, the next ones snap to the same value. For a finished row, “Distribute horizontally” in the right-click menu is faster. Equal spacing stays available with “Auto size” too.

## 3D preview {#einsatz_vorschau}

The 3D preview shows the finished bin and follows a change after about 0.1 to 0.5 s; on the first start it takes a few seconds longer. An insert with an overhang takes longer after a new size.

![3D preview](bild:einsatz_3d)

The left mouse button rotates, the mouse wheel zooms, the right mouse button pans. Double-click or “Reset” in the header shows the start view again. A click on an edge selects the opening, e.g. for an own chamfer. The “Show 3D preview” switch in the action bar hides the preview; the top view then gets the full width, and nothing is calculated.

Pocket floors are colored by depth, inlays and labels in the second color.

## Saving, opening, importing {#einsatz_speichern}

“Save” (<kbd>Ctrl</kbd>+<kbd>S</kbd>) stores the insert as JSON in the `Einsätze` folder of the main folder, with a preview image and a STEP file next to it. “Open …” loads an insert from there. “Import …” copies an insert file from outside into the folder and opens it.

If you close the program with an unsaved insert, it asks “Save”, “Discard” or “Cancel”. <kbd>Ctrl</kbd>+<kbd>Z</kbd> undoes every step in the insert.

Printing and exporting are described in [Export and printing](15_export_drucken.md).
