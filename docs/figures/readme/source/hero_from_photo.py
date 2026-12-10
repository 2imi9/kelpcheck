#!/usr/bin/env python3
"""README hero from a photo, after living-ascii (github.com/yusen-dev/living-ascii, MIT).

The photo is rebuilt as a field of 5 x 7 stroke glyphs: every cell takes the colour and the texture direction (a
structure tensor) of the photo under it and picks one of 32 glyphs (8 angles x 4 weights, each weight lighting the same
number of pixels at every angle). To make the canopy float rather than turn in place, the photo itself flows under the
grid: each point moves on a small orbit, as kelp does under a passing swell, from three crossing swells of different
direction and length, so neighbouring patches move apart and together and the mats flex. Kelp moves more than water,
the glyphs follow the direction of whatever drifts under them, leaning the way the water carries it, and sun glints run
across the open water. Every moving term repeats a whole number of times per loop, so the last frame flows back into
the first. With --title, a word is cut out of the field as in living-ascii's hero (full strength inside the letters,
dimmed outside on the left); with --white it is set in white over the full-strength field instead (the README
hero: KelpCheck on one line, centred, in solid white). --field dims the kelp field toward black under the title.

Source photo: aerial view of a Macrocystis kelp forest off Monterey, California, (c) Ralph Pace. It is not in git;
pass its path. Needs numpy, scipy and Pillow (the project venv has them) and one of the fonts named below.

Usage: hero_from_photo.py <photo> <out.webp> [--y0 200] [--still still.png] [--title kelp] [--caption "..."]
The README hero, from the repository root (about a minute):
    .venv/bin/python docs/figures/readme/source/hero_from_photo.py data/raw/readme/kelp_monterey_ralph_pace.webp \
        docs/figures/readme/hero.webp --title KelpCheck --white --field 0.5
"""
import argparse
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates

W, H = 1200, 500  # composed frame; saved at 960 x 400, the width GitHub shows
MARGIN = 30  # rows of photo kept above and below the crop, so drifting cells near the edge still see real kelp
CW, CH = 5, 7  # glyph cell
N_FRAMES, FPS = 64, 16  # a 4 s loop
WEIGHTS = (5, 7, 10, 14)  # pixels lit per glyph, light to heavy (of 35)
SATURATION, VALUE = 1.4, 1.1  # the glyph field reads duller than the photo without a lift
DRIFT_WATER, DRIFT_KELP = 3.0, 14.0  # orbit radius in pixels
# (path, index in the collection): macOS system fonts first, as living-ascii uses, then common Linux ones
TITLE_FONTS = [("/System/Library/Fonts/Avenir Next.ttc", 8), ("/usr/share/fonts/urw-base35/NimbusSans-Bold.otf", 0)]
MONO_FONTS = [("/System/Library/Fonts/Menlo.ttc", 0), ("/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono.ttf", 0)]
CREAM = (238, 236, 214)


def glyphs():
    """32 stroke glyphs, index angle * 4 + weight: a line through the cell centre at 0, 22.5, ... 157.5 degrees from
    horizontal, lighting exactly WEIGHTS[w] pixels (those nearest the line, within its length)."""
    ys, xs = np.mgrid[0:CH, 0:CW]
    px, py = xs + 0.5 - CW / 2, ys + 0.5 - CH / 2  # y down
    out = np.zeros((8 * len(WEIGHTS), CH, CW), bool)
    for a in range(8):
        t = math.pi * a / 8
        perp = np.abs(px * math.sin(t) + py * math.cos(t))
        along = np.abs(px * math.cos(t) - py * math.sin(t))
        score = perp + 10.0 * (along > 3.3)  # keep the stroke inside its length
        order = np.argsort(score, axis=None, kind="stable")
        for w, k in enumerate(WEIGHTS):
            m = np.zeros(CH * CW, bool)
            m[order[:k]] = True
            out[a * len(WEIGHTS) + w] = m.reshape(CH, CW)
    return out


