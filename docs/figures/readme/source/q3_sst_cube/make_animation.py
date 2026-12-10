"""Animated WebP of the SST anomaly cube growing one quarter at a time (README, Figure 6 animation).

Frames are canvas captures from the patched zarr-sql-views (frame_000.png to frame_096.png, 2002 Q3 to 2026 Q3),
taken with the time slider stepped one quarter per frame and no SQL filter, on the display variable sst_kelp
(green cells: Kelpwatch canopy that quarter, darker for more).

Usage: python make_animation.py <frames_dir> <out.webp>   (needs numpy, matplotlib, pillow)
"""

import sys
from pathlib import Path

import numpy as np
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

WIDTH = 900
ANOMALY_STOPS = ["#2166ac", "#67a9cf", "#d1e5f0", "#f7f7f7", "#fddbc7", "#ef8a62", "#b2182b"]


def flatten(path):
    im = np.asarray(Image.open(path).convert("RGBA")).astype(float) / 255
    return im[..., :3] * im[..., 3:] + (1 - im[..., 3:]), im[..., 3]


def colorbar(draw, x, y, w, h, font):
    stops = [tuple(int(s[i : i + 2], 16) for i in (1, 3, 5)) for s in ANOMALY_STOPS]
    for k in range(w):
        u = k / (w - 1) * (len(stops) - 1)
        i = min(int(u), len(stops) - 2)
        f = u - i
        c = tuple(round(stops[i][j] + (stops[i + 1][j] - stops[i][j]) * f) for j in range(3))
        draw.line([(x + k, y), (x + k, y + h)], fill=c)
    for v, label in ((-2.5, "−2.5"), (0, "0"), (2.5, "+2.5 °C")):
        tx = x + (v + 2.5) / 5 * w
        draw.text((tx, y + h + 3), label, fill=(60, 60, 60), font=font, anchor="ma")


def main():
    frames_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    paths = sorted(frames_dir.glob("frame_*.png"))
    assert len(paths) == 97, len(paths)
    _, alpha = flatten(paths[-1])
    ys, xs = np.nonzero(alpha > 0.04)
    pad = 20
    box = (max(xs.min() - pad, 0), max(ys.min() - pad, 0), xs.max() + pad, ys.max() + pad)
    scale = WIDTH / (box[2] - box[0])
    size = (WIDTH, round((box[3] - box[1]) * scale))
    top = 70
    sans = font_manager.findfont("DejaVu Sans")
    bold = font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans", weight="bold"))
    big, small = ImageFont.truetype(bold, 26), ImageFont.truetype(sans, 13)
    frames = []
    for i, p in enumerate(paths):
        rgb, _ = flatten(p)
        im = Image.fromarray((rgb * 255).astype(np.uint8)).crop(box).resize(size, Image.LANCZOS)
        canvas = Image.new("RGB", (size[0], size[1] + top), "white")
        canvas.paste(im, (0, top))
        d = ImageDraw.Draw(canvas)
        year, quarter = 2002 + (i + 2) // 4, (i + 2) % 4 + 1
        d.text((16, 14), f"{year} Q{quarter}", fill=(20, 20, 20), font=big)
        d.text((150, 22), "SST anomaly (MUR; vs 2003 to 2024) and kelp canopy (Kelpwatch)", fill=(70, 70, 70),
               font=small)
        colorbar(d, size[0] - 270, 18, 220, 10, small)
        d.rectangle([150, 44, 162, 54], fill=(140, 219, 115))
        d.rectangle([163, 44, 175, 54], fill=(0, 92, 31))
        d.text((182, 42), "kelp canopy: light little, dark more", fill=(70, 70, 70), font=small)
        frames.append(canvas)
    durations = [110] * (len(frames) - 1) + [2500]
    out.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=durations, loop=0, quality=72, method=6)
    print(f"{len(frames)} frames, {canvas.size[0]}x{canvas.size[1]} -> {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
