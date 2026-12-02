"""Tests of the AVIRIS-NG canopy rule (kelp/aviris/reference.py) on synthetic scenes only: made-up spectra of water
and floating canopy on a small grid of habitat cells. No real AVIRIS-NG pixel is read."""

import json

import numpy as np
import pandas as pd
import pytest

from kelp.aviris import reference as R

WL = [400, 445, 450, 455, 500, 600, 660, 665, 670, 700, 750, 850, 860, 870, 1000, 1235, 1240, 1245, 1500, 1595, 1600,
      1605, 2000]
WATER = ([400, 450, 550, 665, 750, 860, 1240, 1600, 2000],
         [0.035, 0.03, 0.025, 0.02, 0.008, 0.005, 0.001, 0.001, 0.001])
CANOPY = ([400, 450, 550, 665, 700, 750, 860, 1240, 1600, 2000], [0.02, 0.02, 0.05, 0.03, 0.06, 0.2, 0.25, 0.06, 0.04,
                                                                  0.02])
CX0, CY0, NCOL, NROW = 200000.0, 3800000.0, 10, 5  # habitat cells: 10 columns by 5 rows of 30 m squares
PX0, PY0, PNC, PNR = 199852.5, 3800197.5, 120, 200  # 5 m pixel centres, from the north-west corner
DENSE = [(2, c) for c in (3, 4, 5, 6)]  # (row, col) of cells wholly covered with canopy
PARTIAL = (2, 8)  # 8 of its 36 pixels are canopy
GAP = (1, 1)  # one pixel with no data


def centre(r, c):
    return CX0 + 30 * c, CY0 - 30 * r


def habitat():
    rows = [{"station": 1000 + 10 * r + c, "x": centre(r, c)[0], "y": centre(r, c)[1], "role": "test_unseen"}
            for r in range(NROW) for c in range(NCOL)]
    return pd.DataFrame(rows)


def pixel_grid():
    east, north = PX0 + 5 * np.arange(PNC), PY0 - 5 * np.arange(PNR)
    return east, north, *np.meshgrid(east, north)


def in_cell(xx, yy, r, c):
    cx, cy = centre(r, c)
    return (np.abs(xx - cx) < 15) & (np.abs(yy - cy) < 15)


def scene_cube(seed=0, nodata_cells=(GAP,)):
    """(bands, rows, cols) reflectance: water, the dense and partial canopy, small noise, and -9999 at one pixel of
    each nodata cell."""
    east, north, xx, yy = pixel_grid()
    water, canopy = np.interp(WL, *WATER), np.interp(WL, *CANOPY)
    cube = np.repeat(water[:, None, None], PNR, 1).repeat(PNC, 2)
    can = np.logical_or.reduce([in_cell(xx, yy, r, c) for r, c in DENSE])
    pr, pc = np.nonzero(in_cell(xx, yy, *PARTIAL))
    can[pr[:8], pc[:8]] = True
    cube[:, can] = canopy[:, None]
    cube = cube + np.random.default_rng(seed).normal(0, 3e-4, cube.shape)
    for r, c in nodata_cells:
        gr, gc = np.nonzero(in_cell(xx, yy, r, c))
        cube[WL.index(665), gr[0], gc[0]] = R.NODATA  # in the red window
    return cube.astype(np.float32), east, north


def write_scene(path, cube, east, north, band_first=True, scales=True):
    import h5py
    from pyproj import CRS

    with h5py.File(path, "w") as f:
        for name, v in (("wavelength", np.array(WL, float)), ("northing", north), ("easting", east)):
            f.create_dataset(name, data=v)
        data = cube if band_first else np.moveaxis(cube, 0, 2)
        ds = f.create_dataset("reflectance", data=data)
        ds.attrs["_FillValue"] = np.float32(R.NODATA)
        tm = f.create_dataset("transverse_mercator", data=0)
        tm.attrs["crs_wkt"] = CRS.from_epsg(32611).to_wkt()
        if scales:
            f["northing"].make_scale("northing")
            f["easting"].make_scale("easting")
            f["wavelength"].make_scale("wavelength")
            ds.dims[0].attach_scale(f["wavelength"])
            ds.dims[1].attach_scale(f["northing"])
            ds.dims[2].attach_scale(f["easting"])


@pytest.fixture
def hab():
    h = R.Habitat(habitat())
    R._init(h)
    return h


def test_habitat_interior_and_lookup(hab):
    assert hab.interior.sum() == (NROW - 2) * (NCOL - 2)
    cx, cy = centre(2, 4)
    i = hab.lookup(np.array([cx + 14.0, cx + 16.0]), np.array([cy, cy]))
    assert hab.station[i[0]] == 1024 and hab.station[i[1]] == 1025
    assert hab.lookup(np.array([CX0 - 16.0]), np.array([CY0]))[0] == -1


