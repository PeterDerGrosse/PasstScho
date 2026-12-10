# Options

The gear at the top right opens the “Options” dialog. On the left is the navigation with “General”, “Storage”, “Backup”, “Libraries”, “Printers” and “Insert”; the arrow keys switch between them. On the right is the page of the selected section. At the bottom are the version, “Cancel” (<kbd>Esc</kbd>) and, in blue, “Apply” (<kbd>Enter</kbd>). Changes only take effect with “Apply”.

The next time you open the dialog, it shows the page you last selected, until PasstScho is closed. On a small screen the page scrolls, and the footer with the buttons stays visible.

![“Options” dialog](bild:optionen)

## General {#optionen_allgemein}

“Color mode” chooses between “Dark”, “Light” and “System”. The change takes effect immediately with “Apply”. “System” also follows a later change in Windows.

“Language” sets the interface to Deutsch, English, Français, Español or 中文. The choice takes effect after restarting PasstScho. “System” uses the Windows display language; if there is no translation for it, English. If a page of this help is missing in the selected language, the help shows the German version with a notice.

### Expert mode {#optionen_experte}

“Expert mode: show all settings” under “Interface” shows the advanced settings. The same switch is available as “Expert” at the top right next to the gear icon; it takes effect immediately and is saved right away. By default, the mode is off.

Without expert mode, the missing settings include brightness range and inner outlines, the Polygon/Geometry display, creating mirroring, in the insert stacking lip, base, overhang, wall, floor, color layer and clearance, slot, hexagon, split line and code, and for the baseplate clearance, hole dimensions and grid. Hidden values still apply. Existing slots, codes or split lines stay selectable, movable and deletable; creating new ones only works in expert mode, including their keyboard shortcuts.

If a hidden value differs from the default, the group shows “● customized”. At the bottom of the Insert tab, “Expert values active: …” then lists the groups, plus tool pockets, openings, finger notches or shapes with custom values; a click on it turns on expert mode. If such an element is selected, its page shows “● customized – edit in expert mode”. A mirrored tool shows “Mirrored · Edit in expert mode” in Capture.

In simple mode, the “Grid …” dialog only offers circle and rectangle, without “Colored floor”.

### Internet and notices {#optionen_internet}

On startup, PasstScho checks GitHub at most once a day for a new version. This is the program's only internet connection. Only this request to the public releases page is sent, without an account and without any data about you or your files. If there is a newer version, the notice “PasstScho x.y is available” with “Go to download page” appears at the bottom right. Nothing is installed automatically. Without internet, nothing happens.

Unchecking “Check for a new version once a day” turns the check off. To check by hand, use “Check for new version now” under “About PasstScho” in the help window; it also tells you if PasstScho is up to date or GitHub cannot be reached.

After the tenth export, a Ko-fi notice appears once, after that at most once per new version. “Don't show again” in the notice or “Don't show the donation notice again” here turns it off. Under “Support PasstScho” you will find the version, license (GPL-3.0-or-later) and copyright; “About PasstScho and licenses …” opens the same dialog as in the help window.

## Storage {#optionen_ablage}

The “Main folder” contains the folders `Bibliothek`, `Einsätze` and `Schubladen`. The default is `Documents\Werkzeugkontur`. “Choose folder …” changes it; the program then loads the new folder and moves nothing. If the main folder is in a synced folder, for example OneDrive, or on a network drive, several computers share the same library.

“Clean up unused photos …” looks for photos in `Bibliothek\Fotos` that no tool, no insert and no step in the history refers to any more. It reports their number and size and, after asking, moves them to the Windows Recycle Bin. Nothing is deleted permanently. If a file of the library cannot be read, the program does not clean up anything.

## Backup {#optionen_sicherung}

The backup writes the whole main folder as a ZIP to up to two targets, for example a second disk and a network drive.

- “Target 1” and “Target 2 (optional)”: the folders for the backups.
- “Back up automatically on close”: at most once a day and only after changes.
- “Keep”: how many backups remain per target. Older ones beyond that are deleted, other files never.
- “Back up now”: back up immediately.

If one target cannot be reached, the other is still written, and a notice appears.

“Restore …” unpacks a backup into a new, empty folder and overwrites nothing. A dialog then names the folder; with “Apply” it becomes the main folder.

## Libraries {#optionen_bibliotheken}

Each row for tools, inserts and drawers has “Export …” and “Import …”. This is how you move an area to another computer or share it with someone.

The export writes the whole area as a ZIP, for example `PasstScho_Werkzeuge_2026-11-23.zip`. For tools the lists are included, for drawers the cabinets.

The import merges and deletes nothing. Entries are matched by the ID in the file, not by name. New entries are added. If an entry already exists, the program asks once for all: “Replace”, “Skip” or “Cancel”. Lists and cabinets are merged. Afterwards a report states what was imported, replaced and skipped, and which tools or inserts are missing in the main folder.

The import rejects a ZIP for a different area before writing anything. A backup of the whole main folder belongs under “Backup”, “Restore …”.

You pass on single inserts with “Export copy …” in the context menu.

## Printers {#optionen_drucker}

The list shows name, print bed, slicer and whether it is two-color for each printer. The default printer carries the badge “default”. Next to it are “Add …”, “Edit …”, “Set as default” and “Delete”.

Preset are:

- Bambu Lab H2D with one nozzle (325 × 320 mm) and with two nozzles (300 × 320 mm), both two-color with Bambu Studio,
- Prusa MK3S (250 × 210 mm), single-color with PrusaSlicer,
- Bambu Lab H3C (330 × 320 mm), multi-color with Bambu Studio.

The default printer sets the print bed and the minimum module of the Data Matrix codes for insert, drawer and label, and is preselected when printing. If it is single-color, there is no color layer in the pocket floor and no filled text.

A printer's dialog contains:

- “Name” and “Print bed” (width × depth in mm),
- “Slicer”: PrusaSlicer or Bambu Studio,
- “two-color (two nozzles, AMS or MMU)”,
- the slicer's “Program file”. As long as none is selected, PasstScho searches by itself under Program Files and in the registry. “Automatic” clears a selection again.
- “Minimum module”: the smallest square of a Data Matrix code that the printer prints cleanly. If a code is smaller, it turns red in the insert.
- “Prime tower” with “keep clear”, only for Bambu Studio: a rectangle that the 3MF leaves free for the tower. x and y are the front left corner from the plate center, then width × depth. The presets for H2D and H3C are generous, for towers up to 60 mm; if you print narrower towers, you can make it smaller.

## Insert {#optionen_einsatz}

“Colored floor” with “off”, “integrated” and “as inlay”, plus “Color layer” and “Clearance”. This is the same setting as in the “Pockets” group in Insert and applies to all inserts. It is explained under [Colored floor](12_einsatz.md#zweifarbig) and [Clearance](12_einsatz.md#spiel). “integrated” follows the default printer currently selected in the dialog.

“Default for new inserts” shows whether a custom default is set. “Type” sets whether new inserts start as a Gridfinity bin or flat, “Magnets” whether magnets are built open from below or embedded (see [Type](12_einsatz.md#einsatz_bauart) and [Embedded magnets](12_einsatz.md#magnete_eingedrueckt)). The magnets themselves are switched on in the insert. “Reset default …” restores the built-in one; the button is locked as long as no custom default is set. You set a custom default in Insert, see [Set as default](12_einsatz.md#einsatz_standard).
