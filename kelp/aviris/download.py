"""AVIRIS-NG 2022 reference (protocols/independent_refs/prereg_aviris_2022.md), job 1: the download.

Lists from NASA's catalog (CMR) the AVIRIS-NG L2A orthorectified reflectance scenes (V2) of 1 April to 30 June 2022
whose footprints touch a kept cell of the 2022 census, downloads each scene's RFL_ORT.nc with the Earthdata token,
checks it against the catalog's SHA-512, and fetches NOAA's six-minute water level at Santa Barbara (9411340). It reads
no pixel of any scene.

Inputs:  --kept        the 2022 census map of kept cells on the 30 m grid (kelpwatch_2022Q2.tif; 255 = not kept)
         --token-file  a file with the line EARTHDATA_TOKEN=<token> (mode 600; read as text, never printed)
Outputs: <out>/rfl/<name>_RFL_ORT.nc   one file per scene, moved into place only once its size and SHA-512 match
         <out>/scenes.csv              every scene the catalog lists over the kept cells' extent, with its status;
                                       job 2 reads the scenes whose status is ok or present, not a listing of rfl/
         <out>/tide_9411340_2022Q2.csv six-minute water level above MLLW (metres, UTC) and NOAA's quality flag
         <out>/summary.json            the counts, and the SHA-256 of the plan and of this file

The token is sent only to the DAAC's own host, which answers with a short-lived signed location; the file is then
fetched from that location without the token. A file whose checksum fails is downloaded once more and, if it fails
again or the catalog gives no SHA-512, the scene is left out and listed (the plan's rule). A scene that fails on the
network stops the job at the end, after the others are done; a rerun skips every file already present and matching.
The job stops before any download if the catalog's records are not as expected (a footprint it cannot read, a link
off the DAAC's host, a checksum that is not 128 hex digits, two scenes with one file name, or no scene at all).
"""

import argparse
import concurrent.futures as cf
import csv
import hashlib
import http.client
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

CMR = "https://cmr.earthdata.nasa.gov/search/granules.umm_json"
COLLECTION = "C3834287411-ORNL_CLOUD"  # SHIFT: AVIRIS-NG L2A Orthorectified Surface Reflectance, V2
TEMPORAL = "2022-04-01T00:00:00Z,2022-06-30T23:59:59Z"
DAAC = "https://data.ornldaac.earthdata.nasa.gov/"  # the only host the token is sent to
LOGIN_HOST = "urs.earthdata.nasa.gov"
PAGE = 2000
SUFFIX = "_RFL_ORT.nc"
NOT_KEPT = 255
HALF = 15.0  # half of a 30 m cell
EXPECT_KEPT = 9816  # kept cells of the 2022 census
TIDE_API = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
TIDE_STATION = "9411340"  # Santa Barbara
TIDE_MONTHS = (("20220401", "20220430"), ("20220501", "20220531"), ("20220601", "20220630"))  # 31 days at most each
CHUNK = 8 << 20
WORKERS = 4
NET_ERRORS = (OSError, http.client.HTTPException)
REFUSED = ("HTTP 401", "HTTP 403", "HTTP redirect to the Earthdata login")  # not retried
PLAN = Path("protocols/independent_refs/prereg_aviris_2022.md")


def prefer_ipv4():
    """Use a host's IPv4 addresses when it has them: IPv6 connections hung on AICR's login node (the HF uploads)."""
    gai = socket.getaddrinfo
    socket.getaddrinfo = lambda *a, **k: [r for r in gai(*a, **k) if r[0] == socket.AF_INET] or gai(*a, **k)


def read_token(path):
    """The token from a file holding a line EARTHDATA_TOKEN=<token>. No message ever carries it."""
    for line in Path(path).read_text().splitlines():
        if line.startswith("EARTHDATA_TOKEN="):
            tok = line.split("=", 1)[1].strip()
            if tok:
                return tok
    raise SystemExit(f"{path} has no EARTHDATA_TOKEN= line")


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha512_file(p):
    h = hashlib.sha512()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
    return h.hexdigest()


