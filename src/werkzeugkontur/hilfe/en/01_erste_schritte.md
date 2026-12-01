# Getting started

This chapter goes through the whole chain once: from the phone photo to the printed insert in the drawer. The example is the wire stripper from the `Beispielbild` folder (`Abisolierzange.JPG`). If you click through the steps with this image, you get the same results as in the pictures here.

PasstScho has four areas. They are tabs in the header bar at the top:

| Tab | Key | What for |
|---|---|---|
| “Capture” | <kbd>Ctrl</kbd>+<kbd>1</kbd> | The photo becomes an outline. |
| “Libraries” | <kbd>Ctrl</kbd>+<kbd>2</kbd> | Tools, inserts and drawers are kept here. |
| “Insert” | <kbd>Ctrl</kbd>+<kbd>3</kbd> | Pockets are arranged in an insert. |
| “Drawer” | <kbd>Ctrl</kbd>+<kbd>4</kbd> | Inserts are laid out on the grid. |

Every page has the same layout: the action bar at the top, the list or drawing area on the left, the inspector with the settings on the right, the status bar at the bottom. The status bar almost always tells you what to do next.

## 1. Taking the photo {#start_foto}

Lay the tool flat on a white sheet of paper, with a calibration square (50 mm, dark) next to it, or make sure the whole A4 sheet is in the image. Take the photo straight from above, from a little distance and with zoom. What matters is described in [Taking photos](03_fotografieren.md).

In the example image, the stripper lies on a sheet with the calibration square at the top right. The sheet is not fully in the image; a strip is missing on the left. That is a typical case for the reference “Calibration square, no perspective correction”.

## 2. Opening the photo {#start_oeffnen}

Switch to “Capture” and click “Open image” (<kbd>Ctrl</kbd>+<kbd>O</kbd>), or drag the photo from Explorer onto the area.

![Empty Capture with the area “Open a photo of a tool”](bild:erfassung_start)

After opening, PasstScho sets the sensitivity for this image itself, which takes a little over a second. Then the detected tools are highlighted in orange.

## 3. Choosing the reference {#start_bezug}

On the right, three steps in the inspector guide you through Capture: “Scale”, “Detection” and “Outline”. Only one is open at a time; clicking the header of another opens that one.

In the “Scale” step, you choose under “Reference” where the scale comes from. For the stripper, take “Calibration square, no perspective correction”. The nominal size of the square is under “Square nominal size”.

With “A4 sheet (white)” the example image does not work: a strip of the sheet is missing on the left, so PasstScho takes the wrong sheet corners and warns that the calibration square measures almost 60 mm instead of 50 mm.

![“Scale” step with the calibration square as reference](bild:erfassung_bezug)