def fields(img):
    """Full-resolution fields to sample from: colour (lifted, and blurred to a cell's mean), the texture direction as a
    doubled-angle vector weighted by its coherence (y up), luminance, how much a pixel is kelp rather than water, and a
    smooth large-scale brightness that sets where the swells arrive early or late."""
    hsv = np.asarray(img.convert("HSV"), float)
    hsv[..., 1] = np.clip(hsv[..., 1] * SATURATION, 0, 255)
    hsv[..., 2] = np.clip(hsv[..., 2] * VALUE, 0, 255)
    rgb = np.asarray(Image.fromarray(hsv.astype(np.uint8), "HSV").convert("RGB"), float) / 255
    lum = rgb @ np.array([0.299, 0.587, 0.114])
    gy, gx = np.gradient(gaussian_filter(lum, 1.2))
    # wide enough to follow fronds, not curls
    j11, j22, j12 = (gaussian_filter(v, 8) for v in (gx * gx, gy * gy, gx * gy))
    phi = 0.5 * np.arctan2(2 * j12, j11 - j22)  # strongest gradient, image coordinates (y down)
    direction = -(phi + math.pi / 2)  # along the strands, y up
    coherence = np.sqrt((j11 - j22) ** 2 + 4 * j12 ** 2) / (j11 + j22 + 1e-9)
    r, b = rgb[..., 0], rgb[..., 2]
    kelp = gaussian_filter(np.clip((r - b) / (r + b + 1e-6) * 2.5 + 0.5, 0, 1), 6)
    return {"r": gaussian_filter(rgb[..., 0], 1.5), "g": gaussian_filter(rgb[..., 1], 1.5),
            "b": gaussian_filter(rgb[..., 2], 1.5), "c2": coherence * np.cos(2 * direction),
            "s2": coherence * np.sin(2 * direction), "lum": gaussian_filter(lum, 1.5), "kelp": kelp,
            "big": gaussian_filter(lum, 40)}


def frames(img):
    g = glyphs()
    f = fields(img)
    hc, wc = H // CH + 1, W // CW
    yy, xx = np.mgrid[0:hc, 0:wc]
    y0, x0 = yy * CH + CH / 2 + MARGIN, xx * CW + CW / 2.0  # cell centres in the margined photo
    sample = lambda name, y, x: map_coordinates(f[name], [y, x], order=1, mode="nearest")
    kelp, big = sample("kelp", y0, x0), sample("big", y0, x0)
    lag = 2 * math.pi * (big - big.mean()) / (np.ptp(big) + 1e-9)  # sub-groups ride the swell at their own moments
    radius = DRIFT_WATER + (DRIFT_KELP - DRIFT_WATER) * kelp
    weight_cut = np.quantile(sample("lum", y0, x0), [0.25, 0.5, 0.75])
    mc, ms = f["c2"].mean(), f["s2"].mean()  # the canopy's mean direction, for water with no texture of its own
    u, w = x0 / W, (y0 - MARGIN) / H
    for t in range(N_FRAMES):
        p = 2 * math.pi * t / N_FRAMES
        a1 = 2 * math.pi * (1.3 * u + 0.6 * w) - p + 0.6 * lag  # main swell, from the left
        a2 = 2 * math.pi * (-0.7 * u + 1.6 * w) - 2 * p + lag + 1.1  # a cross swell, twice as fast
        a3 = 2 * math.pi * (2.9 * u - 2.1 * w) - p + 2.0  # short chop
        dx = radius * (0.65 * np.sin(a1) + 0.25 * np.sin(a2)) + 1.5 * np.sin(a3)
        dy = radius * (0.45 * np.cos(a1) + 0.35 * np.cos(a2)) + 1.5 * np.cos(a3)  # orbits, not a shove
        y, x = y0 - dy, x0 - dx  # what drifts into this cell
        col = np.stack([sample(c, y, x) for c in "rgb"], -1)
        c2, s2, k = sample("c2", y, x), sample("s2", y, x), sample("kelp", y, x)
        coh = np.hypot(c2, s2)
        # Fronds stream with the water: lean the texture direction toward the way this patch is moving now.
        vx = radius * (0.65 * np.cos(a1) + 0.5 * np.cos(a2)) + 1.5 * np.cos(a3)
        vy = -radius * (0.45 * np.sin(a1) + 0.7 * np.sin(a2)) - 1.5 * np.sin(a3)
        flow = np.arctan2(vy, vx)  # y up, like the texture direction
        lean = 0.3 + 0.3 * k  # water ripples run with the swell too
        base = 0.5 * np.arctan2(s2 + (1 - coh) * ms + lean * np.sin(2 * flow),
                                c2 + (1 - coh) * mc + lean * np.cos(2 * flow))
        angle = (base + (0.10 + 0.20 * k) * (0.7 * np.sin(a1) + 0.3 * np.sin(a2))) % math.pi  # bend with the swell
        weight = np.digitize(sample("lum", y, x), weight_cut)
        glint = (1 - k) * np.clip(np.sin(2 * math.pi * (3.1 * u + 1.7 * w) - p)
                                  * np.sin(2 * math.pi * (-2.3 * u + 2.9 * w) - 2 * p), 0, 1) ** 3
        light = 1 + 0.6 * glint + 0.12 * k * np.cos(2 * (angle - 0.6))
        idx = np.rint(angle / (math.pi / 8)).astype(int) % 8 * len(WEIGHTS) + weight
        mask = g[idx].transpose(0, 2, 1, 3).reshape(hc * CH, wc * CW)
        ink = np.repeat(np.repeat(np.clip(col * 1.22 * light[..., None], 0, 1), CH, 0), CW, 1)
        paper = np.repeat(np.repeat(col * 0.42, CH, 0), CW, 1)
        yield np.where(mask[..., None], ink, paper)[:H]


