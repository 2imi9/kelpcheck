# Figure 6: SST cube and kelp canopy

How `docs/figures/q3_sst_cube.png` and `docs/figures/q3_sst_cube.webp` are made. Nothing here computes a
statistic; the Q3 result is in [docs/q3.md](../../../../q3.md).

1. `python make_cube.py cube.zarr` builds a quarterly cube, 2002 Q3 to 2026 Q3, on the 0.01° MUR grid. It holds
   the SST anomaly as `kelp/prep/sst.py` defines it, per pixel, and Kelpwatch canopy summed per cell. Land,
   the Channel Islands included, comes from MUR's own mask. `sst_kelp` is for display only: the anomaly, with
   each quarter's kelp cells set to 100 + hectares. 2023 Q2 and 2025 Q4 have two MUR months, not three.
2. Apply `zarr-sql-views.patch` to [zarr-sql-views](https://github.com/dzole0311/zarr-sql-views) at commit 9c1bb2c
   (ISC licence). The patch adds quarter labels, an anomaly palette, grey land, green kelp cells, the full
   Channel box and a canvas save hook. Copy the cube into its `public/` folder, run `npm install` and
   `npm run dev`, and open
   `/?dataset=http://127.0.0.1:5173/cube.zarr&variable=sst_kelp&extent=[-120.655,33.845,-118.995,34.655]`.
3. Save the canvas from the browser console, once with no filter (`all.png`) and once after the SQL filter
   `WHERE (value > 1 AND value < 100) OR value >= 105 OR (value IS NULL AND year = 2002.5)` (`filtered.png`):
   `document.querySelector('canvas').toBlob(b => fetch('/__save_png?name=all.png', {method: 'POST', body: b}))`.
   The images go to `captures/`. The filter keeps cells above +1 °C, kelp cells with at least 5 ha, and land
   on the first layer only, as a base map.
4. `python compose_figure.py cube.zarr captures/all.png captures/filtered.png q3_sst_cube.png` adds the canopy
   panel from `data/processed/canopy_by_stretch.csv`, the series Q3 tested.
5. For the animation, clear the filter, step the time slider one quarter at a time from 2002 Q3 and save
   `frame_000.png` to `frame_096.png`. Then `python make_animation.py captures q3_sst_cube.webp`.