More on this: [Scale and reference](10_erfassung.md#erfassung_massstab).

## 4. Checking detection {#start_erkennung}

The “Detection” step shows how many objects were found. For the stripper it is one. The list “TOOLS IN IMAGE” below shows it as a card with checkbox, dimensions and Gridfinity size, for the stripper about 195 × 105 mm, which is 5 × 3 units.

![Detected wire stripper with its card in the tool list](bild:erfassung_erkannt)

If a piece is missing, e.g. a dark handle at the edge, “Sensitivity” usually helps. What else you can do is described in [Detection](10_erfassung.md#erfassung_erkennung) and under [Common problems](22_probleme.md#problem_erkennung).

## 5. Adjusting the outline {#start_kontur}

In the “Outline” step, you decide how smooth the outline becomes. “Simplify outline” (default 5 mm) closes narrow gaps, for example between the handles of the stripper. That is right for a pocket in the insert: the stripper has to fit in, it does not need a copy of every notch.

![Finished outline of the stripper](bild:erfassung_kontur)

You do not need the “Offset” here. It applies to the export as DXF or SVG; the outline goes into the library without it. You set the clearance of the pocket later in the insert.

## 6. Adding to the library {#start_bibliothek}

Click “Add 1 tool to library” at the bottom. In the “Add to library” dialog, give the stripper a name, e.g. “Wire stripper”, and choose a category. Also enter the “Height”, i.e. how thick the stripper is at its thickest point. The insert calculates the pocket depth from it. If you leave the field empty, the program asks for it at the first insert.

![“Add to library” dialog](bild:uebernahme_dialog)

With “Apply”, the stripper goes into the library. In the “Libraries” tab it is now listed under “Tools”, first in the group “This session”.

![Libraries › Tools with the new stripper](bild:bibliothek_werkzeuge)

“New insert from capture” in the footer is faster: it adds the tools to the library and places them straight into a new insert.

## 7. New insert {#start_einsatz}

Switch to the “Insert” area and click “New”. On the left is the “LIBRARY” with all tools, in the middle the top view, next to it on the right the 3D preview.

![Empty insert](bild:einsatz_leer)

Drag the wire stripper from the list onto the top view or double-click it. With “Auto size” (default), PasstScho picks the smallest size that fits the pocket including the minimum wall. The height of the bin follows the deepest pocket.

![Insert with the stripper in the top view](bild:einsatz_zange)

## 8. Adjusting {#start_anpassen}

A few typical steps:

- Rotate: <kbd>R</kbd> rotates by 90° counterclockwise, <kbd>Shift</kbd>+<kbd>R</kbd> clockwise.
- Finger notch: press <kbd>G</kbd> and drag across the edge of the pocket in the top view. This lets you get the stripper out again with two fingers.
- Label: press <kbd>T</kbd> and click next to the pocket. The text then shows the name of the tool.
- In the inspector under “Pockets” are “Offset”, “Chamfer” and “Minimum wall” for all pockets.

If the mouse rests for a second on a row of the inspector or a button of the drawing bar, a help card explains what it does. From there, <kbd>F1</kbd> jumps to the matching section of this help.

The 3D preview shows the finished bin. The left mouse button rotates, the mouse wheel zooms, the right mouse button pans.

![3D preview of the insert](bild:einsatz_3d)

With “Save” (<kbd>Ctrl</kbd>+<kbd>S</kbd>) and a name, the insert is stored in the library under “Inserts”. The details are in [Insert](12_einsatz.md).

## 9. Exporting or printing {#start_drucken}

There are two ways to print:

- “Print …” (<kbd>Ctrl</kbd>+<kbd>P</kbd>) writes the current state as 3MF and opens it in the slicer of the selected printer. There you slice and print as usual.
- “Export …” opens the export dialog. There you check the formats (STL, 3MF, STEP and more), choose folder and name, and see at the bottom which files will be created.

![Export dialog of the insert](bild:export_dialog)

Which printer and which slicer are used is set once in the [Options](16_optionen.md#optionen_drucker). More in [Export and printing](15_export_drucken.md).

## 10. Planning the drawer {#start_schublade}

In the “Libraries” tab under “Drawers”, “+ New drawer” creates a drawer. Enter the inside dimensions on the right, i.e. width and depth in mm, and click “Plan”.

In the “Drawer” area, drag the stripper insert from the list on the left into the plan. It snaps to whole grid cells. What does not come out in whole units at the edge is shown in the plan as blue partial cells.

![Drawer planner with the insert](bild:schublade_planer)

The matching baseplate is created from the plan, split into tiles that fit on the print bed. “Export …” writes it, “Create print job …” writes everything for the drawer into one folder: tiles, inserts and bill of materials. More in [Drawer](13_schublade.md) and [Baseplate](14_grundplatte.md).

## And the help? {#start_hilfe}

This help opens with <kbd>F1</kbd> or the “?” button in the header bar. <kbd>F1</kbd> jumps to the chapter of the open page and, if the mouse is over an element with a help card, straight to its section. On the left are the table of contents and the search.

![Help window](bild:hilfe_fenster)

## Support PasstScho {#start_kofi}

PasstScho is free of charge and free software under the GPLv3. If it helps you, you can support its development with a coffee on [Ko-fi](https://ko-fi.com/U4Y02BCIKA). Version, license and the library licenses are under “About PasstScho” at the top right of the help window.
