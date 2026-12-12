# Exploratory: training the runs on labels made from NAIP, beside Kelpwatch's (written 2026-12-01, updated 2026-12-12)

**Status: exploratory, with no decision.** Drafted on 2026-12-01, after the three NAIP censuses, the Landsat results
and the independent-reference comparison were read and after the Landsat-on-NAIP and random-sample plans were frozen
(sets P, Q and R were then made and not labeled, and sets S, T and U not drawn). Committed before any NAIP pixel of
the training coast has been read, before the rule below has been applied to any NAIP pixel, and before any run
below. It changes nothing in earlier plans. It is frozen by the git commit that adds it. The label code is committed
before the label job runs, and the estimate code before any label of set K is saved. It was brought up to date
before that commit; the next section says what changed.

## Update before this file was committed

This plan was drafted on 2026-12-01 and not committed then. It was brought up to date on 2026-12-10 and, after one
review, on 2026-12-12. The label rule, its tuning, the checks, the arms, "What a win would mean" and the expectation
stay as drafted, except where this section says otherwise.

**What became known after the draft**

- Sets P, Q and R (2024, 2022 and 2020; 95, 73 and 81 chips) were labeled on 2026-12-01. The Landsat-on-NAIP
  estimate (job 2012329, `docs/landsat.md`) finds no clear difference between `s2l8` and `s2` in 2024 (-1.06 to +0.13
  points) or over the three years (-0.30 to +0.40); `s2l8` is closer in 2022.
- The random-sample chips (sets S, T and U, job 2008899) were made. On 2026-12-01 the owner decided not to label them
  (`docs/hand_labels.md`).
- AVIRIS-NG 2022 (`docs/aviris.md`) gave no decision, since one of its two rules failed its check. Where the other
  (rule A) and the 2022 NAIP labels are both clear, they agree on 132 of 134 cells.
- The model-size plans (`docs/model_size.md`) labeled sets L, M and N (2024, 2022 and 2020; 155, 51 and 54 chips) and
  D, E and F (the same years; 97, 44 and 33 chips) on 2026-12-05. Decision N: pooled over the three years, the Tiny
  map is closer to NAIP than the Base map, and the years disagree. Decision N2: no clear difference between the Base
  map and the tuned Tiny map.
- The prediction made for those sets (`protocols/hand_labels/prereg_added_kelp.md`): where a new map drops
  Kelpwatch's kelp, NAIP shows Kelp on 156 of 161 cells and No kelp on none; where it adds kelp, Kelp on 80, No kelp
  on 24 and `?` on 49 of 153.

**What this changes here**

- Set K stands alone. Its chip job no longer waits for set S, and item 6 (the random-sample lines) is not reported.
- The earlier 2024 labels are those of sets H, C, P, L and D. Set K covers the cells none of them labels. A cell
  labeled twice keeps its first label, the sets read in the order H, C, P, L, D, K.
- Set S's chips, made but never labeled, play no part here, as in the model-size plans. Set K's decoys avoid the
  cells of sets H, C, P, L and D only, and this plan never reads set S's key.
- Set K's repeats are census cells of sets H and C that no later set (P, L or D) has repeated, taken in cells-file
  row order.
- The fixed cells of item 3 stay those of the Landsat-on-NAIP plan's 2024 completed set (294 cells, from sets H, C
  and P). Sets L and D are not added, though they too were labeled before any new arm predicted.
- In "Run", the owner labels only set K (step 7).
- The number of sampled strata in item 2 is now called m, since L is now the name of a set.
- "What a win would mean" names AVIRIS-NG. "Known limits" no longer counts on random-sample lines, and it says the
  expectation was not revised after the results above. The Planet source in "Why" is now the tracked
  `docs/independent_refs.md`.

**Still true when this is committed**

- No NAIP pixel of the training coast has been read: every NAIP chip so far lies on the two test coasts, and no
  folder for sets W, V or K exists.
- No threshold has been tried on any NAIP pixel. No code of this plan is written and none of its runs exists.
- The rule is still tuned and checked on sets X and Y only. The 2020 and 2022 sets labeled later (Q, R, M, N, E and
  F) are not used.

## Why

