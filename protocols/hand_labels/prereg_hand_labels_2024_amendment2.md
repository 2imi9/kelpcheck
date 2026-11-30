# Amendment 2: mark each chip from its own contrast, and keep glare apart

Amends `prereg_hand_labels_2024.md` (SHA-256 `e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490`) as
changed by `prereg_hand_labels_2024_amendment1.md` (SHA-256
`8581d88f7178c759698e6dd0fca196e014f311fbf62d5083a6e4741e478f760c`). Both files are unchanged and hold wherever this one
does not change them.

Status: frozen before any label was saved. This file's SHA-256 is recorded in `README.md` ("Still to do").

Why: correcting amendment 1's suggestion pixel by pixel was too much for one labeler. Floating canopy at 0.6 m is a mix
of colors in mixed positions, and its contrast with the water around it differs from chip to chip, so one threshold
for all chips cannot follow it. Sun glint and foam (white pixels) also need to be kept apart from both canopy and
water.

Already seen (disclosed): as in amendment 1. The labeler has since looked at some chips on amendment 1's page, and may
have looked at this amendment's marking on some chips before it was frozen. While the method was discussed, the labeler
showed the analyst a true-color view of one chip's cell; it shows no map class and nothing from the key. No label file
was saved, and the key has not been read.

Changed:
- Contrast value: near-infrared minus red, from the chip's color-infrared display values (−255 to 255). Unlike a ratio,
  it grows in step with the share of a pixel that canopy covers.
- White pixels: a pixel whose red, green and blue display values are all 150 or more (of 255) is white (glare, foam).
  White pixels count as neither canopy nor water, are shown in their own color, and cannot be painted.
- Automatic marking, for each chip:
  - Otsu's method splits the contrast values of the chip's pixels (300 m; not white, not on the outline) into
    water-like and kelp-like, with the split kept between 10 and 90.
  - The surrounding water level is the median of the water-like pixels within the 120 m around the cell, or of the
    whole chip if fewer than 500 lie there.
  - The chip's kelp level is the median of its kelp-like pixels, if there are at least 300 of them and the median is
    at least 30 above the water level. A chip without one uses its water level plus the median gap between the kelp
    and water levels of the chips that have one.
  - A cell pixel is marked canopy when it is not white and its contrast value is at least halfway between the two
    levels, that is, closer to the kelp level than to the water level.
- Labeling: the labeler looks at each chip and accepts the marking, or corrects it (moves this chip's threshold, paints,
  erases), or marks it Can't tell. Correcting is optional.
- Classes, from the canopy pixels C and white pixels W of the cell's 2500, over the visible pixels V = 2500 − W:
  - Can't tell: more than half of the cell is white (V under 1250), or the labeler marked it.
  - Kelp: C is at least 20% of V.
  - No kelp: C is under 1% of V.
  - Little kelp: in between.
- The saved file has one row per chip: id, class, canopy pixels, white pixels, the chip's threshold and automatic
  threshold, the water and kelp levels and where the kelp level came from (this chip, the other chips, or none), the
  canopy pixels the automatic marking gave at the chip's threshold, the pixels changed from it, when the chip was
  marked or last changed, and the canopy and white masks (2500 digits each, row by row from the cell's north-west
  corner).
- Labeling time: about 20 to 40 minutes, mostly looking.

Unchanged: the sample, the chips, the blinding, the key, the main measure and decision rule, and the other reported
measures. Amendment 1's reports by stratum stay (the canopy share, now of the visible pixels; the pixels changed; how
often the automatic marking alone gives another class), all leaving out chips that are Can't tell. Also reported by
stratum: the white share of the cells.

Known limits added:
- The white level and the rules for the two levels were set without measuring any chip's values. Where they fail on a
  chip, the labeler can correct it or mark it Can't tell, and the changed-pixel counts show how often that happened.
- The kelp level is the median of the kelp-like pixels, which include partly covered ones, so the halfway point can
  mark pixels somewhat less than half covered. A chip with land in it can raise its kelp level and mark too little.
- Pixels under glare are assumed to hold canopy in the same share as the visible pixels of the cell.
- With No kelp under 1% of the visible pixels, a few stray pixels do not make a cell Little kelp.
