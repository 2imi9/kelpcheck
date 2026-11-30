# Amendment 3: mark canopy by colors the labeler picks

Amends `prereg_hand_labels_2024.md` (SHA-256 `e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490`) as
changed by `prereg_hand_labels_2024_amendment1.md` (SHA-256
`8581d88f7178c759698e6dd0fca196e014f311fbf62d5083a6e4741e478f760c`) and `prereg_hand_labels_2024_amendment2.md`
(SHA-256 `7c77fe90f581f7fdc5f277c7bf4bf1102bba81478ea85e1736796ee45b40b8e5`). All three files are unchanged and hold
wherever this one does not change them.

Status: frozen before any label was saved. This file's SHA-256 is recorded in `README.md` ("Still to do").

Why: in use, the labeler reported that amendment 2's page "is not able to mark", and proposed instead to pick a canopy
color on the chip and have every pixel of that color marked. Amendment 2's page, like this one, can mark only after the
chip files are loaded into it, and the report most likely came from that step being missed, so the change rests on the
labeler's proposal. It keeps amendment 2's aim, a marking that follows each chip's own colors, with the labeler
deciding what canopy looks like on that chip.

Already seen (disclosed): as in amendment 2. The labeler has since looked at some chips on amendment 2's page and on
this one before it was frozen. The analyst built and tested the new page on generated stand-in chips only. Before the
freeze, the labeler sent the analyst a screenshot of this page showing chip H001's two views with nothing marked (the
chips had not been loaded, so the page could not mark); the analyst said nothing about what it shows. No label file was
saved, and the key has not been read.

Changed (in place of amendment 2's automatic marking):
- A pixel's color: its red, green and blue display values (true color) and its near-infrared display value (color
  infrared), 0 to 255 each.
- Picking: the labeler clicks one or more pixels of floating canopy in either view (the cell and the 9 m around it).
  Each click adds that pixel's color to the chip's picked colors. White pixels and the outline cannot be picked. A chip
  with no canopy needs no pick.
- Color marking: a cell pixel is marked canopy when it is not white and its color lies within the tolerance of a picked
  color (straight-line distance over the four values). The tolerance runs from 4 to 120 in steps of 2 and starts at 30;
  a chip not yet touched starts with the tolerance last chosen with the slider or its − and + controls. Picking a color
  or moving the tolerance redraws the marking.
- Each chip starts with nothing marked. The labeler then corrects the marking if needed (paints, erases) or marks the
  chip Can't tell, as in amendment 2.
- The page is `hand_labels/label.html`; amendment 2's page is kept as `hand_labels/label_amendment2_superseded.html`.
  The new page keeps the chips' pixel values for the open tab only, so the chips are loaded again (the chips folder
  dropped on the page, or the chip files chosen) each time it is opened, and it keeps its labels apart from amendment
  2's page.
- The saved file has one row per chip: id, class, canopy pixels, white pixels, the picked colors (four values each), the
  tolerance, the canopy pixels the color marking alone gives, the pixels changed from it by hand, when the chip was
  marked or last changed, and the canopy and white masks (2500 digits each, row by row from the cell's north-west
  corner).
- Labeling time: about 30 to 60 minutes.

Unchanged: the white pixels and the classes from amendment 2 (from the canopy pixels C and white pixels W over the
visible pixels V = 2500 − W: Can't tell when V is under 1250 or the labeler marks it, Kelp when C is at least 20% of V,
No kelp under 1%, Little kelp in between), the sample, the chips, the blinding, the key, the main measure and decision
rule, and the other reported measures. Amendment 2's reports by stratum stay, with the color marking in place of the
automatic marking: the white share of the cells; on the chips that are not Can't tell, the canopy share of the visible
pixels, the pixels changed by hand, and how often the color marking alone gives another class; and how many chips have
a picked color.

Known limits added:
- The tolerance range and its starting value were set without measuring any chip's values.
- Canopy whose color was not picked stays unmarked unless the labeler paints it, and partly covered pixels, whose
  colors lie between canopy and water, are marked or not depending on the tolerance. The picked colors, the tolerance
  and the changed-pixel counts are saved with the masks so that others can see what was done.