Every run so far learns Kelpwatch (`docs/handoff.md` section 4: kelp at canopy 0.2 or more, none at 0, cells between
left out), and Kelpwatch is made from Landsat. The blind NAIP hand labels show that both Kelpwatch and the runs miss
thin canopy at bed edges: where two maps disagree, NAIP backs the map that calls kelp on 408 of 449 clear cells, and
in 2020 the KD sample found 108 cells that NAIP shows as Kelp and both Kelpwatch and the base runs call none. In 2022
the Sentinel-2 scenes show canopy above open water on 98% of the cells the runs missed, so this canopy is in the
model's input; it is the labels that call it none or leave it out, and a model cannot learn canopy its labels deny.

Other label sources were ruled out: Planet's September maps (wrong season, binary at 3 m, and kept as a check outside
NAIP and Landsat; `docs/independent_refs.md`), CDFW's aerial surveys (they end in 2016, in fall),
and the hand labels themselves (under 1,000 chips, all on the test coasts). NAIP was flown over the channel in May of
2020 and 2022, inside Q2, at 0.6 m with a near-infrared band, and it is free on Planetary Computer. Labeling every
training cell by hand is out of reach, so this plan makes NAIP labels on the training coast with a fixed color rule,
tuned on the 2020 and 2022 hand labels, and trains runs on them, alone and combined with Kelpwatch's. 2024 is held
out: the rule never reads a 2024 pixel or label, and 2024 is the only year the runs are judged on.

## What is known when this is written

- The three censuses of the base runs (`ts_base`) against Kelpwatch (`docs/hand_labels.md`): 2024 no clear
  difference (A 103, B 55, U 60 of 218 disagreements, over 9,926 kept cells), 2022 Kelpwatch closer (17, 129, 20 of
  166, over 9,816), 2020 OlmoEarth closer (101, 44, 45 of 190, over 10,504). Where only Kelpwatch calls kelp, NAIP
  shows Kelp on 36 of 37 clear cells in 2024, 128 of 128 in 2022 and 34 of 44 in 2020.
- The decoys: where the base runs and Kelpwatch agree on no kelp, NAIP shows Kelp on 5, Little kelp on 23, No kelp
  on 63 and Can't tell on 9 of 100; where they agree on kelp, Kelp on 97 of 100.
- The 2022 look: the 135 cells only Kelpwatch calls kelp have a median NAIP canopy share of 60%, the runs map 15 to
  29% of each, and 98% of these missed cells are above open water on Sentinel-2 in at least one scene.
- Planet and the divers (`docs/independent_refs.md`): against Planet's September maps no clear difference between
  the base runs and Kelpwatch (mean F1 0.400 against 0.365 at 20% canopy and 0.451 at any canopy); against the divers
  the base runs have the highest mean correlation of the three maps (0.42 for fronds, 0.82 for canopy dry mass), on 3
  to 5 sites.
