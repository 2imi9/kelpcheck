"""Tests of the AVIRIS-NG download job (kelp/aviris/download.py). Nothing here reaches beyond 127.0.0.1."""

import csv
import hashlib
import http.server
import json
import threading

import numpy as np
import pytest

from kelp.aviris import download as D

BASE = "https://data.ornldaac.earthdata.nasa.gov/protected/shift/SHIFT_AVNG_L2A_RFL_V2/data/"
NEAR = [(-120.0, 34.40), (-119.99, 34.40), (-119.99, 34.41), (-120.0, 34.41), (-120.0, 34.40)]
FAR = [(-119.5, 34.30), (-119.49, 34.30), (-119.49, 34.31), (-119.5, 34.31), (-119.5, 34.30)]
SHA = "AB" * 64


def umm_item(name="ang20220517t184026_000_L2A_OE_f6d5005c", algo="SHA-512", lonlat=NEAR,
             start="2022-05-17T18:41:16Z", base=BASE):
    geometry = ({"GPolygons": [{"Boundary": {"Points": [{"Longitude": x, "Latitude": y} for x, y in lonlat]}}]}
                if lonlat else {})
    return {"umm": {
        "GranuleUR": f"AVIRIS-NG_SHIFT_V2_L2A_{name[:22]}_RFL",
        "TemporalExtent": {"RangeDateTime": {"BeginningDateTime": start}},
        "DataGranule": {"ArchiveAndDistributionInformation": [
            {"Name": f"{name}_RFL_ORT.nc", "SizeInBytes": 10, "Checksum": {"Value": SHA, "Algorithm": algo}},
            {"Name": f"{name}_UNC_ORT.nc", "SizeInBytes": 9},
            {"Name": f"{name}_RFL_ORT.tif", "SizeInBytes": 3}]},
        "RelatedUrls": [
            {"Type": "GET DATA", "URL": f"{base}{name}_RFL_ORT.nc"},
            {"Type": "GET DATA", "URL": f"{base}{name}_RFL_ORT.tif"},
            {"Type": "GET DATA VIA DIRECT ACCESS", "URL": f"s3://bucket/{name}_RFL_ORT.nc"},
            {"Type": "GET RELATED VISUALIZATION", "URL": f"{base}{name}_RFL_ORT_BROWSE.jpg"}],
        "SpatialExtent": {"HorizontalSpatialDomain": {"Geometry": geometry}}}}


def grid_point(lon=-119.995, lat=34.405):
    """A 30 m grid centre in EPSG:32611 near (lon, lat), inside NEAR."""
    from pyproj import Transformer

    x, y = Transformer.from_crs("EPSG:4326", "EPSG:32611", always_xy=True).transform(lon, lat)
    return 30 * round(x / 30), 30 * round(y / 30)


def write_kept(path, a, west, north):
    import rasterio
    from rasterio.transform import from_origin

    prof = {"driver": "GTiff", "height": a.shape[0], "width": a.shape[1], "count": 1, "dtype": "uint8",
            "nodata": 255, "crs": "EPSG:32611", "transform": from_origin(west, north, 30, 30)}
    with rasterio.open(path, "w", **prof) as dst:
        dst.write(a, 1)


def test_read_token(tmp_path):
    p = tmp_path / "t"
    p.write_text("# a comment\nEARTHDATA_TOKEN= abc.def \n")
    assert D.read_token(p) == "abc.def"
    p.write_text("OTHER=1\nEARTHDATA_TOKEN=\n")
    with pytest.raises(SystemExit, match="EARTHDATA_TOKEN"):
        D.read_token(p)


def test_scene_reads_the_reflectance_file():
    r = D.scene(umm_item())
    assert r["file"].endswith("_RFL_ORT.nc") and r["size"] == 10 and r["sha512"] == "ab" * 64
    assert r["url"] == BASE + r["file"]
    assert r["footprint"] is not None and r["footprint"].area > 0
    assert D.scene(umm_item(algo="MD5"))["sha512"] == ""
    assert D.scene(umm_item(base="https://elsewhere.example.org/data/"))["url"] == ""
    assert D.scene(umm_item(lonlat=None))["footprint"] is None


