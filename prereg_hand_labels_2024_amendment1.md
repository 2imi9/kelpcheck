# Amendment 1: paint the canopy instead of judging it by eye

Amends `prereg_hand_labels_2024.md` (SHA-256 `e0550b0fb433f775ac2a8731aa7b788ed816a4ff116064d3f7d5d54ce85e0490`). That file
is unchanged and holds wherever this one does not change it.

Status: frozen before any label was saved. This file's SHA-256 is recorded in `README.md` ("Still to do").

Why: "about a fifth" judged by eye differs from person to person and leaves nothing that others can check. Painting the
canopy pixels gives each cell a measured share, and the saved masks show what was counted. Painting 150 cells from
nothing is slow for one person, so each cell starts from a suggestion drawn from the chip itself, which the labeler
corrects.

Already seen (disclosed): the 150 chips came back from AICR job 1682812. The labeler opened the first labeling page
(classes by eye) and may have looked at some chips. No label file was saved, and the key has not been read.

Changed:
- Suggestion: the page marks the cell pixels whose index (NIR − red) / (NIR + red + 1) is at or above a threshold,
  computed from the chip's color-infrared display values (the values the labeler sees). The threshold starts at 0.15.
  The labeler can move it; it then redraws the current chip and applies to the chips that follow. The suggestion uses
  only the chip, not the key or either map.
- Labeling: in `hand_labels/label.html` the labeler checks the suggestion against both views of the 30 m cell (the
  50 × 50 pixels inside the yellow outline, 0.6 m each), erases what is not floating canopy, paints what is missing,
  then marks the chip done, or marks it Can't tell. A chip is labeled once it is marked.
- Classes follow from the final painted pixels, out of the cell's 2500:
  - Kelp: 500 or more (20% or more, the same line as the Kelpwatch classes).
  - Little kelp: 1 to 499.
  - No kelp: none.
  - Can't tell: marked directly, for the same reasons as before.
- The saved file `labels_<chip set>.csv` has one row per chip: id, class, painted pixel count, the threshold and pixel
  count of the chip's last suggestion, the pixels changed from it, when the chip was marked or last changed, and the
  mask (2500 digits, 1 = painted, row by row from the cell's north-west corner).
- Labeling time: about 1 to 2 hours rather than 30 to 60 minutes.

Unchanged: the sample, the chips, the blinding, the key, the main measure (Kelp as kelp, No kelp as no kelp, Little
kelp and Can't tell as `?`), the decision rule, the other reported measures and the known limits.

Also reported, with no decision attached, by stratum (each direction of disagreement and each kind of decoy): the
painted share of the cells, the pixels the labeler changed from the suggestion, and how often the suggestion alone would
give another class.

Known limits added:
- The suggestion can anchor the labeler: canopy it misses may stay missed, and glare or foam it marks may stay marked.
  The changed-pixel counts show how much was corrected.
- The painted share still rests on the labeler's eye at the edges of patches and in sparse canopy. The masks are kept
  with the labels so that others can check them.
