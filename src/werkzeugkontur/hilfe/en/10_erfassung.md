# Capture

In Capture, a photo becomes the true-to-size outline of one or more tools. You add the outline to the library, place it directly in a new insert or export it as DXF or SVG, e.g. for Fusion 360.

Page layout: The photo is in the middle, to its left the toolbar with “Pointer”, “Brush”, “Measure”, “Outline” and “Mirror”. On the right, the inspector guides you through three steps, “Scale”, “Detection” and “Outline”; below them is the list “TOOLS IN IMAGE” and at the very bottom the footer with adding and export.

A typical workflow:

1. “Open image” (<kbd>Ctrl</kbd>+<kbd>O</kbd>) or drag a jpg or png photo onto the area.
2. In the “Scale” step, check the reference.
3. In the “Detection” step, check that all tools are fully highlighted in orange.
4. In the “Outline” step, adjust the outline.
5. Enter names and “Add to library”.

![Empty Capture](bild:erfassung_start)

## Opening a photo {#erfassung_oeffnen}

Without an image, Capture shows the area “Open a photo of a tool” with the “Open image” button. You can also drag a photo onto it from Explorer. You can choose the reference beforehand; “Detection” and “Outline” are locked until the first image.

After opening, PasstScho probes the sensitivity for this image and sets it itself. This takes a little over a second, and the status bar shows the value. After that, detection recalculates live with every change: rough first, and fine 300 ms after you stop moving anything. Until then, “· rough” appears after the values.

## Scale and reference {#erfassung_massstab}

In the “Scale” step, “Reference” determines where scale and perspective correction come from.

![“Scale” step](bild:erfassung_bezug)

### Reference {#erfassung_bezug}

{{karte:erfassung_bezug}}

“A4 sheet (white)”: Scale and perspective come from the four sheet corners. The whole sheet must be in the image. A slightly angled shot is straightened in the process.

“Calibration square, no perspective correction”: Only the scale comes from the square, the photo stays as it is. This fits when the sheet is not fully in the image, as in the example with the wire stripper. The photo must then be taken straight from above.