def get_json(url, tries=6):
    """GET a JSON document with retries (waits of 5 s doubling up to 60 s); returns (body, headers with lower-case
    names). No message carries the URL's query."""
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.loads(r.read()), {n.lower(): v for n, v in r.headers.items()}
        except (*NET_ERRORS, ValueError) as exc:
            if k == tries - 1:
                raise SystemExit(f"{url.split('?')[0]}: {type(exc).__name__}")
            time.sleep(min(60, 5 * 2 ** k))


def cmr_items(bbox, collection=COLLECTION, temporal=TEMPORAL):
    """Every granule of the collection in the time window whose footprint meets bbox (W, S, E, N in degrees)."""
    q = urllib.parse.urlencode({"collection_concept_id": collection, "temporal": temporal,
                                "bounding_box": ",".join(f"{v:.5f}" for v in bbox), "page_size": PAGE})
    body, hdr = get_json(f"{CMR}?{q}")
    items = body.get("items", [])
    hits = int(hdr.get("cmr-hits", -1))
    if hits != len(items):
        raise SystemExit(f"the catalog returned {len(items)} of {hits} granules in one page; stopping")
    return items


def footprint(umm):
    """A granule's footprint in lon/lat (its polygons and bounding rectangles together), or None if it has none."""
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union

    geo = umm.get("SpatialExtent", {}).get("HorizontalSpatialDomain", {}).get("Geometry", {})
    parts = []
    for g in geo.get("GPolygons", []):
        pts = [(p["Longitude"], p["Latitude"]) for p in g.get("Boundary", {}).get("Points", [])]
        if len(pts) >= 4:
            poly = Polygon(pts)
            parts.append(poly if poly.is_valid else poly.buffer(0))
    for b in geo.get("BoundingRectangles", []):
        parts.append(box(b["WestBoundingCoordinate"], b["SouthBoundingCoordinate"], b["EastBoundingCoordinate"],
                         b["NorthBoundingCoordinate"]))
    fp = unary_union(parts) if parts else None
    return None if fp is None or fp.is_empty else fp


def scene(item):
    """One granule's record: its name, start time, footprint and its single RFL_ORT.nc file (name, size, SHA-512 and
    link on the DAAC's host). A missing or ambiguous file, link or SHA-512 is left empty, for main to stop on."""
    u = item["umm"]
    rec = {"granule": u.get("GranuleUR", ""),
           "start": u.get("TemporalExtent", {}).get("RangeDateTime", {}).get("BeginningDateTime", "")}
    files = [f for f in u.get("DataGranule", {}).get("ArchiveAndDistributionInformation", [])
             if f.get("Name", "").endswith(SUFFIX)]
    f = files[0] if len(files) == 1 else {}
    ck = f.get("Checksum") or {}
    is_sha512 = ck.get("Algorithm", "").upper().replace("-", "") == "SHA512"
    rec.update(file=f.get("Name", ""), size=f.get("SizeInBytes"),
               sha512=ck.get("Value", "").strip().lower() if is_sha512 else "")
    urls = [r["URL"] for r in u.get("RelatedUrls", []) if r.get("Type") == "GET DATA"
            and r.get("URL", "").startswith(DAAC) and r["URL"].endswith(SUFFIX)]
    rec["url"] = urls[0] if len(urls) == 1 and rec["file"] and urls[0].endswith("/" + rec["file"]) else ""
    rec["footprint"] = footprint(u)
    return rec


def kept_cells(tif):
    """The kept cells' centres (x, y) in the map's CRS, and that CRS."""
    import rasterio
    from rasterio.transform import xy

    with rasterio.open(tif) as src:
        rows, cols = np.nonzero(src.read(1) != NOT_KEPT)
        xs, ys = xy(src.transform, rows, cols)  # pixel centres
        return np.asarray(xs, float), np.asarray(ys, float), src.crs.to_string()


def lonlat_bbox(xs, ys, crs, margin=0.01):
    """The kept cells' extent in degrees (W, S, E, N), widened by margin."""
    from pyproj import Transformer

    lon, lat = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform(xs, ys)
    return (float(np.min(lon)) - margin, float(np.min(lat)) - margin,
            float(np.max(lon)) + margin, float(np.max(lat)) + margin)