- The hand labels this plan tunes on: the 2022 set Y (216 chips: Kelp 172, Little kelp 26, No kelp 10, Can't tell 8)
  and the 2020 set X (411 chips: 261, 93, 44, 13), each with its canopy and white masks (the 2,500 NAIP pixels of
  each cell) and its chips' saved NAIP pixels. On the page the labeler picks canopy colors and every cell pixel
  within a color distance of a pick is marked canopy (amendment 3). The marking alone gives another class than the
  saved one on 4 of 163 disagreement chips in 2022 and 5 of 184 in the 2020 Kelpwatch set, with a median of 0 pixels
  changed by hand. So the hand labels are, in effect, a color threshold on NAIP that the labeler set chip by chip.
- The runs' recipe: OlmoEarth v1.2 Tiny with `cluster/model_tiny.yaml`, trained by `cluster/slurm/seed_run.sbatch`
  on the `label_q2` windows (304 train windows, Q2 of 2016 to 2024 on 34 blocks of 990 m on the west coast; 44 val
  windows on 5 west-coast blocks; 8,073 and 537 habitat cells in `data/processed/habitat_cells.csv`), the checkpoint
  picked by val accuracy, then a 2024 Q2 prediction scored by `python -m kelp score`; 3 to 6 minutes per run on one
  GPU. In a window's `label` raster a 10 m pixel is 1, 0 or 255 (skipped by the loss) and takes the class of the 30 m
  cell holding its centre (`cluster/make_windows.py`).
- Not known: no NAIP pixel of the training coast has been read, so whether NAIP 2020 and 2022 cover every training
  cell, and on which days, is not known (a 2022 catalog query over the channel returned 67 quarter quads, all dated
  13 to 29 May; on the test coasts 2020 was flown on 21 and 22 May). No threshold has been tried on any pixel and no
  stratum below has been counted. The label-masking plan (`exploratory_label_masking.md`), which changes training
  labels by the model's own disputes, is frozen and not run; its arms are not compared here.

## The label rule

Fixed now; only the threshold t is tuned, once per year.

- **Imagery:** the NAIP 2020 and 2022 quarter quads from Planetary Computer (collection `naip`), read, dated and
  warped to EPSG:32611 at 0.6 m by nearest neighbour exactly as the 2020 and 2022 chip jobs read them, so each 30 m
  cell is 50 x 50 pixels on the grid of the hand-label masks. A cell has a **NAIP reading** if it passes those plans'
  NAIP rule (a quad of the year covers its centre, and every quad touching its square is dated 1 April to 30 June of
  the year) and has at least 1,250 visible pixels (below). Its pixels come from the first quad, by date then name,
  that has all of them, else each from the first quad that has it.
- **Pixels:** on the quads' own 8-bit values, NDVI = (NIR - red) / (NIR + red), and a pixel with NIR + red = 0 is not
  canopy. A pixel is **white** (glint, foam) if its red, green and blue display values under the year's hand-label
  stretch (set X's for 2020, set Y's for 2022) are all 150 or more, the label page's rule. White pixels and pixels no
  quad has are not visible. A visible pixel is **canopy** if its NDVI is t or more.
- **Share and class:** s = canopy pixels / visible pixels. NAIP **kelp** if s is 0.20 or more, NAIP **none** if s is
  under 0.01, and left out (255) in between, the hand labels' lines (Kelp, No kelp, Little kelp). This keeps the form
  of Kelpwatch's rule (kelp at 0.2 or more, none at 0, between left out), with the lines of the labels the runs are
  judged by. The runs keep training on two classes: training on the share itself would make the task a regression
  and change more than the labels, so it is not done here.
- The rule is applied only to the training coast's cells in 2020 and 2022 and to the chips of sets X, Y, W and V;
  never to a 2024 pixel.

## Tuning and checking the rule

- **Tuning, per year, on that year's hand labels only** (set X for 2020, set Y for 2022; never a 2024 label): t runs
  from -0.30 to 0.70 in steps of 0.01. For each t, every chip of the set that is not Can't tell gets the rule's class
  from its cell's pixels, and t is the value with the highest **balanced agreement**: the mean, over the three hand
  classes (Kelp, Little kelp, No kelp), of the share of that class's chips the rule puts in the same class. Ties go
  to the middle of the tied values (the lower of the two middle ones if their number is even). The three classes
  count alike because the sets hold few No kelp chips (10 in Y, 44 in X), and the none line at 1% is where false
  canopy over open water would show.
- Reported with it: the balanced agreement over the grid, and, at the chosen t, the share of the hand masks' canopy
  pixels the rule calls canopy and the share of their other visible pixels it calls canopy.
- **Check 1, across coasts, in each year:** t tuned the same way on the middle-coast chips alone classes the
  far-coast chips, and the reverse, so each chip of the year is classed once by a t that did not see it. **Gate,** per
  year: at least 80% of the hand Kelp chips come out NAIP kelp, and at least 80% of the hand No kelp chips come out
  NAIP none; a class with fewer than 10 chips in a year is reported and not gated. Reported: the full table of NAIP
  class against hand class, beside the same table at the year's final t.
- **Stops on the labels,** checked before any chip of W or V is made: in a year, fewer than 90% of the train and val
  cells have a NAIP reading; or under 60% of the training coast's open-water cells with a NAIP reading (Kelpwatch
  none, and no Kelpwatch kelp cell within two cells) are NAIP none; or a two-year arm (below) has fewer than 200 kelp
  or 2,000 none cells in its train windows, or fewer than 20 kelp or 200 none cells in its val windows, over the two
  years. The 60% comes from the no-kelp decoys of the censuses, where the labeler marked No kelp on 63 and Little kelp
  on 23 of 100: a rule that agrees with the labeler should reach it, and one that floods open water with false canopy
  should not. The floors on counts were set without counting any cell. If check 1's gate or any stop fails, the job
  stops before any training label is written, and this plan is amended first.
