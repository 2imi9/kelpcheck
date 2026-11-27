# Other checks

Moved from the README as written.

## Planet check: read this before using it

Planet and Kelpwatch agree only moderately on our cells (mean r = 0.44, F1 = 0.37 with Planet as reference).
It is not a bug: there is no polygon overlap and no position offset. They measure different things.
Planet marks any 3 m pixel with canopy, so where both see kelp Planet fills most of the 30 m cell (median
0.87 to 1.0 in seven of eight years; 0.52 in 2018) while Kelpwatch reports fractional cover (median 0.07 to
0.33). Each year 230 to 2,140 cells have Planet kelp where Kelpwatch says exactly 0, which fits Kelpwatch's
known misses in sparse canopy. So:
compare footprint with footprint when using Planet, and expect some "absent" training labels to be sparse kelp.

The preregistered comparison of OlmoEarth and Kelpwatch against Planet, and against SBC LTER divers, is in
[independent references](independent_refs.md).

## Early look at Q3

`outputs/figures/q3_sst_vs_canopy.png`. The 2014 to 2016 warm event stands out: April to June canopy fell on the
middle and far coasts (Santa Barbara to Ventura 0.40 km2 in 2014, 0.01 in 2016) and came back later (0.40 in 2021),
while the west coast rose in 2015 (`data/processed/canopy_by_stretch.csv`). **2026 Q3 is the warmest quarter in the MUR record for the west stretch
(+2.6 C).** A same-quarter correlation with canopy is weak (Spearman -0.05 to -0.17). The real Q3 analysis
needs the seasonal cycle removed from canopy and lags tested.
