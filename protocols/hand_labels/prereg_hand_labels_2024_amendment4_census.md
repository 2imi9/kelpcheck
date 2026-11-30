# Amendment 4 to the hand-label check: a census of the 2024 disagreements

Written on 2026-11-19 and finished on 2026-11-26. It is frozen by a git commit before any new chip is made.
Everything not changed here stays as in `prereg_hand_labels_2024.md` and amendments 1 to 3: the kept cells, the two
maps, the classes and how the labeling page marks canopy, the blinding, and the key kept on AICR until the labels are
saved. For the census, a git commit of the labels replaces recording their SHA-256.

What is known when it is written: the labels of the first 100 disagreements and 50 decoys, the main result (no clear
difference: OlmoEarth matches NAIP on 42, Kelpwatch on 31, 27 Little kelp), the parts by direction and coast, and the
item 7 and SKeMa results on those cells. The 118 cells below have never been looked at.

## Why

The first sample labeled 100 of the 218 cells where OlmoEarth (3 of 5 base runs) and Kelpwatch disagree among the
9,926 kept cells of 2024 Q2. Labeling the other 118 makes it a census of that population: the counts then carry no
sampling error, only the Little kelp cells that count against both maps. It also gives the counts by direction on all
180 cells where only OlmoEarth calls kelp (78 labeled so far) and all 38 where only Kelpwatch does (22 so far).

## New chips

- **The 118 unlabeled disagreements**: the cells where `key/olmoearth_2024Q2.tif` and `key/kelpwatch_2024Q2.tif` of
  job 1682812 differ, minus the 100 rows of its `key/pairs.csv` (102 where only OlmoEarth calls kelp, 16 the reverse).
  The two maps are first checked cell by cell against the five base runs and the Kelpwatch labels, as step 3 of the
  first check did. The job stops unless it finds exactly 9,926 kept cells, 218 disagreements and 118 new ones, and
  unless every new cell is still wholly covered by NAIP 2024 exposures dated in Q2.
- **50 new decoys**: 25 where both maps call kelp and 25 where both call none, drawn from the 9,708 agreements minus the
  50 earlier decoys, with numpy `default_rng([0, 3])`, kelp first.
- **20 repeats**: 20 of the 100 labeled disagreements, drawn with `default_rng([0, 4])` from the rows of `pairs.csv`,
  shown again under new ids to measure how consistently the same labeler labels the same chip. Each is drawn from the
  pixels job 1682812 saved and checked to match its first chip pixel for pixel. They do not enter the census counts;
  the first label stands.
- 188 chips in one order shuffled with `default_rng([0, 5])`, ids C001 to C188. New chips are fetched and drawn exactly
  as `kelp/handlabels/sample.py` (script 23) does, except that the contrast stretch is the one job 1682812 used:
  recomputed from its saved pixels the way it computed it, and checked against its log (band 1: 1 to 216, band 2: 33
  to 209, band 3: 52 to 201, band 4: 1 to 207), so new chips look like the old ones.
- Labeled on the same page (`hand_labels/label.html`, copied unchanged into `hand_labels/census/`, with the chips in
  `hand_labels/census/chips/` and their base64 copies in `chips/data/`, which the job writes), one pass, by the same
  labeler.

## Main measure and decision

On all 218 disagreements, each read as Kelp, No kelp or `?` (Little kelp or Can't tell), as before:
- OlmoEarth right on A cells, Kelpwatch right on B, `?` on U, so A + B + U = 218.
- The difference in accuracy over the 9,926 kept cells, OlmoEarth minus Kelpwatch, lies between (A - B - U) / 9,926
  and (A - B + U) / 9,926, counting every `?` for one map and then for the other. A census has no sampling interval,
  so these bounds are the result. oe-inferencex's comparison (`compare_from_disagreement`, version 1.20.1 when this
  was written; the job records the installed one), whose interval is the census answer when every differing cell is
  labeled, is run on the same counts as a cross-check; if it differs, the bounds above stand and the difference is
  reported.
- Decision: OlmoEarth closer to NAIP if the lower bound is above 0; Kelpwatch closer if the upper bound is below 0;
  otherwise no clear difference.

## Also reported, with no decision

- The same counts by direction and by coast. The bounds of a direction are over all 9,926 kept cells; those of a
  coast are over that coast's kept cells. Each base run's right count on the 218 (a `?` counted wrong, then right).
- The four classes (Kelp, Little kelp, No kelp, Can't tell) by stratum, and the marking reports of amendments 1 to 3
  by stratum (white share, chips with a picked color, canopy share of the visible pixels, pixels changed by hand, and
  how often the color marking alone gives another class).
- The new decoys: how often a clear label matches the class both maps give (flag below 80%, as before).
- The repeats: the two labels of each, side by side, and the share that agree (on the four classes and on the read).
- How the new 118 compare with the first 100 (counts Kelp, No kelp and `?`), since the first 100 were a random draw.
- Near the class lines: how many of the 218 have a canopy share of the visible pixels within 3 points of the 20% line
  or within 0.5 points of the 1% line (not Can't tell), split by direction, and the census bounds with those cells
  moved to `?`. This measures how much the answer rests on borderline marking (see Known limits).

## Known limits

The same as before (one NAIP snapshot per place, one labeler who also built the model), plus: the first 100 labels and
the main result were known when this was written, so the census answer is partly known in advance. With 27 of the
first 100 marked `?`, the bounds will most likely still straddle 0; the census sharpens the counts by direction more
than the decision.

The census is less blind than the first sample. The labeler knows that most of the new disagreements (102 of 118)
are cells where only OlmoEarth calls kelp, and from the first round that decoys tend to look clear (much canopy or
none) while disagreements tend to sit near the 20% line. So a chip with sparse canopy is probably a disagreement where
Kelp favors OlmoEarth and No kelp favors Kelpwatch, and the labeler, who built the model, sets the picked colors and
the tolerance that decide which side of the line it falls on. The near-line report above shows how much of the
answer this could move.

The repeats are byte for byte the same images as their first chips, which are already on the Mac, so they could be
found by comparing files, and a labeler who remembers a chip can repeat its label. Their agreement is an upper bound
on consistency. The job writes every chip file with one modification time so file times do not single them out.

## Run, after the freeze (each AICR job needs the owner's go-ahead)

1. `cluster/slurm/census_chips.sbatch`: one CPU job with network (USDA's NAIP service), like job 1682812, running
   `python -m kelp census-sample`. It draws the census chips and writes a new key folder; only the blind chips come to
   the Mac.
2. The owner labels the 188 chips on the page and saves `labels_<set>.csv` into `hand_labels/census/`; it is committed
   to git before the next job reads the key.
3. `cluster/slurm/census_estimate.sbatch`: one CPU job without network, running `python -m kelp census-estimate`, joins
   both label files to both keys and writes the result.
