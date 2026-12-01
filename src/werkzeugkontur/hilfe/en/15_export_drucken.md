# Export and printing

PasstScho does not slice by itself. It writes files and, if you want, opens them in the slicer of the selected printer, that is in Bambu Studio or PrusaSlicer. There you slice and print as usual.

There are three ways:

- “Export …”: write files to a folder of your choice.
- “Print …” (quick print): write the current state as 3MF and open it right away in the slicer.
- “Create print job …”: everything for one drawer in one folder, see [Drawer](13_schublade.md#schublade_stueckliste).

## The export dialog {#export_dialog}

On every page you export with an “Export …” button; in Libraries › Tools it is called “Export outline …”. It always opens the same dialog: at the top the “Formats” to tick, below that “Destination” with “Folder” and “Name”, at the bottom “Files created” with the list of files. If one of them already exists, the dialog says so and the button reads “Overwrite”. Each page remembers the selected formats.

![Export dialog of the insert](bild:export_dialog)

## Insert formats {#export_formate}

Before exporting, PasstScho checks the insert. If there are findings, for example red pockets or walls that are too thin, it asks first.

STL: one print part, single color. Filled text is recessed in it. Loads in any slicer.

3MF: print part, with a colored floor or colored text made of two parts, “Body” and “Color”. The option “Open in slicer afterwards” is only available with 3MF; it opens the file in the slicer of the default printer.

STEP: the exact model for CAD, for example for further editing in Fusion 360. It is calculated quietly in the background after every change and is stored next to the insert after saving. If it is not finished at export time, a window shows the progress; “Skip STEP” writes the other files without STEP. If the exact model deviates too much from the mesh, the status bar shows “STEP locked …” on the right, and the export writes no STEP.

DXF and SVG: the top view with pockets as a drawing.

“Insert file”: a copy of the insert as JSON with a preview image, for passing on. It must not be in the `Einsätze` folder, otherwise it would have the same ID as the original.

### PDF 1:1 {#export_pdf}

“PDF 1:1” writes the top view at a scale of 1:1 as `<Name>_1zu1.pdf`. The cutting outline of the pockets including finger notches is bold black; tool outline, shapes, labels and the edge of the bin are thin.

If the insert does not fit on one A4 page, it is spread over several, portrait or landscape, whichever needs fewer pages. Neighboring pages overlap by 10 mm; the dashed line with the registration marks appears on both pages, and that is where you glue them together. Each page has a 100 mm ruler on the left and at the bottom.

This is how you check before printing that everything fits: print at 100%, measure the rulers, then lay the real tool on top. The entry “PDF 1:1 …” in the context menu of the top view opens the dialog directly with this format and does not check for findings beforehand.

## Inlays and labels {#export_einlagen}

With “Colored floor: as inlay” or “Separate label”, export and printing write the inlays and labels to a second file `<name>_einlagen.<format>` next to the bin, for 3MF, STL and STEP. The export dialog shows it in the list of files.

“Open in slicer” opens both files one after the other, first the bin, then the inlays. Bambu Studio and PrusaSlicer do not split a third-party 3MF onto two plates, which is why there are two files.

The parts lie in rows within the area the nozzles can reach. Inlays lie upside down, with the visible side on the bed, labels lie flat with the text facing up.

Which filament goes where:

- Two-color printer: inlays entirely in filament 2, labels with the plate in filament 1 and the text in filament 2.
- Single-color printer: everything in filament 1. Labels get a color change one layer above the plate. The inlays are then printed before the change in the color of the label plates; a notice says so. If you want inlays in the text color, print inlays and labels separately.
- PrusaSlicer with two extruders discards the per-part filament of a third-party 3MF. Assign the inlays and the label text to the second extruder by hand there.

## Printing {#drucken_schnell}

“Print …” (<kbd>Ctrl</kbd>+<kbd>P</kbd> or the button in the insert's action bar) writes the current state, even if unsaved, as 3MF to `Druckauftraege\Schnelldruck` in the main folder, with date and time in the name. Then it opens the file in the slicer.

A small dialog asks for the printer first, with the default printer preselected. It shows notes on the print bed and the colors, for example when a single-color printer prints filled text recessed.

The same is available in other places:

- Libraries › Inserts: for one or more selected inserts. They end up as separate objects in one 3MF; the slicer does the arranging and the distribution onto plates.
- Libraries › Drawers: the whole baseplate of the drawer, one object per tile.
- Planner: via right-click an insert or the tile at that spot.

There is no “Print …” for a single tool, only “Export outline …”. If the program cannot find the slicer, the status bar says so and points to Options › Printers.

## Colors and single-color printers {#drucken_farben}

If the default printer is single-color, the designer offers no filled text, and “integrated” is locked for the colored floor; “as inlay” remains available. An insert with filled text stays saved as it is. On the single-color printer it is printed without a color layer and with recessed text, at least 0.6 mm deep.

Raised text in the second color also works on a single-color printer, with a filament change:

- PrusaSlicer: the 3MF contains an M600 color change one layer (0.2 mm) above the top edge. The printer pauses there.
- Bambu Studio does not read this change. A notice gives the height at which you set the filament change by hand.

With a stacking lip, the lip is also printed in the second color from the change upward. Text in pockets stays in the base color.

## Bambu Studio {#drucken_bambu}

For a printer with Bambu Studio, PasstScho writes one object per insert with the parts “Body” (filament 1) and “Color” (filament 2). When opening, Bambu Studio reports that the file does not come from Bambu Lab; parts and filaments are kept anyway.

Prime tower: Bambu Studio places the tower at a fixed spot from the machine profile, on the H2D at the back right of center, on the H3C at the front right. PasstScho places two-color objects so that this spot stays free; the rectangle for it is set per printer under “Prime tower” in the options. If that is not possible, a notice says whether you need to move the bin or the tower, or whether there is no room for the tower next to the bin.

## Does not fit on the bed {#drucken_bett}

If an insert is larger than the print bed, the warning before export names a grid line without a pocket where it can be split in the slicer. The file is written anyway. PasstScho cuts baseplate tiles to fit by itself, see [Baseplate](14_grundplatte.md#grundplatte_kacheln).

## Outline as a file {#export_kontur}

From Capture, “Export …” exports the outlines of the ticked tools as DXF or SVG, see [Capture](10_erfassung.md#erfassung_export). In Libraries › Tools, “Export outline …” writes a saved tool with the layers “Kontur” and “Tasche”.