- **Check 2, on the training coast:** the blind check sets W and V below.
- Also reported: per quad of the training coast, its date, the cells it serves, and the share of visible pixels
  called canopy on its open-water cells.

## Check sets on the training coast (W for 2020, V for 2022)

- Each year's train and val cells with a NAIP reading are split by their NAIP class and Kelpwatch's Q2 class:
  a. NAIP kelp, Kelpwatch none or between (NAIP adds kelp);
  b. NAIP none, Kelpwatch kelp (NAIP drops kelp);
  c. NAIP between, Kelpwatch none (NAIP takes out a none label);
  d. both kelp;
  e. both none, within two cells (about 60 m) of a cell either source calls kelp.
- **15 cells per stratum,** a simple random sample of that stratum's cells in cells-file row order, drawn with numpy
  `default_rng([year, 51])`, one `choice` call per stratum in the order above; a stratum with fewer is taken whole.
  **10 repeats per set:** chips of the same year's set (X or Y), drawn with `default_rng([year, 52])` in id order, each
  drawn again from its saved pixels and checked pixel for pixel against that chip. Each set's list is shuffled once
  with `default_rng([year, 53])`; ids W001 on (2020) and V001 on (2022); at most 85 chips per set.
- Chips are fetched and drawn as sets X and Y were (the same quad reading and seam rule, 300 m chips, the set's own
  stretch recomputed from its saved pixels and checked against its summary), in `hand_labels/naip2020_west/` and
  `naip2022_west/`. Before labeling, the log prints only the number of chips per set; which stratum each chip is in
  stays in the key folders on AICR until the labels are committed.
- The same labeler, one pass per set, on the same page (`label.html`, unchanged), blind to both classes and the
  stratum. The files `labels_<set>.csv` are committed to git before any key is read.
- **Gate,** on the chips that are not Can't tell: the hand class must equal the NAIP class (Kelp in strata a and d,
  No kelp in b and e) on at least 80%, in each of strata a, b, d and e over W and V together, and in each year over
  those four strata together. Little kelp counts as a mismatch, since the hand classes and the rule use the same
  lines. A stratum with fewer than 10 such chips over the two years is reported and not gated. If any gated share is
  below 80%, no training label set is built, and this plan is amended first.
- Reported per stratum and set: the four hand classes; in a, how many say Kelp (a Kelpwatch miss the NAIP labels
  fix) and how many No kelp (false kelp they add); in b, the reverse; stratum c's classes; the repeats (how often the
  class, read as 1, 0 or `?`, matches the first label; flag below 80%).

## The arms

Five runs each, seeds 0 to 4, OlmoEarth v1.2 Tiny with `model_tiny.yaml` through `seed_run.sbatch`, as the base runs.
Only the labels change, and for three arms the windows. Each arm picks its checkpoint by val accuracy on its own
labels, so no Kelpwatch label reaches the `naip` arm.

| Arm | Train and val windows | Labels |
|---|---|---|
| `kw` | all years (304 and 44) | Kelpwatch: the five `ts_base` runs, if the copy check passes |
| `kw2y` | 2020 and 2022 only | Kelpwatch, on the cells with a NAIP reading |
| `naip` | 2020 and 2022 only | NAIP, on the cells with a NAIP reading |
| `both` | 2020 and 2022 only | on the cells with a NAIP reading: kelp if either says kelp, none if both say none, else left out |

- `kw2y` is added to the three arms asked for. It trains on the same windows and cells as `naip` and `both` with
  Kelpwatch's labels, so `naip` against `kw2y` and `both` against `kw2y` change only the labels. `kw2y` against `kw`
  compares the two-year recipe with the base recipe, which differ in more than the years: `kw` also trained on the
  west coast's 2024 windows (the judged year), on every cell rather than only those with a NAIP reading, and picked
  its checkpoint on 44 val windows rather than 10.
