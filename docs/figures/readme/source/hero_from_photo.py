#!/usr/bin/env python3
"""README hero from a photo, after living-ascii (github.com/yusen-dev/living-ascii, MIT).

The photo is rebuilt as a field of 5 x 7 stroke glyphs: every cell takes the direction the image's texture runs at that
point (a structure tensor) and the cell's own colour, and picks one of 32 glyphs (8 angles x 4 weights, each weight
lighting the same number of pixels at every angle). The angles then sway in waves that sweep across the frame, so the
glyphs turn with the kelp beneath them; every moving term repeats a whole number of times per loop, so the last frame
flows back into the first. With --title, a word is cut out of the field as in living-ascii's hero (full strength inside
the letters, dimmed outside on the left); the README uses the plain field, with no text.

Source photo: aerial view of a Macrocystis kelp forest off Monterey, California, (c) Ralph Pace. It is not in git;
pass its path. Needs numpy, scipy and Pillow (the project venv has them) and one of the fonts named below.

Usage: hero_from_photo.py <photo> <out.webp> [--y0 200] [--still still.png] [--title kelp] [--caption "..."]
The README hero, from the repository root (about 30 s):
    .venv/bin/python docs/figures/readme/source/hero_from_photo.py data/raw/readme/kelp_monterey_ralph_pace.webp \
        docs/figures/readme/hero.webp
"""
import argparse
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import gaussian_filter

W, H = 1200, 500  # composed frame; saved at 960 x 400, the width GitHub shows
CW, CH = 5, 7  # glyph cell
N_FRAMES, FPS = 48, 12  # a 4 s loop
WEIGHTS = (5, 7, 10, 14)  # pixels lit per glyph, light to heavy (of 35)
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


