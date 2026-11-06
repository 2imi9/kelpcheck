# Preregistration: blind hand labels on NAIP 2024, OlmoEarth against Kelpwatch

Status: frozen. This file's SHA-256 is recorded in `README.md` ("Still to do"), before any chip was made or labeled.

Why: every "error" so far is a disagreement with Kelpwatch, not with what is on the water. Kelpwatch misses kelp in
about 30% of kelp-containing pixels, mostly where canopy covers under 20% (`HANDOFF.md` section 4), so some
disagreements may be Kelpwatch's misses. This check labels a random sample of the disagreements by eye on independent
aerial imagery, without knowing either map's answer, and asks which map matches the imagery more often.

Already seen (disclosed): the 2024 scores of the runs against Kelpwatch on these coasts (F1, precision, recall, and
counts of each kind of disagreement), and maps of both at coast scale in figures. No NAIP 2024 chip of these coasts has
been made or looked at for this check, and no cell has been chosen. Two test requests to the image service, for one
300 m square on the middle coast, returned only the image's size and extent, not its pixels.

Question: on the 2024 test coasts, where OlmoEarth and Kelpwatch disagree, which one matches what a person sees on
NAIP?

Fixed in advance:
- Imagery: NAIP 2024 at 0.6 m (red, green, blue, near-infrared) from USDA's NAIP image service
  (`apps.geo.fpac.usda.gov/geo-imagery/rest/services/naip/conus_naip/ImageServer`, 2024 tiles only). On these coasts
  it was flown between 24 May and 27 July 2024 (USDA's "2024 California Image Dates").
- Cells: the 2024 cells of the middle and far test coasts that script 08 scores (coverage >= 0.5; Kelpwatch kelp
  means >= 20% canopy, no kelp means 0, and cells in between are left out), where all five base local runs have a
  call, where a NAIP 2024 exposure covers the cell's centre, and where every exposure touching the cell was taken
  between 1 April and 30 June 2024. This leaves out the east end of the far coast, flown on 27 July.
- Two maps of these cells:
  - OlmoEarth: kelp where at least 3 of the 5 base local runs call kelp (each run's call is kelp_frac >= 0.5).
  - Kelpwatch: its 2024 Q2 label.
- Sample:
  - 100 cells at random among the cells where the two maps differ (all of them if fewer differ):
    `oe-inferencex sample <OlmoEarth map> --other <Kelpwatch map> --budget 100 --patch 1 --seed 0`. The draw depends
    on the oe-inferencex version, which the job prints.
  - 50 decoys at random among the cells where the maps agree, with numpy `default_rng([0, 1])`: 25 where both say
    kelp, 25 where both say no kelp. They hide which chips are disagreements and check the labels.
- Chips: for each cell, true color and color infrared (near-infrared, red, green) of the 300 m square around it at
  0.6 m, from the raw pixel values, with the 30 m cell outlined just outside its edge and one brightness stretch
  shared by all chips. Nothing else is shown: no map class, label, place name, coordinates or station number.
- Order: all 150 chips are shuffled with numpy `default_rng([0, 2])` and numbered H001 to H150. The key (which chip is
  which cell, and both maps' classes) stays on AICR until the labels are saved and their SHA-256 is recorded.
- Labeler: Ziming Qi, one pass through all 150 chips in `hand_labels/label.html`. A label can be changed until the
  file is saved, and not after.
- Classes, judged inside the outline only:
  - Kelp: floating canopy covers about a fifth of the cell or more.
  - Little kelp: some floating canopy, but clearly less than a fifth.
  - No kelp: no floating canopy.
  - Can't tell: glare, surf, haze, a boat wake, an image seam, or anything else that hides the water.

Main measure: `oe-inferencex estimate` on the 100 disagreement cells, reading Kelp as kelp, No kelp as no kelp, and
Little kelp or Can't tell as `?`. inferenceX counts a `?` against both maps, so a `?` cannot favour either. It gives
each map's share right on the disagreements with exact intervals, and the difference in accuracy (OlmoEarth minus
Kelpwatch) over all compared cells with a 95% interval.

Decision, by inferenceX's own rule (the sign test while the labels are at most a fifth of the disagreements, the
interval otherwise):
- OlmoEarth closer to NAIP: inferenceX names OlmoEarth.
- Kelpwatch closer to NAIP: it names Kelpwatch.
- Otherwise: no clear difference. The result is reported as it is, with no further cuts.

Also reported, with no decision attached:
- The same comparison by coast and by direction (OlmoEarth kelp where Kelpwatch has none, and the reverse).
- Each base run's share right on the labeled disagreements.
- How many disagreement cells were labeled Little kelp or Can't tell.
- The decoys: how often a clear hand label (Kelp or No kelp) matches the class both maps give. Below 80%, the NAIP
  snapshot may not stand for the quarter, and that is reported next to the result.

Known limits, stated in advance:
- NAIP is one snapshot per place (24 May to 25 June 2024 on the cells kept). Kelpwatch is the mean of clear Landsat
  passes over April to June, and the runs read April to June Sentinel-2. Canopy changes with tide, current and growth
  within a quarter, so a snapshot can differ from both maps for real.
- One labeler, who also built the model. The blinding (shuffled chips, decoys, key kept on AICR) is the guard. A second
  labeler on the same chips would be a later, separate check.
- The result compares the two maps where they differ. It does not give either map's own accuracy.

Run after the freeze:
1. One CPU job on AICR draws the sample, fetches the chips and writes the key (`scripts/23_hand_label_sample.py` via
   `cluster/slurm/25_hand_label_chips.sbatch`). Only the chips come back to the Mac.
2. Labeling: 150 chips, about 30 to 60 minutes.
3. One CPU job on AICR joins the saved labels to the key and computes the measures above.
