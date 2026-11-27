"""rslearn's USGS M2M Landsat source with two changes (prereg_landsat_amendment1_usgs.md). The landsat layer names it
as usgs_landsat_kelp.LandsatOliTirsDay; env.sh puts cluster/ on PYTHONPATH.

- Only daytime scenes from both sensors are listed: product IDs LC08 or LC09 with a WRS-2 row of 1 to 122 (rows 123
  to 248 are night passes). The USGS dataset also holds OLI-only (LO), TIRS-only (LT) and night scenes, which lack
  bands the model needs.
- Ingest skips a scene whose 11 bands are all in the tile store already, before asking USGS for download links
  (rslearn asks for all 11 links first and checks each band after).
"""
from datetime import timedelta

from rslearn.data_sources.data_source import DataSourceContext
from rslearn.data_sources.usgs_landsat import LandsatOliTirs

DAY_ROWS = range(1, 123)


def day_oli_tirs(display_id):
    """True for a daytime OLI and TIRS product ID such as LC08_L1TP_042036_20150101_20200910_02_T1."""
    parts = str(display_id).split("_")
    if len(parts) < 3 or parts[0] not in ("LC08", "LC09") or len(parts[2]) != 6 or not parts[2].isdigit():
        return False
    return int(parts[2][3:]) in DAY_ROWS


def not_ingested(tile_store, items, geometries, bands):
    """The items, with their geometries, that miss at least one band in the tile store."""
    keep = [(it, g) for it, g in zip(items, geometries)
            if not all(tile_store.is_raster_ready(it, [b]) for b in bands)]
    return [it for it, _ in keep], [g for _, g in keep]


class LandsatOliTirsDay(LandsatOliTirs):
    """LandsatOliTirs limited to daytime LC08/LC09 scenes, with ingest skipping scenes already stored."""

    def __init__(self, username: str | None = None, token: str | None = None, sort_by: str | None = None,
                 timeout: timedelta = timedelta(seconds=10), context: DataSourceContext = DataSourceContext()):
        super().__init__(username=username, token=token, sort_by=sort_by, timeout=timeout, context=context)
        search = self.client.scene_search

        def search_day_oli_tirs(*args, **kwargs):
            # A result without a product ID is kept here; landsat_smoke.py checks the names of the scenes picked.
            return [r for r in search(*args, **kwargs) if "displayId" not in r or day_oli_tirs(r["displayId"])]

        self.client.scene_search = search_day_oli_tirs

    def get_items(self, geometries, query_config):
        groups = super().get_items(geometries, query_config)
        for window_groups in groups:
            for group in window_groups:
                bad = [it.name for it in group.items if not day_oli_tirs(it.name)]
                assert not bad, f"picked scenes that are not daytime LC08/LC09: {bad}"
        return groups

    def ingest(self, tile_store, items, geometries):
        items, geometries = not_ingested(tile_store, items, geometries, self.bands)
        if items:
            super().ingest(tile_store, items, geometries)