@pytest.mark.parametrize("band_first, scales", [(True, True), (False, False)])
def test_read_scene_either_axis_order(tmp_path, band_first, scales):
    cube, east, north = scene_cube()
    write_scene(tmp_path / "s.nc", cube, east, north, band_first, scales)
    sc = R.read_scene(tmp_path / "s.nc")
    assert sc["bands"]["red"].shape == (PNR, PNC) and sc["used"]["red"] == [660.0, 665.0, 670.0]
    assert sc["nodata"].sum() == 1 and np.allclose(sc["x"][0, :3], east[:3]) and np.allclose(sc["y"][:3, 0], north[:3])
    _, _, xx, yy = pixel_grid()
    can = in_cell(xx, yy, *DENSE[0])
    assert (sc["bands"]["nir"][can] > sc["bands"]["red"][can]).all()


def test_interior_pixels():
    c = np.zeros((6, 6), bool)
    c[1:5, 1:5] = True
    assert np.argwhere(R.interior_pixels(c)).tolist() == [[2, 2], [2, 3], [3, 2], [3, 3]]


def test_local_background_falls_back_to_the_scene():
    b, s, fell = R.local_background(np.array([[0.0, 0.0], [5000.0, 0.0]]), np.array([[0.0, 10.0]] * 3000),
                                    np.full(3000, -0.01), 9.0, 9.0)
    assert np.isclose(b[0], -0.01) and not fell[0] and b[1] == 9.0 and fell[1]


def test_scene_pass_and_cell_values(tmp_path, hab):
    cube, east, north = scene_cube()
    write_scene(tmp_path / "s.nc", cube, east, north)
    rec, res = R.scene_pass(tmp_path / "s.nc")
    assert rec["status"] == "used" and rec["background"] >= R.SCENE_MIN_BG
    water_fai = R.fai({k: np.interp(np.mean([w for w in WL if lo <= w <= hi]), *WATER)
                       for k, (lo, hi) in R.WINDOWS.items()},
                      {k: np.mean([w for w in WL if lo <= w <= hi]) for k, (lo, hi) in R.WINDOWS.items()})
    assert abs(rec["b_scene"] - water_fai) < 1e-3 and rec["s_scene"] < 1e-3
    assert rec["background_passing_step5"] == 0 and len(res["interior"]) == 22 * 4
    e, n, per = R.endmember([res["interior"]] * 30, ["2022-05-17"] * 30)
    assert n == 30 * 88 and abs(e - np.percentile(res["interior"], 90)) < 1e-3 and per["2022-05-17"]["pixels"] == n
    v = R.cell_values(res["pix"], e, res["cell_s"], "none")
    st = lambda r, c: hab.lookup(np.array([centre(r, c)[0]]), np.array([centre(r, c)[1]]))[0]
    for rc in DENSE:
        row = v.loc[st(*rc)]
        assert row.observes and row.value_b == 1 and row.value_a > 0.85 and row.n_centres == 36
    p = v.loc[st(*PARTIAL)]
    assert p.observes and np.isclose(p.value_b, 8 / 36) and 0.17 < p.value_a <= 8 / 36 + 1e-9
    assert v.loc[st(0, 0)].value_a == 0 and v.loc[st(0, 0)].value_b == 0
    assert not v.loc[st(*GAP)].observes  # a pixel with no data in a window band
    east7 = R.cell_values(res["pix"], e, res["cell_s"], "east").loc[st(2, 7)]
    assert np.isclose(east7.value_b, 12 / 36) and v.loc[st(2, 7)].value_b == 0  # two columns move in from (2, 6)


def test_scene_with_too_little_background_is_left_out(tmp_path, hab, monkeypatch):
    cube, east, north = scene_cube()
    write_scene(tmp_path / "s.nc", cube, east, north)
    monkeypatch.setattr(R, "SCENE_MIN_BG", 10 ** 9)
    rec, res = R.scene_pass(tmp_path / "s.nc")
    assert res is None and rec["status"].startswith("left out")


def test_endmember_stops_with_too_few_pixels():
    with pytest.raises(SystemExit):
        R.endmember([np.ones(10, np.float32)], ["2022-05-17"])


def test_best_per_date_takes_the_most_valid_then_the_earlier():
    rows = pd.DataFrame({"cell": [1, 1, 1, 2], "date": ["d"] * 4, "shift": ["none"] * 4, "n_valid": [30, 34, 34, 30],
                         "start": ["t3", "t2", "t1", "t1"], "observes": [True, True, True, False]})
    best = R.best_per_date(rows)
    assert best.start.tolist() == ["t1"] and best.cell.tolist() == [1]