def touching(geoms, xs, ys, crs):
    """For each lon/lat footprint (or None), how many kept cells' 30 m squares it meets."""
    import shapely
    from pyproj import Transformer
    from shapely.ops import transform

    to_grid = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
    tree = shapely.STRtree(shapely.box(xs - HALF, ys - HALF, xs + HALF, ys + HALF))
    out = []
    for g in geoms:
        out.append(0 if g is None else int(len(tree.query(transform(to_grid, g), predicate="intersects"))))
    return out


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # urllib then raises the 3xx as an HTTPError, whose Location is read below


def signed(url, token):
    """The short-lived location the DAAC answers an authorised request with. The token goes only to the DAAC's host;
    a redirect to the Earthdata login (a refused or expired token) is an error, not a location."""
    if not url.startswith(DAAC):
        raise OSError("link is not on the DAAC's host")
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=120) as r:
            raise OSError(f"HTTP {r.status} without a redirect")
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location")
        e.close()
        if e.code in (301, 302, 303, 307, 308) and loc:
            loc = urllib.parse.urljoin(url, loc)
            if urllib.parse.urlsplit(loc).hostname == LOGIN_HOST:
                raise OSError("HTTP redirect to the Earthdata login (token refused or expired)") from None
            return loc
        raise OSError(f"HTTP {e.code}") from None


def fetch(url, token, dest, size, sha512, tries=4):
    """Download url to dest through dest.part; dest appears only if the size (the catalog's, else Content-Length) and
    the SHA-512 match. Returns "ok", "checksum", or "network: <reason>". Network errors and short reads are retried
    (waits of 10 s doubling); a refused token and a checksum mismatch are returned at once. No message carries a
    URL's query or the token."""
    part = dest.with_name(dest.name + ".part")
    reason = ""
    for k in range(tries):
        try:
            loc = signed(url, token)
            h, n = hashlib.sha512(), 0
            with urllib.request.urlopen(loc, timeout=300) as r, open(part, "wb") as f:
                want = int(size) if size is not None else int(r.headers.get("Content-Length") or -1)
                for b in iter(lambda: r.read(CHUNK), b""):
                    f.write(b)
                    h.update(b)
                    n += len(b)
            if want >= 0 and n != want:  # http.client returns b"" when a connection closes early
                raise OSError(f"short read, {n} of {want} bytes")
            if h.hexdigest() != sha512:
                return "checksum"
            part.replace(dest)
            return "ok"
        except NET_ERRORS as exc:
            msg = str(exc)
            reason = msg if msg.startswith(("HTTP", "short read", "link is not")) else type(exc).__name__
            if reason.startswith(REFUSED) or reason.startswith("link is not"):
                break
            if k < tries - 1:
                time.sleep(min(120, 10 * 2 ** k))
    return f"network: {reason}"


def get_scene(rec, rfl, token):
    """One scene's status: "present" (already there and matching), "ok", "left out: <reason>" (the plan's rule:
    no SHA-512, or a checksum that fails twice) or "failed: <network reason>" (the job stops at the end; rerun it)."""
    if not rec["sha512"]:
        return "left out: no SHA-512 in the catalog"
    dest = rfl / rec["file"]
    if dest.exists() and sha512_file(dest) == rec["sha512"]:
        return "present"
    for _ in range(2):  # a checksum failure is downloaded once more
        st = fetch(rec["url"], token, dest, rec["size"], rec["sha512"])
        if st == "ok":
            return st
        if st != "checksum":
            return f"failed: {st}"
    return "left out: checksum failed twice"


def tide(station=TIDE_STATION, months=TIDE_MONTHS):
    """NOAA CO-OPS six-minute water level above MLLW in metres, UTC, with its quality flag (v verified, p not)."""
    rows = []
    for b, e in months:
        q = urllib.parse.urlencode({"product": "water_level", "station": station, "begin_date": b, "end_date": e,
                                    "datum": "MLLW", "time_zone": "gmt", "units": "metric", "format": "json"})
        body, _ = get_json(f"{TIDE_API}?{q}")
        if "error" in body:
            raise SystemExit(f"NOAA tide API: {body['error'].get('message', 'error')}")
        rows += [{"time_utc": d["t"], "water_level_m": d["v"], "quality": d.get("q", "")} for d in body.get("data", [])]
    return rows