def font(choices, size):
    for path, index in choices:
        try:
            return ImageFont.truetype(path, size, index=index)
        except OSError:
            continue
    raise SystemExit(f"none of these fonts found: {choices}")


def gain_and_text(title, caption, white=False, opacity=1.0):
    """The gain per pixel and the static text layer. With no title the whole field is at full strength. By default the
    title is cut out of the field as in living-ascii's hero (full strength inside the letters, dimmed outside on the
    left); with white=True it is set in white at the given opacity over the full-strength field, with a soft dark halo
    so it reads against the kelp."""
    text = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if caption:
        ImageDraw.Draw(text).text((58, 452), caption, font=font(MONO_FONTS, 22), fill=CREAM + (235,))
    if not title:
        return np.ones((H, W, 1)), text
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    lines = title.split("/")  # "Kelp/Check" sets two lines, as living-ascii sets "living" over "ascii"
    if len(lines) == 1:  # one line, as large as fits in 90% of the width (at most 330 px), centred
        size = min(330, int(0.9 * W * 100 / font(TITLE_FONTS, 100).getlength(title)))
        d.text((W / 2, H / 2), title, font=font(TITLE_FONTS, size), fill=255, anchor="mm")
    else:
        big = font(TITLE_FONTS, 188)
        for i, line in enumerate(lines):
            d.text((50, 22 + 184 * i), line, font=big, fill=255)
    if white:
        wide = np.asarray(mask.filter(ImageFilter.MaxFilter(17)).filter(ImageFilter.GaussianBlur(14)), float) / 255
        letters = Image.new("RGBA", (W, H), (255, 255, 255, 0))
        letters.putalpha(mask.point(lambda v: round(v * opacity)))
        text.alpha_composite(letters)
        return (1 - 0.35 * wide)[..., None], text
    halo = np.asarray(mask.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(6)), float) / 255
    m = np.asarray(mask, float) / 255
    start = mask.getbbox()[2] - 80  # dim behind the title, back to full strength over 360 px to its right
    r = np.clip((np.arange(W) - start) / 360, 0, 1)
    ramp = (r * r * (3 - 2 * r))[None, :]
    outside = (0.17 + 0.83 * ramp) * (1 - 0.55 * halo * (1 - ramp))
    return (m + (1 - m) * outside)[..., None], text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photo")
    ap.add_argument("out")
    ap.add_argument("--y0", type=int, default=200, help="top row of the 1200 x 500 crop, after scaling to 1200 wide")
    ap.add_argument("--still", help="also write one frame as a PNG")
    ap.add_argument("--title", default="", help="a word to cut out of the field, as in living-ascii's hero; a slash "
                    "splits it into two lines, e.g. Kelp/Check (none by default)")
    ap.add_argument("--caption", default="", help="a line of text under it (none by default)")
    ap.add_argument("--white", action="store_true", help="set the title in white over the field, not cut out")
    ap.add_argument("--opacity", type=float, default=1.0, help="opacity of the white title (1 = solid)")
    ap.add_argument("--field", type=float, default=1.0, help="opacity of the kelp field over black, under the title "
                    "(1 = full strength)")
    ap.add_argument("--quality", type=int, default=50, help="WebP quality")
    a = ap.parse_args()
    src = Image.open(a.photo).convert("RGB")
    src = src.resize((W, round(src.height * W / src.width)), Image.LANCZOS)
    assert MARGIN <= a.y0 and a.y0 + H + MARGIN <= src.height, "the crop and its margin must fit inside the photo"
    img = src.crop((0, a.y0 - MARGIN, W, a.y0 + H + MARGIN))
    gain, text = gain_and_text(a.title, a.caption, a.white, a.opacity)
    out = []
    for fr in frames(img):
        im = Image.fromarray((np.clip(fr * gain * a.field, 0, 1) * 255).astype(np.uint8)).convert("RGBA")
        im.alpha_composite(text)
        out.append(im.convert("RGB"))
    if a.still:
        out[0].save(a.still)
    small = [fr.resize((960, 400), Image.LANCZOS) for fr in out]
    small[0].save(a.out, "WEBP", save_all=True, append_images=small[1:], duration=round(1000 / FPS), loop=0,
                  quality=a.quality, method=6)
    print(len(small), "frames ->", a.out)


if __name__ == "__main__":
    main()
