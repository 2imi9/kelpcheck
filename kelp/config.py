"""Shared paths, region, and label rules for the kelp thesis.

Every script imports from here so the rules in docs/handoff.md section 4 live in one place.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
OUTPUTS = ROOT / "outputs"

# Kelpwatch (SBC LTER, EDI knb-lter-sbc.74). Revision 35 was published 2026-10-25 and runs to 2026 Q3.
# EDI now requires a login, so we pull the same file from the LTER DataONE member node.
KELPWATCH_REVISION = 35
KELPWATCH_DOI = "10.6073/pasta/199e039caf48cfd56b4504a67de83b86"
KELPWATCH_URL = (
    "https://gmn.lternet.edu/mn/v2/object/"
    "https:%2F%2Fpasta.lternet.edu%2Fpackage%2Fdata%2Feml%2Fknb-lter-sbc%2F74%2F35%2Fc2bea785267fa434c40a22e2239bb337"
)
KELPWATCH_SHA1 = "2501789163d57049d9d169944afd88064fd8f6c4"
KELPWATCH_RAW = RAW / "kelpwatch" / "LandsatKelpBiomass_2026_Q3_withmetadata.nc"
KELPWATCH_SBC = INTERIM / "kelpwatch_sbc.nc"

# Santa Barbara Channel box: Point Conception to past Ventura, plus the northern Channel Islands.
# Wider than the study stretches so we can pick train and test coast later.
SBC_BBOX = {"lon_min": -120.65, "lon_max": -119.00, "lat_min": 33.85, "lat_max": 34.65}

# Kelpwatch pixel size. Canopy area is in m^2 per 30 m pixel, so fraction = area / 900.
PIXEL_M = 30.0
PIXEL_AREA_M2 = PIXEL_M * PIXEL_M

# Label rules (docs/handoff.md section 4).
YEARS = (2016, 2024)  # inclusive; Sentinel-2 and Kelpwatch overlap
PRESENT_MIN_FRACTION = 0.2  # fraction >= 0.2 is "kelp present"
# fraction == 0 in a habitat cell is "no kelp"; 0 < fraction < 0.2 is excluded (not trained, not scored)
# Habitat = every Kelpwatch station. The file only stores pixels that had kelp at least once in 1984-2026,
# so the station list already is the ever-kelp zone. No buffer: cells outside it have no Kelpwatch record,
# and on the shore side they sit in the masked coastal strip, where "no record" does not mean "no kelp".
HABITAT_BUFFER_CELLS = 0

# Mainland Channel only. Islands sit below MAINLAND_MIN_LAT; the open coast north of Point Conception is left out.
MAINLAND_MIN_LAT = 34.12
NORTH_OF_CONCEPTION = {"lat_min": 34.46, "lon_max": -120.46}

# Stretches by block-center longitude. Gaviota to Refugio is a natural ~5 km gap with almost no kelp,
# and a 2-block gap separates the test stretch from the far test stretch.
STRETCHES = {
    "west": (-120.50, -120.21),  # Point Conception to Gaviota: training coast ("seen")
    "middle": (-120.16, -119.85),  # Refugio to Goleta Point: test coast ("unseen"), includes Arroyo Quemado
    "east": (-119.83, -119.25),  # Santa Barbara to Ventura: optional far test, low kelp, includes Mohawk
}
# Blocks are grouped into along-shore runs so neighbouring blocks share a role.
RUN_BLOCKS = 2
# Role cycle over runs, per stretch. pool_* are held back from the base model for the Q2c label test.
ROLE_CYCLE = {
    "west": ["train", "train", "val", "train", "train", "test_seen", "train", "train", "pool_seen", "train"],
    "middle": ["test_unseen", "test_unseen", "pool_unseen", "test_unseen", "test_unseen"],
    "east": ["test_far"],
}
OE_SPLIT = {"train": "train", "val": "val", "test_seen": "test", "test_unseen": "test", "test_far": "test"}

# Train and test stretches must be at least this far apart.
MIN_SPLIT_GAP_M = 1000.0

# Blocks of 33 x 33 Kelpwatch cells (990 m) aligned to the 30 m grid, so no cell is split.
# Used to group labels into Studio tasks and as the ~1 km cells for the Q2b ranking.
BLOCK_CELLS = 33
BLOCK_M = BLOCK_CELLS * PIXEL_M

# NASA MUR SST, monthly, from NOAA CoastWatch ERDDAP (same data as PO.DAAC, no login needed).
MUR_MONTHLY_RAW = RAW / "mur" / "jplMURSST41mday_sbc_200206_202609.nc"
SST_BASELINE_YEARS = (2003, 2024)  # full years used for the monthly climatology

# UTM zone 11N covers the whole Channel; used for distances and buffers.
UTM_CRS = "EPSG:32611"