- `both` uses the same two years so that the three two-year arms differ only in their labels. A `both` arm on all nine
  years (Kelpwatch's labels in the other seven) is not run: it would label the same thin canopy kelp in two years and
  none or left out in seven, and change only two of its nine years.
- Why this combination rule: where only Kelpwatch calls kelp, the hand labels mostly show Kelp (above), so Kelpwatch's
  kelp is kept; where Kelpwatch calls none, NAIP often shows canopy, so NAIP's kelp is kept too. It was chosen after
  the censuses were read. A quarter Kelpwatch marks missing counts as neither kelp nor none.

## Dataset and the copy check

- **Experiment dataset `$PROJ/rsl_naiplab`:** rsl_landsat's config and its label_q2 and predict_2024 windows, with
  only their Sentinel-2 and `label` layers copied (md5 of every copied file against its source), and three new window
  groups, `nl_kw2y`, `nl_naip` and `nl_both`. Each new group holds copies of the 2020 and 2022 train and val windows
  of label_q2 (the same names, bounds, periods and split tags, their Sentinel-2 copied byte for byte), whose `label`
  layer holds that arm's labels, written by `make_windows.py`'s rule (a 10 m pixel takes the class of the cell
  holding its centre, 255 where it straddles two cells that differ). Nothing is written in rsl_landsat.
- **How the arms run:** `seed_run.sbatch` with `TRAIN_GROUPS` set to the arm's group and `BASE_YAML` set to
  `cluster/model_tiny_nl_<arm>.yaml`, which is `model_tiny.yaml` with only `val_config`'s group changed to the arm's
  group. The target layer stays `label`, and Studio's test split stays on label_q2's test windows with Kelpwatch's
  labels, so it measures agreement with Kelpwatch only.
- Reported before any run: per arm, year and split, the cells and labeled pixels that are kelp, none and left out,
  and for 2020 and 2022 the train cells by NAIP class against Kelpwatch class.
- **Copy check:** one run with Kelpwatch's labels on all label_q2 windows of the experiment dataset (`nl_kwcopy_0`,
  seed 0), trained, predicted and scored as the arms. If its matches on the 158 clear cells of the 2024 census fall
  outside the range of the ten Kelpwatch-only runs (`ts_base` 92 to 114, `docs/hand_labels.md`, and the five `ls_s2`
  runs from job 1993305), `kw` is trained again on the experiment dataset (seeds 0 to 4) and replaces `ts_base` here.

## The 2024 maps and the cells to label (set K)

- **Maps,** on the 9,926 kept cells of the 2024 census, each OlmoEarth map the 3-of-5 call of its runs (kelp where at
  least 3 of the 5 call kelp; a run with no call counts as not calling kelp): Kelpwatch (its Q2 class), `kw`, `s2`
  (the Landsat plan's rerun of the base recipe, as a yardstick), `kw2y`, `naip` and `both`. A run that fails the map
  gate or crashes is rerun with the same line.
- **Order:** settled on 2026-12-01. The random-sample chips (sets S, T and U) were made and the owner decided not to
  label them, so set K stands alone and item 6 below is not reported.
- **To be labeled:** every kept cell where the 3-of-5 call of `kw2y`, `naip` or `both` (and of `kw`, if retrained)
  differs from Kelpwatch and no earlier 2024 label covers it (sets H, C, P, L and D). With the cells of those sets,
  every cell where one of these maps differs from Kelpwatch is then labeled. The maps are 0 or 1, so every
  disagreement between two of them is labeled.
- **At most 400 such cells:** each gets a chip. **More than 400:** 400 are drawn as a stratified simple random sample.
  Each stratum is one pattern of the new maps' calls (kelp or none for `kw2y`, `naip`, `both`, and `kw` if
  retrained), the strata taken in the order of the pattern read as a binary number with `kw2y` first. The 400 are
  allocated in proportion to the strata's sizes by largest remainders; a stratum allocated fewer than 10 gets 10, or
  all of it if smaller. Each stratum's cells are drawn in cells-file row order with `default_rng([2024, 64])`, one
  `choice` call per stratum. Items 2 to 4 then change as set out there.
