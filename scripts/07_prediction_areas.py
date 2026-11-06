"""Write the areas for Studio "Run model": one polygon per stretch around its habitat blocks.

Input:  data/processed/blocks.geojson
Output: studio_upload/prediction_area.geojson               one MultiPolygon feature, the file to upload to Studio
        studio_upload/prediction_area_water.geojson         habitat cells + 150 m: sea only, the one to use
        studio_upload/prediction_areas_by_stretch.geojson   west (train), middle (test coast), east (far test)

Each area is the stretch's 990 m blocks merged and buffered by 500 m, so every habitat cell sits well inside.
The whole coast is about 300 km^2. Studio's Run model needs one Polygon or MultiPolygon: a file with several
features is merged into a GeometryCollection and rejected, so the upload file holds a single feature.
"""

import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry import mapping, shape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kelp import config as C

BUFFER_M = 500
WATER_MARGIN_M = 150.0
LABEL = {"west": "train coast", "middle": "test coast", "east": "far test coast"}
DESCRIPTION = {
    "west": "Point Conception to Gaviota, mainland Santa Barbara Channel. Training coast: most kelp blocks here "
            "trained the model; a few are held out (test_seen, pool_seen).",
    "middle": "Refugio to Goleta Point, mainland Santa Barbara Channel, including Arroyo Quemado. Test coast: "
              "never used in training, 6.6 km from the training coast.",
    "east": "Santa Barbara to Ventura, mainland Santa Barbara Channel, including Mohawk. Far test coast: never "
            "used in training; little kelp since the 2014 to 2016 warm event.",
}

if __name__ == "__main__":
    blocks = gpd.read_file(C.PROCESSED / "blocks.geojson").to_crs(C.UTM_CRS)
    feats = []
    for stretch, g in blocks.groupby("stretch"):
        area = shapely.simplify(g.union_all().buffer(BUFFER_M), 30)
        wgs = gpd.GeoSeries([area], crs=C.UTM_CRS).to_crs("EPSG:4326").iloc[0]
        wgs = shapely.orient_polygons(shapely.set_precision(wgs, 1e-6), exterior_cw=False)
        km2 = round(area.area / 1e6, 1)
        props = {"name": f"SBC {stretch} ({LABEL[stretch]})",
                 "description": f"{DESCRIPTION[stretch]} Kelpwatch habitat blocks ({len(g)} x 990 m) plus "
                                f"{BUFFER_M} m, {km2} km2.",
                 "stretch": stretch, "km2": km2, "blocks": len(g)}
        feats.append({"type": "Feature", "properties": props, "geometry": mapping(wgs)})
        print(f"{props['name']}: {props['km2']} km^2, {len(g)} blocks, {wgs.geom_type}")
    # Stretch outlines touch where stretches meet, so merge them before making one MultiPolygon.
    merged = shapely.union_all([shape(f["geometry"]) for f in feats])
    merged = shapely.orient_polygons(shapely.MultiPolygon(getattr(merged, "geoms", [merged])), exterior_cw=False)
    km2 = round(gpd.GeoSeries([merged], crs="EPSG:4326").to_crs(C.UTM_CRS).area.iloc[0] / 1e6, 1)
    whole = {"name": "SBC Kelp Coast (Conception to Ventura)",
             "description": "Mainland Santa Barbara Channel kelp habitat, Point Conception to Ventura, in three "
                            f"coast stretches (train, test, far test). Kelpwatch habitat blocks plus {BUFFER_M} m, "
                            f"{km2} km2.", "km2": km2, "blocks": len(blocks)}
    out = C.ROOT / "studio_upload"
    # Water only: Kelpwatch stations are ocean pixels, so the 30 m habitat cells plus a small margin trace the sea
    # over every kelp bed without the land in the blocks (the first run mapped "kelp" on land and left water empty).
    cells = pd.read_csv(C.PROCESSED / "habitat_cells.csv")
    h = C.PIXEL_M / 2
    water = shapely.union_all(shapely.box(cells.x - h, cells.y - h, cells.x + h, cells.y + h)).buffer(WATER_MARGIN_M)
    water = shapely.simplify(water.buffer(-WATER_MARGIN_M / 2).buffer(WATER_MARGIN_M / 2), 15)
    water_wgs = gpd.GeoSeries([water], crs=C.UTM_CRS).to_crs("EPSG:4326").iloc[0]
    water_wgs = shapely.orient_polygons(shapely.MultiPolygon(getattr(water_wgs, "geoms", [water_wgs])), exterior_cw=False)
    water_props = {"name": "SBC Kelp Habitat Water (Conception to Ventura)",
                   "description": "Sea over every Kelpwatch kelp habitat cell (ever kelp 1984 to 2026), mainland Santa "
                                  f"Barbara Channel, Point Conception to Ventura, plus {WATER_MARGIN_M:g} m. No land "
                                  f"blocks. {water.area / 1e6:.1f} km2.", "km2": round(water.area / 1e6, 1)}
    print(f"water area: {water.area / 1e6:.1f} km^2, {len(getattr(water, 'geoms', [water]))} parts")
    for name, fs in [("prediction_area.geojson", [{"type": "Feature", "properties": whole,
                                                    "geometry": mapping(merged)}]),
                     ("prediction_areas_by_stretch.geojson", feats),
                     ("prediction_area_water.geojson", [{"type": "Feature", "properties": water_props,
                                                         "geometry": mapping(water_wgs)}])]:
        (out / name).write_text(json.dumps({"type": "FeatureCollection", "features": fs}, separators=(",", ":")))
        print(f"{name}: {len(fs)} feature(s), {(out / name).stat().st_size / 1e3:.0f} kB")