def texture(img):
    """Per cell: texture direction (radians, mod pi, y up), its coherence (0 to 1), mean colour, luminance and a
    smooth large-scale brightness used to set where the waves arrive early or late."""
    rgb = np.asarray(img, float) / 255
    lum = rgb @ np.array([0.299, 0.587, 0.114])
    gy, gx = np.gradient(gaussian_filter(lum, 1.2))
    j11, j22, j12 = (gaussian_filter(v, 6) for v in (gx * gx, gy * gy, gx * gy))
    hc, wc = H // CH + 1, W // CW
    cy = (np.arange(hc) * CH + CH // 2).clip(0, H - 1)
    cx = np.arange(wc) * CW + CW // 2
    J11, J22, J12 = (v[np.ix_(cy, cx)] for v in (j11, j22, j12))
    phi = 0.5 * np.arctan2(2 * J12, J11 - J22)  # strongest gradient, image coordinates (y down)
    direction = -(phi + math.pi / 2)  # along the strands, y up
    coherence = np.sqrt((J11 - J22) ** 2 + 4 * J12 ** 2) / (J11 + J22 + 1e-9)
    pad = np.pad(rgb, ((0, hc * CH - H), (0, 0), (0, 0)), mode="edge")
    colour = pad.reshape(hc, CH, wc, CW, 3).mean(axis=(1, 3))
    big = gaussian_filter(lum, 40)[np.ix_(cy, cx)]
    return direction, coherence, colour, colour @ np.array([0.299, 0.587, 0.114]), big


def frames(img):
    g = glyphs()
    direction, coh, colour, lum, big = texture(img)
    hc, wc = direction.shape
    # Where the texture is weak (open water) the strokes lean with the mean drift of the canopy instead.
    v = coh[..., None] * np.stack([np.cos(2 * direction), np.sin(2 * direction)], -1)
    mean = v.reshape(-1, 2).sum(0)
    base = 0.5 * np.arctan2(v[..., 1] + (1 - coh) * mean[1] / np.abs(mean).sum(),
                            v[..., 0] + (1 - coh) * mean[0] / np.abs(mean).sum())
    weight = np.clip((np.argsort(np.argsort(lum, axis=None)).reshape(lum.shape) * len(WEIGHTS)) // lum.size,
                     0, len(WEIGHTS) - 1)
    yy, xx = np.mgrid[0:hc, 0:wc]
    u, w = xx / wc, yy / hc
    lag = 2 * math.pi * (big - big.mean()) / (np.ptp(big) + 1e-9)  # sub-groups turn at their own moments
    amp = 0.18 + 0.32 * coh  # kelp turns more than water
    ink = np.clip(colour * 1.35, 0, 1)
    paper = colour * 0.28
    for t in range(N_FRAMES):
        p = 2 * math.pi * t / N_FRAMES
        sway = (0.6 * np.sin(2 * math.pi * (1.0 * u + 0.35 * w) - p + 0.5 * lag)
                + 0.3 * np.sin(2 * math.pi * (0.4 * u - 0.8 * w) - 2 * p + lag)
                + 0.1 * np.sin(p))  # turning waves, drifting sub-groups, and a slow lean of the whole field
        angle = (base + amp * sway) % math.pi
        light = 1 + 0.15 * np.cos(2 * (angle - 0.6)) * (0.5 + 0.5 * np.sin(2 * math.pi * (u - w) - p))  # glints
        idx = np.rint(angle / (math.pi / 8)).astype(int) % 8 * len(WEIGHTS) + weight
        mask = g[idx].transpose(0, 2, 1, 3).reshape(hc * CH, wc * CW)
        col = np.repeat(np.repeat(np.clip(ink * light[..., None], 0, 1), CH, 0), CW, 1)
        bg = np.repeat(np.repeat(paper, CH, 0), CW, 1)
        yield np.where(mask[..., None], col, bg)[:H]


def font(choices, size):
    for path, index in choices:
        try:
            return ImageFont.truetype(path, size, index=index)
        except OSError:
            continue
    raise SystemExit(f"none of these fonts found: {choices}")


def gain_and_text(title, caption):
    """living-ascii's hero layout: the gain per pixel (1 inside the letters of the title, dimmed outside on the left)
    and the static text layer. With no title the whole field is at full strength."""
    text = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if caption:
        ImageDraw.Draw(text).text((58, 452), caption, font=font(MONO_FONTS, 22), fill=CREAM + (235,))
    if not title:
        return np.ones((H, W, 1)), text
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).text((40, 338), title, font=font(TITLE_FONTS, 330), fill=255, anchor="ls")
    halo = np.asarray(mask.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(6)), float) / 255
    m = np.asarray(mask, float) / 255
    r = np.clip((np.arange(W) - 640) / 360, 0, 1)
    ramp = (r * r * (3 - 2 * r))[None, :]
    outside = (0.17 + 0.83 * ramp) * (1 - 0.55 * halo * (1 - ramp))
    return (m + (1 - m) * outside)[..., None], text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photo")
    ap.add_argument("out")
    ap.add_argument("--y0", type=int, default=200, help="top row of the 1200 x 500 crop, after scaling to 1200 wide")
    ap.add_argument("--still", help="also write one frame as a PNG")
    ap.add_argument("--title", default="", help="a word to cut out of the field, as in living-ascii's hero (none by default)")
    ap.add_argument("--caption", default="", help="a line of text under it (none by default)")
    a = ap.parse_args()
    src = Image.open(a.photo).convert("RGB")
    src = src.resize((W, round(src.height * W / src.width)), Image.LANCZOS)
    img = src.crop((0, a.y0, W, a.y0 + H))
    gain, text = gain_and_text(a.title, a.caption)
    out = []
    for f in frames(img):
        im = Image.fromarray((np.clip(f * gain, 0, 1) * 255).astype(np.uint8)).convert("RGBA")
        im.alpha_composite(text)
        out.append(im.convert("RGB"))
    if a.still:
        out[0].save(a.still)
    small = [f.resize((960, 400), Image.LANCZOS) for f in out]
    small[0].save(a.out, "WEBP", save_all=True, append_images=small[1:], duration=round(1000 / FPS), loop=0,
                  quality=45, method=6)
    print(len(small), "frames ->", a.out)


if __name__ == "__main__":
    main()
