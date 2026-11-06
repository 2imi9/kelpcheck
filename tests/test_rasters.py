"""Checks raster sampling onto the 30 m cells, including a raster in the other UTM zone. Run: .venv/bin/python -m pytest"""

import zipfile

import numpy as np
import rasterio
from affine import Affine
from pyproj import Transformer

from kelp.indices import aggregate_to_cells
from kelp.rasters import Grid, load, raster_paths, sample_cells

rng = np.random.default_rng(2)


def first_band(raw):
    return raw[:1], np.isfinite(raw[0])


def test_matches_exact_area_weights_on_same_grid():
    # 10 m pixels with edges on 10 m multiples; cells centered on 30 m multiples, so edges cut pixels in half.
    a = rng.uniform(size=(60, 60))
    x_left, y_top = 300_000.0, 3_800_610.0
    g = Grid(a[None], Affine(10, 0, x_left, 0, -10, y_top), "EPSG:32611", (None,))
    cx = x_left + 30 * rng.integers(1, 19, 50)
    cy = 3_800_580.0 - 30 * rng.integers(0, 18, 50)
    out, cov = sample_cells([g], cx, cy, "EPSG:32611", first_band)
    assert (cov == 1).all()
    assert np.allclose(out[0], aggregate_to_cells(a, x_left, y_top, 10.0, cx, cy))


def test_raster_in_other_zone():
    # Zone 10 raster whose value is the zone 11 easting (km) of each pixel center, near 120.2 W:
    # each zone 11 cell should read back its own easting.
    x10, y10 = Transformer.from_crs("EPSG:4326", "EPSG:32610", always_xy=True).transform(-120.2, 34.45)
    x0, y0 = np.floor(x10 / 10) * 10 - 1000, np.floor(y10 / 10) * 10 + 1000
    cols, rows = np.meshgrid(np.arange(200) + 0.5, np.arange(200) + 0.5)
    east11, _ = Transformer.from_crs("EPSG:32610", "EPSG:32611", always_xy=True).transform(x0 + 10 * cols, y0 - 10 * rows)
    g = Grid((east11 / 1000)[None], Affine(10, 0, x0, 0, -10, y0), "EPSG:32610", (None,))
    x11, y11 = Transformer.from_crs("EPSG:4326", "EPSG:32611", always_xy=True).transform(-120.2, 34.45)
    cx = np.round(x11 / 30) * 30 + 30 * np.arange(-10, 10)
    cy = np.full(cx.size, np.round(y11 / 30) * 30)
    out, cov = sample_cells([g], cx, cy, "EPSG:32611", first_band)
    assert (cov == 1).all()
    assert np.allclose(out[0], cx / 1000, atol=0.005)


def test_overlap_nodata_and_partial_coverage():
    a, b = np.ones((1, 30, 30)), np.zeros((1, 30, 30))
    a[0, :, :15] = -9  # nodata on the left half of a
    t = Affine(10, 0, 0, 0, -10, 300)
    grids = [Grid(a, t, "EPSG:32611", (-9.0,)), Grid(b, t, "EPSG:32611", (None,))]
    # Left cell: only b has data. Middle-right cell: both, so the mean. Right cell: half off the raster.
    out, cov = sample_cells(grids, np.array([60.0, 240.0, 300.0]), np.full(3, 150.0), "EPSG:32611", first_band)
    assert np.allclose(out[0], [0.0, 0.5, 0.5])
    assert np.allclose(cov, [1.0, 1.0, 0.5])


def test_reads_geotiff_inside_zip(tmp_path):
    a = rng.integers(0, 2, (1, 8, 8)).astype("uint8")
    tif = tmp_path / "pred.tif"
    with rasterio.open(tif, "w", driver="GTiff", width=8, height=8, count=1, dtype="uint8", crs="EPSG:32611",
                       transform=Affine(10, 0, 300_000, 0, -10, 3_800_000), nodata=255) as ds:
        ds.write(a)
    zp = tmp_path / "download.zip"
    with zipfile.ZipFile(zp, "w") as z:
        z.write(tif, "outputs/pred.tif")
    (g,) = load(raster_paths([zp]))
    assert g.crs == "EPSG:32611" and g.nodata == (255,) and (g.data == a).all()