- **Chips:** set K in `hand_labels/naip2024_nl/`, ids K001 on: the cells to be labeled (or drawn); **50 decoys,** 25
  kept cells where Kelpwatch and every OlmoEarth map above call kelp and 25 where all call none, as in the censuses,
  drawn from the kept cells that no chip of sets H, C, P, L or D covers (set S's unlabeled chips do not count), in
  cells-file row order, kelp first, with `default_rng([2024, 61])`; and **10 repeats,** census cells of sets H and C
  that no later set (P, L or D) has repeated, in cells-file row order, drawn with `default_rng([2024, 62])`, each
  drawn again from its first chip's saved pixels and checked pixel for pixel, and also fetched again from the source.
  The list is shuffled once with `default_rng([2024, 63])`. Each chip is fetched and drawn as the 2024 chips were
  (USDA's NAIP image service, the first set's stretch, the same checks), exactly as the Landsat-on-NAIP plan's Chips
  section sets out.
- The same labeler, one pass, after the earlier sets, on the same page, blind to every map's call and to which chips
  are decoys or repeats; `labels_<set>.csv` committed before the estimate job reads any key. A cell labeled twice
  keeps its first label, the sets read in the order H, C, P, L, D, K. The estimate runs once set K is labeled, and
  stops if a cell that should be labeled has no label.

## What a win would mean

Stated before any number is computed:

- An arm trained on NAIP labels is judged by NAIP. The hand labels are a color threshold on NAIP pixels that the
  labeler set chip by chip, and the rule here is a color threshold on NAIP pixels tuned to agree with them, with the
  same class lines. So if `naip` or `both` comes out closer to NAIP, it reads **"closer to NAIP"**: closer to what one
  person marks as canopy on one NAIP day a year. It does not read "more accurate".
- The mirror holds for `kw` and `kw2y`: against Kelpwatch they agree best by construction.
- Judging on 2024 weakens the link but does not remove it: the rule never saw a 2024 pixel or label, and 2024 was
  flown on other days, but the labeler and the color logic are the same.
- Planet's September maps and the SBC LTER divers stay the only checks here outside NAIP and Landsat
  (`docs/independent_refs.md`), and both are weak: September is not Q2, and the divers count kelp on a few reefs.
  AVIRIS-NG (`docs/aviris.md`) is a third such source, but it covers spring 2022 only, a year this plan does not
  judge, and it is not used here.

## What is reported (no decision)

Labels are read as before: Kelp 1, No kelp 0, `?` (Little kelp or Can't tell).

1. **The rule and the labels:** t per year with the balanced agreement over the grid and the pixel shares at the
   chosen t; check 1 and its gate; the stops; the quad lines; check 2 and its gate; the label counts per arm, year
   and split.
2. **Each pair of 2024 maps where they differ, by the census rule:** `naip` against `kw2y` (the label source), `both`
   against `kw2y`, `naip` against `both`, `kw2y` against `kw` (the two-year recipe against the base recipe), `naip`
   against `kw`, `s2` against `kw` (a rerun with the same inputs), and each of `kw2y`, `naip` and `both` against
   Kelpwatch. On the cells where the two maps differ, A cells where the first matches NAIP, B where the second does,
   and U `?`. The accuracy difference over the N = 9,926 kept cells lies between (A - B - U) / N and (A - B + U) / N;
   the first map is **closer to NAIP** if the lower bound is above 0, the second if the upper bound is below 0, and
   otherwise there is **no clear difference**. With each pair: its differing cells split by which map calls kelp,
   with NAIP Kelp, No kelp and `?` in each part, and each map's number of kelp cells on the kept cells. If set K was
   sampled, a pair that differs on sampled cells gets its bounds as the random-sample plan builds its intervals: on
   each sampled stratum the pair uses, the count where the first map matches NAIP and the count where the second does
   each get an exact hypergeometric interval at level 1 - 0.05 / m (m the sampled strata the pair uses); the lower
   bound takes the first count's lower ends and the upper bound the second count's lower ends, with the labeled cells
   outside the sample at their counts, and the census rule's wording applies to those bounds. The split is then
   counts of the drawn cells.
3. **Per run:** each run's matches on its clear labeled cells, the mean per arm, and the exact permutation p over runs
   (all 252 splits) for `naip` minus `kw2y`, `both` minus `kw2y`, `kw2y` minus `kw` and `naip` minus `kw`,
   uncorrected and descriptive only, since the cells set K adds are chosen by the arms' own 3-of-5 calls (counts of
   the drawn cells if set K was sampled). Also, per run, the kept cells where that run's call differs from Kelpwatch
   and no label covers it. **Count-matched,** on the **fixed cells** (the clear cells of the Landsat-on-NAIP plan's
   2024 completed set, labeled before any new arm predicted, so the same for every run): for `naip` and for `both`,
   each of its runs' matches, each `kw2y` run's matches, and each `kw2y` run's matches when it is called again on the
   kept cells by its own `prob` with kelp on as many cells as the arm's runs call on average (rounded; highest `prob`
   first, ties by station), with the exact permutation p for the arm against `kw2y` and against the count-matched
   `kw2y`.
