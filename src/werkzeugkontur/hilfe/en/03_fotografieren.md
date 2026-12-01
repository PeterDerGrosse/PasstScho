# Taking photos

Detection is only as good as the photo. A phone is enough if a few rules are followed. In every picture below, the left half shows the right way and the right half a typical mistake.

## What you need {#foto_ausstattung}

- A white sheet as a base, smooth and without creases, ideally A4.
- A reference for the scale: the whole A4 sheet, a calibration square (50 mm edge length, dark and matte, printed for example) or a ruler for the [custom scale](10_erfassung.md#eigener_massstab).
- Daylight or a bright, diffuse lamp.

Which reference suits which photo is described in [Capture](10_erfassung.md#erfassung_massstab).

## Straight from above {#foto_senkrecht}

Hold the phone parallel to the table, directly above the tool. If the photo is taken at an angle, the far side becomes shorter than the near one and the outline is no longer correct.

![Right: straight from above. Wrong: at an angle from the side](bild:foto_senkrecht)

Better step back a little and zoom in. From close up, the camera sees past the sides of tall tools at the edges (parallax), and the outline becomes too large there.

PasstScho only compensates a slight tilt with the reference “A4 sheet (white)”, using the sheet corners. With the calibration square and the custom scale, the tilt stays.

## Even light {#foto_licht}

The sheet should be equally bright everywhere. Daylight at a window without direct sun or a ceiling lamp with a shade works best. A bright spot on one side and a gray edge on the other make detection difficult.

![Right: evenly lit. Wrong: bright spot and dark corner](bild:foto_licht)

Shiny tools (chrome) reflect the lamp. Detection sees such spots as paper. If a different light angle does not help, there are the eyedropper and the brush, see [Detection](10_erfassung.md#erfassung_erkennung).

## No shadow {#foto_schatten}

A shadow next to the tool is dark and has a sharp edge, just like the tool itself. Detection then counts it as part of the tool, and the pocket becomes too large.

![Right: without shadow. Wrong: hard shadow next to the tool](bild:foto_schatten)

Shadows come from a single light source at the side, including the phone itself. Light from above or from two sides helps.

## Light, plain background {#foto_untergrund}

The tool lies on white paper, not on wood, fabric or a cutting mat. The program detects patterns and wood grain as edges. Detection only works on the white area: if the photo also shows the table, PasstScho finds the sheet itself and ignores everything outside it.

![Right: white sheet. Wrong: tool on a patterned background](bild:foto_untergrund)

A tool that extends beyond the edge of the sheet ends at that edge in the outline. So place it fully on the sheet and leave some margin all around.

## Reference fully in the image {#foto_bezug}

With the reference “A4 sheet (white)”, all four corners of the sheet must be in the image, with some table around them. The program calculates scale and perspective from the corners. If a corner is missing, it takes wrong points, and none of the dimensions are correct.

With the reference “Calibration square, no perspective correction”, the square must be fully in the image and lie clear. If a tool touches the square, the outline is uncertain there; detection then warns you.

![Right: sheet and square fully in the image. Wrong: sheet corner cut off](bild:foto_bezug)

The example image with the wire stripper shows the second case: the sheet is cut off on the left, the square lies clear. “Calibration square, no perspective correction” is the right choice here.

## Ruler for the custom scale {#foto_lineal}

If you have no calibration square and the tool does not fit in the image together with the sheet corners, a ruler or tape measure is enough as a reference. You still need the white base.

Lay the ruler flat next to the tool, on the same base and not on top of it. The longer the known distance in the image, the more accurate the scale. Use at least a third of the image width.

![Right: ruler flat next to the tool. Wrong: ruler short and at an angle on the tool](bild:foto_lineal)

With the custom scale, the program does not correct perspective. The photo must therefore be taken especially precisely from straight above. How to set the line in the image is described under [Custom scale](10_erfassung.md#eigener_massstab).

## Several tools in one photo {#foto_mehrere}

Several tools may lie on one sheet. Leave at least as much space between them as “Simplify outline” is set to (default 5 mm). If they are closer, they merge into a shared outline. Sometimes that is exactly what you want, e.g. for a set of hex keys that should go into one shared pocket.