def water_polygon(path, margin):
    from pyproj import Transformer
    from shapely.geometry import box, mapping
    from shapely.ops import transform

    xs, ys = [centre(0, 0)[0], centre(NROW - 1, NCOL - 1)[0]], [centre(NROW - 1, 0)[1], centre(0, 0)[1]]
    poly = box(xs[0] - 15 - margin, ys[0] - 15 - margin, xs[1] + 15 + margin, ys[1] + 15 + margin)
    ll = transform(Transformer.from_crs(R.UTM, "EPSG:4326", always_xy=True).transform, poly)
    path.write_text(json.dumps({"type": "FeatureCollection",
                                "features": [{"type": "Feature", "properties": {}, "geometry": mapping(ll)}]}))


def test_shore_cells(tmp_path, hab):
    water_polygon(tmp_path / "w.geojson", 20.0)
    shore = R.shore_cells(hab, np.arange(len(hab.x)), tmp_path / "w.geojson")
    grid = shore.reshape(NROW, NCOL)
    assert grid[0].all() and grid[:, 0].all() and not grid[1:-1, 1:-1].any()


def test_main_writes_cell_dates(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    habitat().to_csv(tmp_path / "data" / "habitat_cells.csv", index=False)
    water_polygon(tmp_path / "w.geojson", 160.0)
    monkeypatch.setattr(R.C, "PROCESSED", tmp_path / "data")
    monkeypatch.setattr(R, "WATER", tmp_path / "w.geojson")
    monkeypatch.setattr(R, "E_MIN", 50)
    av = tmp_path / "aviris"
    (av / "rfl").mkdir(parents=True)
    rows = []
    for i, (date, start, seed, gaps) in enumerate([("2022-04-12", "2022-04-12T19:00:00Z", 1, (GAP,)),
                                                   ("2022-05-17", "2022-05-17T18:41:16Z", 2, (GAP,)),
                                                   ("2022-05-17", "2022-05-17T18:50:00Z", 3, (GAP, DENSE[0]))]):
        cube, east, north = scene_cube(seed, gaps)
        write_scene(av / "rfl" / f"s{i}_RFL_ORT.nc", cube, east, north)
        rows.append({"granule": f"g{i}", "date": date, "start": start, "file": f"s{i}_RFL_ORT.nc", "status": "ok"})
    rows.append({"granule": "g9", "date": "2022-05-29", "start": "2022-05-29T19:00:00Z", "file": "",
                 "status": "left out: checksum failed twice"})
    pd.DataFrame(rows).to_csv(av / "scenes.csv", index=False)
    out = tmp_path / "ref"
    R.main(["--aviris", str(av), "--out", str(out), "--workers", "1"])
    cd = pd.read_csv(out / "cell_dates.csv")
    d0 = cd[cd["shift"] == "none"]
    dense = d0[d0.station == 1000 + 10 * DENSE[0][0] + DENSE[0][1]]
    assert dense.date.tolist() == ["2022-04-12", "2022-05-17"] and dense.granule.tolist() == ["g0", "g1"]
    assert (dense.value_b == 1).all() and set(cd["shift"]) == set(R.SHIFTS)
    assert 1000 + 10 * GAP[0] + GAP[1] not in set(d0.station)
    cells = pd.read_csv(out / "cells.csv")
    assert len(cells) == NROW * NCOL and not cells.shore.any()
    em = json.loads((out / "endmember.json").read_text())
    assert 2 * 88 <= em["pixels"] <= 3 * 88
    sc = pd.read_csv(out / "scenes.csv")
    assert (sc.status == "used").all() and len(sc) == 3


def test_one_skips_netcdf_dimension_placeholders(tmp_path):
    import h5py

    with h5py.File(tmp_path / "p.nc", "w") as f:
        ph = f.create_dataset("wavelength", data=np.zeros(3))
        ph.attrs["NAME"] = np.bytes_(b"This is a netCDF dimension but not a netCDF variable.         3")
        f.create_group("sensor").create_dataset("wavelength", data=np.array([1.0, 2.0, 3.0]))
    with h5py.File(tmp_path / "p.nc", "r") as f:
        assert R._one(f, "wavelength").name == "/sensor/wavelength"


def test_west_stretch_gives_no_background_and_no_endmember(tmp_path):
    cells = habitat().assign(stretch="west")
    R._init(R.Habitat(cells))
    cube, east, north = scene_cube()
    write_scene(tmp_path / "s.nc", cube, east, north)
    rec, res = R.scene_pass(tmp_path / "s.nc")
    assert rec["background"] == 0 and res is None