4. **By coast** (middle, far): A, B and U for `naip` against `kw2y` and `both` against `kw2y` (counts only if set K
   was sampled).
5. **Agreement with Kelpwatch,** 2024 Q2, middle and far coasts: AP, F1 as called, precision and recall per run
   (`kelp/seeds.py`, as in the Landsat plan's `runs_2024.csv`), the arm means and the same four permutation p, and
   Studio's test split. These measure agreement with Kelpwatch only.
6. **Not reported.** The owner chose on 2026-12-01 not to label sets S, T and U, so there are no random-sample lines
   for 2024. (The draft read that plan's lines 2 to 4 for all six maps here, once set S was labeled.)
7. **Planet and the divers,** if the optional job runs: the independent-reference lines for the 3-of-5 maps of
   `kw2y`, `naip` and `both`, beside `kw`'s. The only lines here not made from NAIP or Landsat.
8. **Checks:** `kw` against Kelpwatch must give the census's A, B and U (103, 55, 60) while `kw` is `ts_base`, and `s2`
   against `ts_base` the Landsat-on-NAIP estimate's 2024 line; the copy check; set K's decoys (how often a clear label
   matches the class all maps give; flag below 80%) and repeats (how often the class, read as 1, 0 or `?`, matches the
   first label; flag below 80%), with every reading noted if either flags; and how many repeats came back the same
   when fetched again.

**How it is described.** Each pair is described as which map NAIP backs where the two differ, in 2024 Q2 on the two
test coasts, naming the maps ("the map trained on NAIP labels is closer to NAIP than the map trained on Kelpwatch
labels from the same windows"), never as either map's accuracy. Every reading that favours `naip` or `both` is given
with the first point of "What a win would mean". Every "no clear difference" comes with A, B and U, and every reading
with the split by which map calls kelp, since where maps disagree NAIP mostly backs the one that calls kelp. On the
fixed cells, an arm "matches NAIP better than `kw2y`" only if its mean matches are higher than both `kw2y`'s and the
count-matched `kw2y`'s, each with p < 0.05; higher than `kw2y`'s only is written "calls more kelp; the fixed cells
cannot tell this from kelp placed better". The mirror case is "matches NAIP worse" or "calls less kelp", and anything
else "no clear difference on the fixed cells", as in the label-masking plan. `kw2y` against `kw` is described as the
two-year recipe against the base recipe, with the differences listed under "The arms"; it and `s2` against `kw` are
given beside `naip` against `kw2y` as yardsticks. The Kelpwatch lines are agreement with Kelpwatch. Each result is set
beside the expectation below.

## Expectation (written before any of it is computed; not a test)

- The NAIP labels mark more training cells kelp than Kelpwatch does in both years, mostly cells Kelpwatch calls none
  or leaves out at bed edges (stratum a larger than b), and leave many cells out between the lines.
- t differs between 2020 and 2022.
- `naip` calls more kelp in 2024 than `kw2y` and `kw`, and is closer to NAIP than `kw2y` where they differ, mostly
  because it calls more partial canopy: the split shows how much, and the count-matched `kw2y` closes much of the gap
  on the fixed cells. It agrees less with Kelpwatch. `both` calls the most kelp of the two-year arms. `kw2y` differs
  from `kw` by more than `s2` does.

## Known limits

- Exploratory: the question, the combination rule, the check strata and the stops were chosen after the censuses
  were read.
- Circular, as "What a win would mean" sets out: a win for `naip` or `both` is "closer to NAIP".
- The rule and the hand labels look at the same images, so checks 1 and 2 compare the rule with the labeler, not NAIP
  with the canopy: a tide, timing or glare effect in an image passes both. One NAIP day per year (floating canopy falls
  about 15% per 1 m of tide), against April-to-June composites and Kelpwatch's quarterly mean.
- One labeler, who knows this design and wrote the expectation. The expectation was written on 2026-12-01 and not
  revised after the results the update lists, which the owner had seen before this commit (among them the
  added-kelp counts, which bear on `naip` and `both`). Sets W and V are known to be training-coast cells,
  and nearly every chip of set K is a disagreement of an arm, with 50 decoys among them. The rule is tuned to agree
  with one person's marking.
- One NDVI threshold per year on NAIP's 8-bit values, which are not calibrated reflectance and can differ between
  quads and flight lines; tuned on test-coast quads and used on training-coast quads. No land or boat mask (the
  habitat cells lie seaward of Kelpwatch's shore strip). The tuning chips are mostly disagreement cells with canopy;
  open water rests on the balanced agreement, the open-water stop, stratum e and the quad lines.
- The gates are point rules on about 30 chips per stratum (check 2) and on the year's chips of each class (check 1),
  so they can stop labels that are fine by chance, or pass labels slightly below their lines.
- "NAIP only" covers the class of each trained cell. Which cells are trained and scored, the habitat zone of
  Kelpwatch's station list, comes from Kelpwatch in every arm.
- The two-year arms train on 2 of 9 years and pick their checkpoints on 10 val windows, where val accuracy rests
  mostly on none pixels, so their runs may spread more than the base runs. `kw` also trained on 2024's west-coast
  windows, so a 2024 lead of `kw` over the two-year arms may partly come from seeing the judged year.
- One test year: 2020 and 2022 are not judged, because their hand labels tuned the rule and their NAIP flights made
  the labels.
- A census of disagreements says which map NAIP backs where two maps differ, not any map's accuracy, and a reading is
  largely which map calls more partial canopy. The count-matched line covers only the fixed cells, not the cells only
  the new arms call kelp. With no random-sample lines, nothing here reads the kept cells where all maps agree.
- Sentinel-2 only, as the base runs.

## Run (each AICR job needs the owner's go-ahead with its cost)

1. Code, written after this file is committed and before any job, with tests on stand-in rasters: the rule, the
   tuning, the training-coast labels, the stops and the check-set draws in `kelp/naip_labels.py`; the chips of W, V
   and K in `kelp/handlabels/naip_labels_sample.py`, reusing the Landsat-on-NAIP chip code; the estimate in
   `kelp/handlabels/naip_labels_estimate.py`; the three configs `cluster/model_tiny_nl_<arm>.yaml`; the jobs below and
   their CLI entries.
2. `cluster/slurm/naip_labels.sbatch` (CPU with network to Planetary Computer; 4 cores, 16 GB, 3 h limit, about 20 to
   60 minutes): tunes t on sets X and Y from their saved pixels, runs check 1, reads the training coast's NAIP 2020 and
   2022, writes the label tables, checks the stops and makes sets W and V (`python -m kelp naip-labels`). Only the
   blind chips come to the Mac.
3. The owner labels W and V (at most 170 chips, about 45 minutes) and commits the two label files.
4. `cluster/slurm/naip_labels_dataset.sbatch` (CPU, no network; 8 cores, 32 GB, 2 h limit, about 15 to 30 minutes):
   check 2 and its gate, then the experiment dataset with its three new groups and their label counts
   (`python -m kelp naip-labels-dataset`).
5. The runs, `seed_run.sbatch` one after another (`--dependency=singleton`), each on one B200 or RTX GPU (4 h limit,
   about 4 to 10 minutes): `nl_kwcopy_0` first, then `nl_kw2y_0` to `_4`, `nl_naip_0` to `_4` and `nl_both_0` to `_4`.
   16 runs, about 1.5 to 3 GPU hours; 5 more, about 0.5 to 1 GPU hour, if the copy check fails.
6. `cluster/slurm/naip_labels_chips2024.sbatch` (CPU with network to USDA's image service; 4 cores, 16 GB, 3 h limit,
   about 10 to 30 minutes), after every 2024 prediction: set K (`python -m kelp naip-labels-sample`).
7. The owner labels set K (at most about 470 chips) and commits its label file.
8. `cluster/slurm/naip_labels_estimate.sbatch` (CPU, no network; a few minutes): joins every label to the keys and
   writes the lines above (`python -m kelp naip-labels-estimate`) to `$PROJ/results/naip_labels`.
9. Optional, for line 7: copy the Sentinel-2 of the predict windows of 2016 to 2023, 2025 and 2026 from rsl_landsat
   into the experiment dataset (CPU, md5-checked, about 10 to 30 minutes), then `predict_years.sbatch`, given a
   dataset option, for the 15 arm runs over those years (about 1.5 GPU hours), then the independent-reference lines
   (CPU, minutes).

In all: about 1.5 to 3 GPU hours, up to about 5.5 with the retrained `kw` and the optional years, and about 1.5 to
2.5 CPU hours.