“Custom scale”: The scale comes from a line that you drag across a ruler in the image. See [Custom scale](#eigener_massstab).

### Square nominal size {#erfassung_sollmass}

{{karte:erfassung_sollmass}}

The default is 50 mm. With the calibration square, the nominal size determines the scale; with A4 it is only the comparison value for the check.

Reference and nominal size belong to the photo. “Reset all” leaves them unchanged.

### Calibration square as a check {#erfassung_kontrolle}

{{karte:erfassung_kontrolle}}

The switch is called “Measure calibration square as a check”. It is useful with the A4 reference or the custom scale when a square is also in the image. With the reference “Calibration square, no perspective correction” it is always on and locked, since there the square provides the scale.

### Custom scale {#eigener_massstab}

{{karte:eigener_massstab}}

Use the custom scale when there is no calibration square at hand and the sheet corners do not fit in the image, but you have a ruler or tape measure. How the photo should look for this is described under [Ruler for the custom scale](03_fotografieren.md#foto_lineal).

Here is how:

1. Under “Reference”, choose “Custom scale”. The measuring tool starts in “Reference line” mode.
2. In the image, drag a line across the ruler, from one graduation mark to another, as far apart as possible.
3. In the “Scale” step, enter the real length in mm under “Line length”, e.g. 200 mm.

![Reference line diagonally across the calibration square, with magnifier at the endpoint](bild:massstab_eigener)

The line stays in the image in its own color. You can move its endpoints; while dragging, a magnifier with crosshairs appears next to the mouse pointer. The arrow keys move the selected endpoint by one pixel. Every change recalculates the scale and is one step for <kbd>Ctrl</kbd>+<kbd>Z</kbd>.

On accuracy: The program shows the uncertainty in percent, calculated from an error of one pixel relative to the line length. If the line is shorter than a third of the image width, a hint suggests a longer one. An example: at 2000 pixels over 200 mm, one pixel is 0.05% of the length; at 200 pixels it is already 0.5%, i.e. 1 mm over 200 mm.

Limits: The custom scale applies equally in x and y. It does not correct perspective or rotate anything, so the photo must be taken straight from above. Detection still needs a light background. If a calibration square is also in the image, it shows its size and the deviation as a check.

Line and length belong to the photo, like the nominal size of the square. They are in the history, are back when you [recapture](#erfassung_neu_erfassen) and stay with “Reset all”.

If you have already dragged a line across the ruler with “Measure”, there is another way: right-click the measurement line, “Use as reference line …”. This switches to “Custom scale” and asks for the length.

## Detection {#erfassung_erkennung}

The “Detection” step separates the tools from the paper. The header shows how many objects were found. Detected tools are highlighted in orange in the image.

![Detected wire stripper](bild:erfassung_erkannt)

“Detect (F5)”: Calculates fine immediately. This is rarely needed, because the sliders recalculate on their own.

### Sensitivity {#erfassung_empfindlichkeit}

{{karte:erfassung_empfindlichkeit}}

Set high, weak edges and dark gray or slightly colored areas also count as tool; set low, only clear edges and almost black areas. PasstScho finds the starting value when the image is opened: it tries the slider across its range and takes the middle of the range in which the number and area of the tools hardly change. After that, only you change it.

### Advanced settings {#erfassung_erweitert}

Under “Advanced settings” (collapsed) are the less common sliders: “Close gaps”, “Brightness range as tool”, “Output inner outlines (holes)” and “Apply settings to all objects”.

### Close gaps {#erfassung_luecken}

{{karte:erfassung_luecken}}

Detection floods the paper from the edge; whatever the flood does not reach is tool. If the edge of a tool has a gap, e.g. because a reflection is as bright as paper, the flood runs in and the piece is missing. The slider closes such gaps up to the set width, at “off” not at all.

### Brightness range as tool {#erfassung_helligkeit}

{{karte:erfassung_helligkeit}}

The bar goes from black to 110% of the paper brightness. **Rule of thumb:** chrome is usually at 50 to 80%, black handles below 30%, shadows and reflections above 80%. Dragging the handles sets the limits, dragging within the band moves the range. More convenient is the “Eyedropper” button in the “Range” line: in the image, hold the mouse button and stroke over the area that should be included, and the range adjusts. <kbd>Esc</kbd> cancels.

### Output inner outlines (holes) {#erfassung_innen}

{{karte:erfassung_innen}}

To detection, a hole looks like paper, but so does a bright display. That is why this is a switch and not automatic.

### Apply settings to all objects {#erfassung_uebertragen}

{{karte:erfassung_uebertragen}}

The button is available when a tool is selected and at least two are detected. One click is one step in the history.

### Sliders per tool {#erfassung_eigene_regler}

Without a selection, the sliders under “Detection” and “Outline” apply to all tools. If you click a tool, they apply only to that one. The step title then names it, e.g. “Detection (Pliers, own sliders)”, and the card in the list shows “· own sliders”. This way a shiny screwdriver gets a different brightness range than the pliers next to it.

### Brush {#erfassung_pinsel}

{{karte:erfassung_pinsel}}

Choose the “Brush” on the left (<kbd>B</kbd>). “Show corrections” in the bar below the image shows the strokes semi-transparent.

The brush strokes are saved as `Name.korrektur.png` next to the photo and loaded again the next time it is opened.

#### Brush size {#erfassung_pinselgroesse}

{{karte:erfassung_pinselgroesse}}

The slider is at the top left above the image while the brush is selected, and goes from 0.2 to 4 mm.

## Outline {#erfassung_kontur}

The “Outline” step turns the detected area into the outline that later becomes the pocket.

![Finished outline](bild:erfassung_kontur)

### Simplify outline {#erfassung_umriss}

{{karte:erfassung_umriss}}

The default is 5 mm, at most 60 mm. The outline is filled wherever a disc of this width cannot get in from the outside; protrusions stay. Parts closer together than the value get a shared outline. This turns a set of hex keys into one outline without the gaps in between.

### Tolerance {#erfassung_toleranz}

{{karte:erfassung_toleranz}}

The default is 0.5 mm, the slider goes up to 2 mm. Smaller values produce very many points.

### Offset {#erfassung_offset}

{{karte:erfassung_offset}}

The offset goes up to 2 mm and affects the export, e.g. for your own CAD models. Inner outlines get smaller by the same value. Only an outline adjusted in fine-tuning is added to the library as it is, including the offset that applied at the time; the library shows it as a “Hand-drawn outline”.

### Display {#erfassung_darstellung}

{{karte:erfassung_darstellung}}

“Geometry” is the default: shafts become a line, handles and curves become arcs. At corners, the geometry can deviate by up to twice the tolerance. While you drag a slider, the preview temporarily shows the polygon.

## Toolbar and mouse {#erfassung_werkzeugleiste}

To the left of the image are five tools: “Pointer” (<kbd>V</kbd>), “Brush” (<kbd>B</kbd>, see [Brush](#erfassung_pinsel)), “Measure” (<kbd>M</kbd>), “Outline” (<kbd>F</kbd>, for fine-tuning) and “Mirror” (<kbd>S</kbd>, the symmetry mode, see [Symmetry](#erfassung_symmetrie)).

The mouse wheel zooms around the spot under the mouse pointer, dragging with the right mouse button pans the image. A click on the percentage at the bottom fits the whole image.

### Pointer {#erfassung_zeiger}

{{karte:erfassung_zeiger}}

Dragging pans the image. A click on the paper clears the selection.

### Measure {#erfassung_messen}

{{karte:erfassung_messen}}

Several lines stay in place, also when recalculating. The menu on a line offers “Remove measurement” and “Use as reference line …”, see [Custom scale](#eigener_massstab). Measurements are not in the history.

### Fine-tuning {#erfassung_feinschliff}

{{karte:erfassung_feinschliff}}

As the last step before adding to the library, you can trace the outline by hand. Choose “Outline” (<kbd>F</kbd>) and click the tool. A marker then sits on every corner point:

- Dragging a marker moves the point.
- Double-clicking the line adds a point.
- Right-clicking a marker removes it.

A piece of the outline can also be bent into a circular arc. When you move the mouse over the line, a diamond appears in the middle of the piece. Drag it, and the arc runs through the start, the mouse pointer and the end of the piece, up to a semicircle at most. The radius is shown next to the diamond and in the status bar. Close to the straight connection, the piece snaps back to a straight line. If the arc joins the piece before or after it without a kink, it snaps there, and a green ring marks the point. Hold <kbd>Alt</kbd> and nothing snaps; <kbd>Esc</kbd> cancels the bending. Right-clicking the diamond makes the arc straight again. On a mirrored tool the counterpart bends along; a piece across the axis stays symmetric. If a piece ends on the axis, it can only be bent so far that the arc touches the axis.

The adjusted outline stays even if you change sliders afterwards. “Reset outline” above the image takes the calculated one again. “Done” or <kbd>Esc</kbd> ends fine-tuning.

### Symmetry {#erfassung_symmetrie}

{{karte:erfassung_symmetrie}}

Pliers, screwdrivers and wrenches are usually mirror-symmetric. A shadow or a reflection on one side, however, often distorts the detected outline only there. With “Mirror” (<kbd>S</kbd>) you edit only one half, the other is created as its mirror image.

- Click the tool. The program looks for the axis at which the outline and its mirror image overlap best. From about 90 % overlap it appears dashed as a suggestion.
- A click on the dashed axis accepts it. Nothing is ever mirrored on its own.
- If the suggestion does not fit, draw your own axis with two clicks. Close to horizontal or vertical (from 1.5° deviation) it snaps to 0° or 90°, passing just beside the centroid it runs through it. Hold <kbd>Alt</kbd> while dragging to keep the axis free of this snapping. You can drag the end points afterwards; the other end point stays where it is. Snapping then only rotates the axis about it: to 0° or 90°, otherwise through the centroid. Drag the line itself (pointer turns into a hand) to move the axis in parallel, angle and length stay; it also snaps to the centroid then, <kbd>Alt</kbd> turns that off.

The working side is the half whose outline lies better on real image edges; the other half is drawn dashed in violet. Brush and fine-tuning work on the working side as usual. If you paint on the mirrored side, the stroke lands mirrored on the working side. The eraser erases on both sides at once. In fine-tuning the mirror point moves along, points on the axis stay on it. If one end is slightly skewed to the axis, it becomes a shallow V with a point on the axis. Right-clicking this point in fine-tuning removes it, then the end is straight. If the axis cuts the outline several times, the largest piece counts; if noticeable area is lost, a warning appears. After the offset the finished outline is exactly symmetric, inner outlines stay as detected.

“Swap side” takes the other half as the working side. After fine-tuning this is no longer possible, since the outline is already symmetric; first “Reset outline”. “Release mirroring” keeps the mirrored outline as a free outline (“by hand”) and removes the axis. Both are in the tool's right-click menu and below the tool list. Every action is a step in the history; “Done” or <kbd>Esc</kbd> ends the mode. The axis stays with the tool, also in the library: when you continue editing, it is mirrored again.

## Tool list {#erfassung_liste}

“TOOLS IN IMAGE” shows each detected tool as a card with checkbox, dimensions and Gridfinity size. The checkbox determines whether it is exported and added; deselected cards are pale and show “not in export”. The selected card has a name field (<kbd>F2</kbd>). The name goes into the library with it.

Right-clicking a card offers “Rename …”, “Export” (like the checkbox), “Outline”, “Apply settings to all objects” and adding to the library.

### Line layer {#erfassung_linienebene}

With “Rubber band”, the pocket becomes a smooth hull and the real silhouette of the tool is lost. The line layer keeps it: next to the pocket, every tool can have a second layer “Line”. In the insert it goes into the colored pocket floor as a thin line; in DXF and SVG it sits on the layer “Linie”. The line layer is only available in expert mode.

- “+ Add line layer” in the tool card (or in the right-click menu) takes the state of the pocket as its starting point: sliders, brush strokes in the area of the tool, fine-tuning and axis. After that, the two layers are independent.
- The card then shows the rows “Pocket” and “Line” with a short info. A click selects the layer. The steps “Detection” and “Outline” then read “for: line”, and sliders, brush, fine-tuning and mirroring only act on the line. With the pocket selected, they read “for: pocket”. The label above the tool says “layer Line”. Brush and eraser of the line only act around the selected tool; anything reaching into a neighbor's area is dropped.
- In the image, the pocket is orange and the line lime green with a dark border. The layer that is not selected is pale. A mirrored line shows its mirrored half dashed.
- For the line, the offset is called “Inward inset”: it makes the line smaller, never larger. When newly added, the line lies on the tool edge (inset 0), even if the pocket has an offset. After fine-tuning, the line is a hand-drawn outline and already contains its inset; the slider is then locked and shows “by hand – no effect”.
- “Remove line layer” is in the right-click menu of the row “Line” or of the card. It also removes the line's brush strokes on this tool. Like adding, it is a step in the history.

If the line finds nothing, falls apart into several parts or cannot be mirrored, a notice appears above the tool list. If the anchor of a line layer no longer hits any tool, for example after a different sensitivity, PasstScho asks before adding the nearest tool: this line would not be saved or updated. It takes effect again as soon as the tool is detected again. “Remove” after the notice or “Remove orphaned line layers” in the right-click menu of the tool list removes it.

In simple mode, the layer rows and adding are missing. An existing line stays in effect, the card shows the badge “Line”, and the image shows it dashed. Sliders and brush then always apply to the pocket, and “Reset all” leaves the line layers in place.

## Adding to the library {#erfassung_uebernehmen}

The main action in the footer is called “Add N tools to library”, with the number of tools. It takes the selected tool, or all checked ones if nothing is selected.

![“Add to library” dialog](bild:uebernahme_dialog)

The “Add to library” dialog has one row per tool with “Name”, “Category”, “Height”, “Tags” and the catalog fields. “To all” applies a value to all tools in the list.

- Every tool needs a name.
- Category, manufacturer and tags come from lists. If you type a new value, PasstScho asks whether to create it.
- “Height” is the thickness at the thickest point, measured with calipers. The pocket depth follows from it. Empty means: you are asked at the first insert.

If the name already exists, PasstScho asks: “Overwrite” replaces outline, image, origin and a line (without a line in Capture, the saved one stays, unless you removed the line layer or the tool comes from a different photo; then the status bar says “Line layer of the old entry removed”), “As new tool” creates a second entry. When overwriting, filled-in fields win, empty ones leave the old values unchanged. Inserts with this tool get the new outline.

“New insert from capture” goes one step further: the same dialog comes first, then the tools are in the library and also placed one below the other in a new, not yet saved insert.

## Exporting {#erfassung_export}

Under “As file”, “Export …” opens the export dialog for the checked tools. You can choose DXF (preselected) and SVG. The target is the folder of the photo, with its name.

The DXF has its origin at the sheet corner that is at the bottom left in the photo, unit millimeters. In Fusion 360: Insert, Insert DXF, unit millimeters, then extrude the outline.

## Undo and reset {#erfassung_zuruecksetzen}

<kbd>Ctrl</kbd>+<kbd>Z</kbd> undoes every action, including slider movements; <kbd>Ctrl</kbd>+<kbd>Y</kbd> redoes it. One slider drag counts as one step.

“Reset all” in the action bar resets everything in one step as after opening: sliders and switches to default, sensitivity automatic, brush strokes, own sliders, fine-tuning and measurement lines removed, all tools back in the export. Reference, nominal size and a reference line stay. <kbd>Ctrl</kbd>+<kbd>Z</kbd> brings everything back.

## Editing further and recapturing {#erfassung_neu_erfassen}

Double-clicking a tool in Libraries › Tools loads its source photo into Capture. The saved outline is then a hand-drawn outline in fine-tuning; markers and brush change it further. A [line layer](#erfassung_linienebene) comes back with its sliders; if the newly detected line deviates or detection does not find it, the saved one counts as the line's hand-drawn outline. The main action is now called “Replaces …” with the name of the tool and saves into the same entry. If the photo is missing or detection cannot find the tool on it again, a message says so and the library stays unchanged.

To take a new photo for an existing tool, simply add it under the same name and choose “Overwrite”. The new outline is moved onto the old one by its centroid so that finger notches, shapes and zones in the inserts stay in place. It is not rotated: if the tool lies the other way round on the new photo, PasstScho reports the angle, and you should check the inserts.
