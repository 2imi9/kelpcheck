# A plain random sample of the test coasts, labeled on NAIP (2026-12-16)

Written after the earlier hand labels and results were read, before any cell below is drawn and before any of its code
is written. Reviewed once and revised. It changes nothing in earlier plans. The git commit that adds this file freezes
it.

## Why

The labels so far are mostly cells where our own maps differ from Kelpwatch. The scoring tool this sample is for counts
pixels and has no weights, so a score that is fair to any model needs cells drawn with equal chance.

## Cells that can be drawn (the frame)

A cell and year, for 2020, 2022 and 2024, April to June, that meets all of these:

1. It is a habitat cell with role `test_unseen` (middle coast) or `test_far` (far coast). The `pool_unseen` blocks are
   left out, because the label-pool test trained on them.
2. It passes that year's NAIP rule as the earlier chip jobs coded it: imagery covers its centre, and all imagery
   touching its square is dated 1 April to 30 June. This drops the far coast's east end in 2024.
3. Sentinel-2 has data on all its pixels in at least one of the three 30-day periods.

Kelpwatch's value and our models' calls play no part. Cells where Kelpwatch shows canopy under 20%, or has no value,
can be drawn. The habitat list itself is Kelpwatch's: cells that held canopy at least once since 1984.

## Draw

- **500 cell-years**, shared over six groups in this order: 2020 middle, 2020 far, 2022 middle, 2022 far, 2024 middle,
  2024 far. Shares are proportional to group size, by largest remainders; a tie goes to the earlier group.
- Within a group, a simple random sample without replacement, cells in cells-file row order, with numpy
  `default_rng([2024, 2022, 2020, 71])` and one `choice` call per group in the order above.
- **Cells already labeled** keep their first label and get no new chip. The sets count in this order: H, C, P, L, D
  (2024); Y, Q, M, E (2022); X, R, N, F (2020). No other set counts. Sets S, T and U were never labeled, so their
  cells get new chips.
- **30 repeats:** 10 per year, drawn from that year's new chips with `default_rng([year, 72])`, shown a second time.
- Each year's list is shuffled once with `default_rng([year, 73])`. Sets: A (2024), B (2022), G (2020).
- No decoys. At most 530 chips.

## Chips and labeling

- Chips are fetched and drawn as that year's earlier chips were, with the same checks.
- Same page, same four classes. The labeler sees no map and no repeat mark. The log shows only group sizes and chip
  counts. The label files are committed before any key is read.
- Where a chip was shown twice, the first one shown counts.
- Earlier sets took 36 minutes for 216 chips and about two hours for 411. This should take 1.5 to 2.5 hours, over as
  many days as needed.

## What stops the work

- A group is empty, the draw is not 500, or a chip fails its checks: the job stops and this plan is amended first.
- Fewer than 24 of the 30 repeats keep their class (read as Kelp, No kelp or unclear): no score is released, and this
  plan is amended first.

## The test mask

| Hand label | Mask value |
|---|---|
| Kelp (canopy 20% or more) | 1 |
| No kelp (under 1%) | 0 |
| Little kelp, Can't tell | 255, ignored |
| Every pixel outside a drawn cell | 255, ignored |

- One 1,280 m window per 990 m block and year, built as the training windows are (`cluster/make_windows.py`). Each cell
  belongs to one block, so it is in exactly one mask.
- A 10 m pixel takes the class of the cell that holds its centre, as in training. This sets the mask 5 m off the true
  square, for every model alike.
- A cell has 9 pixels in zone 11. West of 120 W the grid is rotated and the number can differ, so pixels per cell are
  reported.

## Scores

- **In the harness:** mIoU, and F1, precision and recall averaged over the two classes.
- **Outside the harness,** on the same pixels: F1, precision and recall for kelp alone. Each is given three ways:
  unclear cells ignored, counted as kelp, and counted as none.
- **Kelpwatch as a map:** kelp at 20% canopy or more, else none. Cells where it has no value are dropped for every map
  in that comparison. It is also given without the cells it shows between 0 and 20%.
- **The two references side by side** use only cells clear in both.
- **The model trained on NAIP-made labels** is scored on 2024 only, because its color rule was tuned on hand labels
  from 2020 and 2022.

## What 500 cells can show

Suppose a third of the cells are unclear, so about 335 are scored and about 90 are kelp. Rough 95% margins:

| Quantity | Three years | 2024 alone |
|---|---|---|
| Agreement, if near 90% | 3 points | 6 points |
| Share of kelp found, if near 90% | 6 points | 11 points |
| Agreement gap between two models that differ on 5% of cells | 2.4 points | 4 points |

Neighbouring cells are alike, so the true margins are wider. No margin is worked out for mIoU.

## Limits

- One labeler, who knows the design and the earlier results.
- One NAIP day per year against a three-month input.
- Two coasts in one channel.
- Ignoring Little kelp hides a map's mistakes on thin canopy, which is why the other two readings are given.
- The repeats are mostly easy cells, so they say little about bed edges.

## Order of work

1. This file is frozen by the commit that adds it.
2. New code for the frame and the draw, since the existing code accepts only cells with a clear Kelpwatch class and a
   call from every run. Tests cover cells between 0 and 20%, with no value, and with no call.
3. One CPU job on the cluster, with the owner's go-ahead. The last one took 5 min 30 s.
4. The owner labels, and the files are committed.
5. The masks are built and packaged.
