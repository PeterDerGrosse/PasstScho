# Common problems

PasstScho reports most problems itself, in the status bar, as a yellow notice or in red in the top view. This chapter lists the most common cases with cause and remedy.

## Detection does not find the tool {#problem_erkennung}

Message: “No tool detected …”, or a part is missing, for example the tip of a pair of pliers. The minimum area from which something counts as a tool is fixed; you can change the sliders below.

Possible causes and what helps:

- The tool is light, shiny or has the color of the paper. Increase the “Sensitivity”. For chrome, open “Advanced settings” and use the “Eyedropper”: stroke once over the shiny area.
- The edge has gaps, for example at thin spots. “Close gaps” under “Advanced settings” bridges them.
- A part lies outside the sheet. Detection only works on the white area, so the tool must lie completely on the sheet.
- If none of this helps, paint the missing piece with the “Brush” (<kbd>B</kbd>).

If the problem affects only one of several tools, click it first. The sliders then apply only to that tool.

## Shadow or paper is part of the outline {#problem_schatten}

The outline is too large on one side, often where a shadow falls.

- Lower the “Sensitivity” a little.
- If the shadow remains, only a new photo helps.
- Light the next photo differently, see [No shadow](03_fotografieren.md#foto_schatten).

A gray edge on the sheet or a crease in the paper can also interfere. A smooth sheet and even light fix this most reliably.

## Two tools have merged {#problem_verschmolzen}

If two tools lie closer together than the value of “Simplify outline”, they get a common outline. Select one of them and set “Simplify outline” smaller for it; a tool with its own value does not merge with its neighbors. Or place the tools further apart for the next photo.

## Wrong scale, dimensions are off {#problem_massstab}

Message: “Calibration square measures … mm instead of 50.00 mm”, or the pocket does not fit in the test print.

- With the reference “A4 sheet (white)”, all four sheet corners must be in the image. If one is missing, the program takes the wrong points. This is exactly what happens in the example with the wire stripper: the sheet is cut off, and the square measures almost 60 mm. Remedy: reference “Calibration square, no perspective correction”.
- “No A4 sheet found”: the program then calculates using the calibration square. If there is none in the image, it does not work.
- Check “Square nominal size”. If your square is not exactly 50 mm, measure it with a caliper and enter the value.
- If the detection took another dark area as the square, click “Select again” and then the correct square.
- With a custom scale: drag a longer line and place the endpoints precisely with the magnifier. The displayed uncertainty tells you the best accuracy you can get.
- Photos taken at an angle are distorted with the calibration square and the custom scale. Only a new photo taken straight from above helps there.

To check: use “Measure” (<kbd>M</kbd>) and measure a known distance in the image, for example the edge of the square.

## Pocket too tight or too loose {#problem_tasche}

If the scale is correct, it is the offset. The default is 0.5 mm per side. If the tool jams, increase the “Offset” in Insert under “Pockets”, for a single tool in the “Select” tab. If it wobbles, reduce it.

Before printing, the [PDF 1:1](15_export_drucken.md#export_pdf) is worth it: print it, measure the rulers, lay the tool on top.

## Red pockets in the insert {#problem_rot}

Red means: a pocket falls below the minimum wall, overlaps another or extends beyond the bin. The tag on the tool and the status bar name the case, for example “Wall to ‘Pliers’ only 1.2 mm (minimum 2.0 mm)”.

Remedy: move the tool, try “Arrange”, turn on “Auto size” or make the bin larger. Shapes limited to the top edge or a maximum depth are dashed yellow.

## Pocket depth is wrong {#problem_tiefe}

Message: “Height missing: pocket depth of … mm assumed”. The tool has no height in the library. Enter it in Libraries › Tools, measured at the thickest point. The insert also asks by itself the next time you place the tool.

Message: “Pocket … is … mm deep, height … leaves … mm”. The fixed height of the bin is not enough. Set “Height” to “auto” or higher.

## The slicer does not show the color {#problem_farbe}

- Only the 3MF has two parts. STL and STEP are always single-color.
- If the default printer is single-color, PasstScho prints without a color layer and with recessed text. Check in the [Options](16_optionen.md#optionen_drucker) whether “two-color” is ticked for the printer.
- Bambu Studio: the object has the parts “Body” and “Color”. Check in the object list whether “Color” is set to filament 2. The message that the file does not come from Bambu Lab is harmless.
- PrusaSlicer with two extruders discards the per-part assignment. Assign the part “Color” to the second extruder by hand.
- Raised text on a single-color printer: in PrusaSlicer the printer pauses at the M600 color change. Bambu Studio does not read the change; set it at the height named in the notice when printing.

## The inlays are missing in the slicer {#problem_einlagen}

Inlays and labels are in a second file `<name>_einlagen.<format>` next to the bin. That is why “Open in slicer” starts the slicer twice, first with the bin, then with the inlays. If the inlays are missing afterwards, open the file `<name>_einlagen.3mf` in the slicer by hand.

If the second file is missing entirely, the status bar shows “Inlays and labels not written: …” with the reason. The bin is written anyway.

Other cases:

- An inlay jams: increase “Clearance”. As a rule of thumb, 0.15 or 0.2 mm often helps.
- A colored area stays in the base color: after the clearance, a 2 mm circle no longer fits there, or it lies outside the opening of the stacking lip.
- A peg is dashed red: it is dropped, and clicking it gives the reason, for example a magnet hole underneath. See [Peg](12_einsatz.md#zapfen).

## STEP is missing or locked {#problem_step}

The exact model for STEP is calculated in the background. If it is not finished at export time, a window waits with a progress display; “Skip STEP” writes the rest without STEP. If the status bar shows “STEP locked …” on the right, the exact model deviates too much from the mesh or could not be built. STL and 3MF are not affected.

## The slicer does not start {#problem_slicer}

Message: “… for ‘…’ not found”. Under Options › Printers, enter the slicer's “Program file” for the printer, or click “Automatic” so that PasstScho searches again.

## The insert does not fit on the print bed {#problem_bett}

The warning before export names a grid line without a pocket where the insert can be split in the slicer. Also check that the right default printer is selected; the H2D with two nozzles has a smaller bed than with one.

## Too many or too small baseplate tiles {#problem_kacheln}

The tiles depend on the print bed of the default printer. With a larger printer as default there are fewer. With several printers, the print job asks which one to cut for.

## The library is empty or cannot be reached {#problem_bibliothek}

“The library cannot be reached” means the main folder is missing, for example because a network drive is not connected. The view reloads it as soon as it is back. You check the main folder in the [Options](16_optionen.md#optionen_ablage). You restore an older backup there under “Backup” with “Restore …”.

## Something went wrong {#problem_rueckgaengig}

<kbd>Ctrl</kbd>+<kbd>Z</kbd> undoes almost everything, including deleting in the libraries, as long as the program is running. In Capture it brings back the previous state after “Reset all”.