def test_check_records_stops_on_odd_catalog_records():
    good = D.scene(umm_item())
    good["kept_cells"] = 1
    D.check_records([good], [good])
    for bad, words in (({"footprint": None}, "no footprint"), ({"url": ""}, "DAAC's host"),
                       ({"sha512": "ab12"}, "128 hex digits")):
        r = {**good, **bad}
        with pytest.raises(SystemExit, match=words):
            D.check_records([r], [r])
    with pytest.raises(SystemExit, match="no listed scene"):
        D.check_records([good], [])
    with pytest.raises(SystemExit, match="two scenes"):
        D.check_records([good, dict(good)], [good, dict(good)])


def test_kept_cells_and_bbox(tmp_path):
    a = np.full((3, 4), 255, np.uint8)
    a[0, 1], a[2, 3] = 1, 0
    write_kept(tmp_path / "k.tif", a, 180000 - 15, 3818000 + 15)
    xs, ys, crs = D.kept_cells(tmp_path / "k.tif")
    assert sorted(zip(xs.tolist(), ys.tolist())) == [(180030.0, 3818000.0), (180090.0, 3817940.0)]
    w, s, e, n = D.lonlat_bbox(xs, ys, crs)
    assert w < e and s < n


def test_touching_counts_kept_squares():
    x0, y0 = grid_point()
    xs, ys = np.array([x0, x0 + 30, x0 + 30000], float), np.array([y0, y0, y0], float)
    near, far = D.scene(umm_item())["footprint"], D.scene(umm_item(lonlat=FAR))["footprint"]
    assert D.touching([near, far, None], xs, ys, "EPSG:32611") == [2, 0, 0]


def test_cmr_items_stops_on_a_second_page(monkeypatch):
    monkeypatch.setattr(D, "get_json", lambda url, tries=6: ({"items": [umm_item()]}, {"cmr-hits": "2"}))
    with pytest.raises(SystemExit):
        D.cmr_items((-120.2, 34.2, -119.3, 34.5))
    monkeypatch.setattr(D, "get_json", lambda url, tries=6: ({"items": [umm_item()]}, {"cmr-hits": "1"}))
    assert len(D.cmr_items((-120.2, 34.2, -119.3, 34.5))) == 1


class _Daac(http.server.BaseHTTPRequestHandler):
    """A stand-in for the DAAC: /protected/ needs the token and redirects to a signed /signed/ location; /expired/
    sends the request on to the Earthdata login, as the DAAC does with a token it no longer accepts."""
    body = b"0123456789"
    seen = []

    def do_GET(self):
        auth = self.headers.get("Authorization")
        type(self).seen.append((self.path.split("?")[0], auth))
        if self.path.startswith("/protected/"):
            if auth != "Bearer tok":
                self.send_response(401)
                self.end_headers()
                return
            self.send_response(307)
            self.send_header("Location", "/signed/a.nc?sig=1")
            self.end_headers()
        elif self.path.startswith("/expired/"):
            self.send_response(302)
            self.send_header("Location", "https://urs.earthdata.nasa.gov/oauth/authorize?client_id=x")
            self.end_headers()
        elif self.path.startswith("/signed/"):
            self.send_response(200)
            self.send_header("Content-Length", str(len(self.body)))
            self.end_headers()
            self.wfile.write(self.body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture
def daac(monkeypatch):
    for k in ("no_proxy", "NO_PROXY"):
        monkeypatch.setenv(k, "127.0.0.1,localhost")
    _Daac.seen = []
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Daac)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    monkeypatch.setattr(D, "DAAC", url + "/")
    yield url
    srv.shutdown()
    srv.server_close()


def test_fetch_sends_the_token_only_to_the_daac(daac, tmp_path):
    dest = tmp_path / "a.nc"
    good = hashlib.sha512(_Daac.body).hexdigest()
    assert D.fetch(f"{daac}/protected/a.nc", "tok", dest, 10, good, tries=1) == "ok"
    assert dest.read_bytes() == _Daac.body
    assert _Daac.seen == [("/protected/a.nc", "Bearer tok"), ("/signed/a.nc", None)]
    assert D.fetch("https://elsewhere.example.org/a.nc", "tok", dest, 10, good, tries=4).startswith(
        "network: link is not")


def test_fetch_keeps_nothing_on_a_bad_checksum(daac, tmp_path):
    dest = tmp_path / "a.nc"
    assert D.fetch(f"{daac}/protected/a.nc", "tok", dest, 10, "0" * 128, tries=1) == "checksum"
    assert not dest.exists()


