# Outline of the write-up (draft)

Working title: **A kelp map that knows where to check? Testing a fine-tuned Earth foundation model, and its
confidence, against references it never learned from.** One or two sentences per section; numbers from the README
and `docs/`.

## 1. Introduction

- Giant kelp forests are foundation habitats that collapse in marine heatwaves; managers follow them with
  satellite maps such as Kelpwatch (Landsat, 30 m, quarterly).
- Earth foundation models (here OlmoEarth) can be fine-tuned into a kelp map from a few labels, and their confidence
  is often used to decide where a person should check.
- The labels they learn from and are scored against are themselves a product (Kelpwatch), so a model can look right,
  and look sure where it is right, while sharing that product's mistakes.
- Questions: can OlmoEarth map kelp on coasts it never saw (Q1, Q2c), does its confidence find its errors (Q2a, Q2b),
  which map matches independent references where the maps disagree (NAIP, Planet, divers), how a checker should spend
  a few labels, and is the map useful for ecology (Q3, canopy and warm water).

## 2. Study area and data

- The Santa Barbara Channel in 30 m habitat cells: train on the west coast, test on the middle and far coasts
  (Figure 1).
- Sentinel-2 L2A (April to June), Kelpwatch quarterly labels, NAIP aerial images (0.6 m) of 2020, 2022 and 2024,
  Planet's September maps, diver surveys, and sea surface temperature for Q3.

## 3. Methods

- Model: OlmoEarth v1.2 Tiny fine-tuned on Kelpwatch labels; five local runs (seeds), kelp where at least 3 of 5 call
  kelp; Studio runs as a check.
- Baselines: two indices (KD, band 6 minus band 4, and NDVI) with cutoffs set on the train coast.
- Confidence: u = 1 - |2P - 1|; ROC AUC of u for errors and the review curve, intervals by resampling whole
  along-shore runs.
- Blind NAIP labels: the labeler marks canopy pixels on each chip without seeing any map; a census of every
  disagreement gives bounds (A - B - U) / N to (A - B + U) / N; samples are drawn and estimated with oe-inferencex.
- Every test was written down before its data was read (protocols/: the first files are frozen by a SHA-256 in the
  README, the later ones by the git commit that adds them), and each result says whether it is preregistered or
  exploratory.

## 4. Results

- Against Kelpwatch the map is very good on the held-out coasts in most years (Figure 5), and confidence finds the
  disagreements (AUC 0.93 to 0.99; the least sure 10% of cells hold 80 to 99% of them) (Figure 3).
- Q1: not shown to beat a simple index against Kelpwatch; Q2b: confidence orders cells better than NDVI, not clearly
  better than KD; Q2c: labels from a new coast do not detectably help (Figure 4).
- NAIP censuses (preregistered): OlmoEarth closer in 2020 (+0.11 to +0.97 points), Kelpwatch closer in 2022 (-1.34 to
  -0.94), no clear difference in 2024 (-0.12 to +1.09) or over all three years (-0.44 to +0.39) (Figure 2).
- On NAIP 2020 a fixed index did better than the model where the two differ: KD ahead by 0.4 to 4.3 points
  (preregistered).
- Confidence against NAIP: no relation in 2024 (pooled AUC 0.50 to 0.62), reversed in 2022 (0.11 to 0.29), and in 2020
  the preregistered like-with-like test could not run (too few errors per group; pooled 0.44 to 0.53).
- Planet and divers: no clear difference between OlmoEarth and Kelpwatch (preregistered).
- AVIRIS-NG 2022 (preregistered): no decision, since the footprint rule failed its check on the cells both maps call
  empty, so NAIP's 2022 answer stands alone; reported only, both rules' bounds lie on Kelpwatch's side, as NAIP's do
  (the cover rule's not robustly), and the NAIP labels agree with the instrument on 132 of 134 cells clear in both.
- Landsat 8/9 as a second input (preregistered): the far-coast map agrees more with Kelpwatch (AP +0.047, p 0.008),
  and a simple index with both sensors ranks more like Kelpwatch still. On NAIP, with every disagreement labeled
  (exploratory), it is not clearly closer than Sentinel-2 alone over 2020 to 2024 (-0.30 to +0.40 points), and Landsat
  alone is further from NAIP.
- Q3: canopy is lower when the water is warm on all three stretches (Spearman -0.37 to -0.50, preregistered).
- By year: in 2026, a low-kelp year, the runs call about 1.5 times Kelpwatch's area (Figure 5).
- Spending labels (exploratory replay on the three censuses): random samples read by oe-inferencex never named a map
  a census rules out and held the census range 98 to 99% of the time; 40 random labels found 2022's answer 97% of the
  time, while the 40 least sure cells could not tell and held fewer of OlmoEarth's real errors than random cells.
  Choosing by confidence with weights (oe-inferencex's confidence design) stayed valid, holding the census 99.9 to 100%
  of the time, but saved no labels: it found 2022's answer at 40 labels 61% of the time against 97 to 99% for random, since
  the runs' confidence does not separate OlmoEarth's errors among the disagreements.

## 5. Discussion

- Label-bias inheritance: the model learns Kelpwatch well, including where Kelpwatch is wrong, so its scores and its
  confidence against Kelpwatch say little about the sea. This is not overfitting: it holds on coasts it never saw.
- What the disagreements are: in all three NAIP years NAIP backs the map that calls kelp on 408 of 449 clear cells, so
  most disagreements are partial canopy one map misses; which map "wins" a census then depends on which calls more of
  it that year (exploratory).
- Why the yearly answers differ: the mix of the two kinds of disagreement changes by year, which is why the 2020 plan
  compared like with like.
- What "knows where to check" can and cannot mean: confidence can order checks against the labels it learned from;
  an honest error estimate needs labels from outside, drawn by design (oe-inferencex), not by confidence. The
  label-budget replays show this on the census labels: confidence-chosen cells can be used only with weights (Zrnic
  and Candès 2024; Kossen et al. 2021), and with weights they stayed valid but saved nothing, since in 2022 the surest
  fifth of the disagreements was wrong in 30 of 34 cells.
- Next steps: independent, well-located references (drones, divers, small robots) sampled by design.
- Limits: one labeler; NAIP is one day against a quarterly map; Kelpwatch's 20% canopy line; two test coasts; one
  region.

## 6. Conclusion

Three or four sentences answering the title: the model maps kelp as well as its labels, its confidence finds where it
differs from those labels, and only independent references sampled by design can say where it is wrong.

## Appendix

The frozen protocols (`protocols/`), the code and jobs (`kelp/`, `cluster/`), the Lean proofs for the Q3 test
(`proofs/`), and the hand-label dataset (on Hugging Face, labels under CC BY 4.0).

## Figures

1. Study area and cell roles. 2. NAIP censuses, 2020 to 2024. 3. Confidence against Kelpwatch. 4. Extra labels by
coast. 5. Scores and called area by year.