def check_records(recs, use):
    """Stop before any download if the catalog's records are not as expected."""
    def stop(what, names):
        raise SystemExit(f"{len(names)} {what}: {', '.join(names[:5])}; stopping")

    if nofp := [r["granule"] for r in recs if r["footprint"] is None]:
        stop("listed scenes have no footprint this job can read", nofp)
    if not use:
        raise SystemExit("no listed scene touches a kept cell; stopping")
    if broken := [r["granule"] for r in use if not r["file"] or not r["url"]]:
        stop("scenes touching a kept cell have no single RFL_ORT.nc file and link on the DAAC's host", broken)
    if odd := [r["granule"] for r in use if r["sha512"] and not re.fullmatch(r"[0-9a-f]{128}", r["sha512"])]:
        stop("scenes have a SHA-512 that is not 128 hex digits", odd)
    names = [r["file"] for r in use]
    if dup := sorted({n for n in names if names.count(n) > 1}):
        stop("file names belong to two scenes", dup)


def write_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m kelp aviris-download", description=__doc__.split("\n\n")[0])
    ap.add_argument("--kept", type=Path, required=True)
    ap.add_argument("--token-file", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--expect-kept", type=int, default=EXPECT_KEPT)
    a = ap.parse_args(argv)

    prefer_ipv4()
    token = read_token(a.token_file)
    xs, ys, crs = kept_cells(a.kept)
    if len(xs) != a.expect_kept:
        raise SystemExit(f"{a.kept} has {len(xs)} kept cells, not {a.expect_kept}; stopping")
    recs = [scene(i) for i in cmr_items(lonlat_bbox(xs, ys, crs))]
    for r, c in zip(recs, touching([r["footprint"] for r in recs], xs, ys, crs)):
        r["kept_cells"] = c
    use = [r for r in recs if r["kept_cells"] > 0]
    check_records(recs, use)
    gb = sum(int(r["size"] or 0) for r in use) / 1e9
    print(f"catalog: {len(recs)} scenes over the kept cells' extent from 1 April to 30 June 2022; {len(use)} touch a "
          f"kept cell ({gb:.1f} GB of RFL_ORT.nc)", flush=True)

    rfl = a.out / "rfl"
    rfl.mkdir(parents=True, exist_ok=True)
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        jobs = {ex.submit(get_scene, r, rfl, token): r for r in use}
        for i, job in enumerate(cf.as_completed(jobs), 1):
            r = jobs[job]
            r["status"] = job.result()
            print(f"  {i}/{len(use)} {r['file']}: {r['status']}", flush=True)
    for r in recs:
        r.setdefault("status", "not used: touches no kept cell")
        r["date"] = r["start"][:10]
        r["footprint_wkt"] = r["footprint"].wkt
    write_csv(a.out / "scenes.csv", sorted(recs, key=lambda r: (r["start"], r["granule"])),
              ["granule", "date", "start", "kept_cells", "file", "size", "sha512", "status", "footprint_wkt"])

    rows = tide()
    write_csv(a.out / f"tide_{TIDE_STATION}_2022Q2.csv", rows, ["time_utc", "water_level_m", "quality"])
    verified = sum(r["quality"] == "v" for r in rows)
    print(f"tide: {len(rows)} six-minute values from station {TIDE_STATION}, {verified} verified", flush=True)

    status = {}
    for r in use:
        key = r["status"].split(":")[0]
        status[key] = status.get(key, 0) + 1
    summary = {"collection": COLLECTION, "temporal": TEMPORAL, "kept_cells": int(len(xs)), "listed": len(recs),
               "touching": len(use), "gigabytes": round(gb, 2), "status": status,
               "dates": sorted({r["date"] for r in use}), "tide_rows": len(rows), "tide_verified": verified,
               "plan_sha256": sha256_file(PLAN) if PLAN.exists() else "",
               "code_sha256": sha256_file(__file__)}
    (a.out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary["status"]))
    failed = [r for r in use if r["status"].startswith("failed")]
    if failed:
        raise SystemExit(f"{len(failed)} scenes failed on the network; rerun the job (files already present are "
                         f"checked and skipped)")


if __name__ == "__main__":
    main()