def test_fetch_treats_a_short_file_as_a_network_error(daac, tmp_path):
    good = hashlib.sha512(_Daac.body).hexdigest()
    st = D.fetch(f"{daac}/protected/a.nc", "tok", tmp_path / "a.nc", 11, good, tries=1)
    assert st.startswith("network: short read") and not (tmp_path / "a.nc").exists()
    assert D.fetch(f"{daac}/protected/a.nc", "tok", tmp_path / "a.nc", None, good, tries=1) == "ok"


def test_fetch_does_not_retry_a_refused_token(daac, tmp_path):
    st = D.fetch(f"{daac}/protected/a.nc", "wrong", tmp_path / "a.nc", 10, "0" * 128, tries=4)
    assert st == "network: HTTP 401" and "wrong" not in st and len(_Daac.seen) == 1
    st = D.fetch(f"{daac}/expired/a.nc", "tok", tmp_path / "a.nc", 10, "0" * 128, tries=4)
    assert st.startswith("network: HTTP redirect to the Earthdata login") and len(_Daac.seen) == 2


def test_get_scene_rules(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(D, "fetch", lambda *a, **k: calls.append(1) or "checksum")
    rec = {"file": "a.nc", "url": "x", "size": 10, "sha512": "0" * 128}
    assert D.get_scene(rec, tmp_path, "tok") == "left out: checksum failed twice" and len(calls) == 2
    assert D.get_scene({**rec, "sha512": ""}, tmp_path, "tok").startswith("left out")
    monkeypatch.setattr(D, "fetch", lambda *a, **k: "network: HTTP 503")
    assert D.get_scene(rec, tmp_path, "tok") == "failed: network: HTTP 503"
    (tmp_path / "a.nc").write_bytes(_Daac.body)
    assert D.get_scene({**rec, "sha512": hashlib.sha512(_Daac.body).hexdigest()}, tmp_path, "tok") == "present"


def test_tide_reads_noaa_json(monkeypatch):
    body = {"metadata": {"id": "9411340"},
            "data": [{"t": "2022-05-17 18:42", "v": "0.912", "s": "0.003", "f": "0,0,0,0", "q": "v"}]}
    monkeypatch.setattr(D, "get_json", lambda url, tries=6: (body, {}))
    assert D.tide(months=(("20220501", "20220531"),)) == [
        {"time_utc": "2022-05-17 18:42", "water_level_m": "0.912", "quality": "v"}]
    monkeypatch.setattr(D, "get_json", lambda url, tries=6: ({"error": {"message": "No data"}}, {}))
    with pytest.raises(SystemExit):
        D.tide(months=(("20220501", "20220531"),))


def test_main_writes_the_record(tmp_path, monkeypatch):
    x0, y0 = grid_point()
    write_kept(tmp_path / "k.tif", np.array([[1, 0]], np.uint8), x0 - 15, y0 + 15)
    far = umm_item(name="ang20220412t190000_000_L2A_OE_f6d5005c", lonlat=FAR, start="2022-04-12T19:00:00Z")
    monkeypatch.setattr(D, "prefer_ipv4", lambda: None)
    monkeypatch.setattr(D, "cmr_items", lambda bbox: [umm_item(), far])
    monkeypatch.setattr(D, "get_scene", lambda rec, rfl, token: "ok")
    monkeypatch.setattr(D, "tide", lambda: [{"time_utc": "2022-05-17 18:42", "water_level_m": "0.9", "quality": "v"}])
    (tmp_path / "t").write_text("EARTHDATA_TOKEN=tok\n")
    out = tmp_path / "out"
    D.main(["--kept", str(tmp_path / "k.tif"), "--token-file", str(tmp_path / "t"), "--out", str(out),
            "--expect-kept", "2"])
    with open(out / "scenes.csv") as f:
        rows = list(csv.DictReader(f))
    assert [(r["date"], r["kept_cells"], r["status"]) for r in rows] == [
        ("2022-04-12", "0", "not used: touches no kept cell"), ("2022-05-17", "2", "ok")]
    s = json.loads((out / "summary.json").read_text())
    assert s["touching"] == 1 and s["status"] == {"ok": 1} and s["dates"] == ["2022-05-17"]
    assert "tok" not in (out / "scenes.csv").read_text() + (out / "summary.json").read_text()
