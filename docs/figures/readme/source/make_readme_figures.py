#!/usr/bin/env python3
"""README figures: an animated hero and three section headers, in the style of living-ascii
(github.com/yusen-dev/living-ascii, MIT): a name cut out of a living ASCII field, and dark section bars with a small
field of turning strokes.

The field is a kelp canopy seen from above: golden fronds drifting on turquoise water. The colours follow an aerial
photo of a Macrocystis forest off Monterey (Ralph Pace), used only as a colour reference; nothing is traced from it.
Each frond is a line of ASCII set along a curve that undulates (SMIL), so every character turns with the frond under
it, and the whole frond sways about its anchor (CSS). The word is drawn at full strength; outside it the field is
dimmed on the left, behind the title, and comes back to full strength on the right.

Stdlib only and deterministic. Usage: python3 make_readme_figures.py <out dir>
Writes hero_procedural.svg (the README hero again since 2026-12-01: hero.webp from hero_from_photo.py was made from a
copyrighted photo, so it left the public repository) and
section-results.svg, section-layout.svg, section-todo.svg.
"""
import math
import os
import random
import sys

W, H = 1200, 500
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
TITLE_FONT = "'Avenir Next', Avenir, 'Helvetica Neue', 'Segoe UI', Arial, sans-serif"
WATER_TOP, WATER_BOTTOM, DIM, CREAM = "#1a9b9c", "#0e8187", "#05363b", "#eeecd6"
GOLD = ["#f0cf8f", "#e2b56f", "#d09d57", "#b98445", "#9c6b35", "#7a5228"]  # sunlit mat to dark edge
GLINT = "#b8eee6"
GLYPHS = ["~-~=~-~=~-~=~-~=", "-~-~-~-~-~-~-~-~", "~~~~~~~~~~~~~~~~", "=~-~=~-~=~-~=~-~",
          "/\\/\\/\\/\\/\\/\\/\\/\\", ")))))))))))))))))", "~=~=~=~=~=~=~=~="]


def canopy(x, y):
    """Smooth 0 to 1 field: where the canopy is thick."""
    v = (math.sin(x / 173 + 0.7) * math.cos(y / 97 - 0.4) + 0.6 * math.sin((x + 2 * y) / 131 + 2.1)
         + 0.4 * math.cos((x - y) / 61 + 0.3))
    return min(1.0, max(0.0, 0.5 + v / 3.6))


def drift(x, y):
    """Local current direction in degrees: a mean drift to the lower right, bent by slow eddies."""
    return 22 + 55 * math.sin(x / 210 + y / 150) + 25 * math.cos(y / 70 - x / 330)


def frond_path(i):
    """Path i (0 to 6) and its two shapes; the SMIL animation swings between them."""
    length, amp = 64 + 6 * i, 12 + 3 * (i % 3)
    a = f"M0 0C{0.30 * length:.1f} {-amp:.1f} {0.62 * length:.1f} {1.1 * amp:.1f} {length:.1f} {0.2 * amp:.1f}"
    b = (f"M0 0C{0.32 * length:.1f} {0.9 * amp:.1f} {0.60 * length:.1f} {-1.2 * amp:.1f} "
         f"{0.97 * length:.1f} {-0.4 * amp:.1f}")
    dur = 4.8 + 0.55 * i
    spline = "0.42 0 0.58 1"
    return (f'<path id="p{i}" d="{a}"><animate attributeName="d" dur="{dur:.2f}s" repeatCount="indefinite" '
            f'values="{a};{b};{a}" keyTimes="0;0.5;1" calcMode="spline" keySplines="{spline};{spline}"/></path>')


def hero():
    rng = random.Random(7)
    fronds = []
    sx, sy = 32, 21
    for row in range(int((H + 60) / sy) + 1):
        for col in range(int((W + 100) / sx) + 1):
            x = -80 + col * sx + rng.uniform(-sx / 2, sx / 2)
            y = -30 + row * sy + rng.uniform(-sy / 2, sy / 2)
            c = canopy(x, y)
            if 30 < x < 760 and 70 < y < 420:  # one thick mat behind the word, like the middle of a bed
                c = max(c, 0.8)
            if rng.random() < (1 - c) * 0.65:  # open water where the canopy thins
                continue
            angle = drift(x, y) + rng.uniform(-18, 18)
            shade = min(5, max(0, int((1 - c) * 4 + rng.uniform(-1, 1))))
            fronds.append((c, f'<g transform="translate({x:.0f} {y:.0f}) rotate({angle:.0f}) '
                              f'scale({rng.uniform(0.85, 1.15):.2f})"><use href="#t{rng.randrange(7)}" class="w" '
                              f'fill="{GOLD[shade]}" fill-opacity="{0.65 + 0.35 * c:.2f}" '
                              f'style="--d:{-(0.007 * x + 0.005 * y + rng.uniform(0, 1.5)):.2f}s"/></g>'))
    fronds.sort(key=lambda f: f[0])  # thick mats drawn last, on top
    glints = []
    while len(glints) < 110:
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        if canopy(x, y) < 0.38:
            glints.append(f'<text x="{x:.0f}" y="{y:.0f}" class="g" style="animation-delay:{-rng.uniform(0, 6):.1f}s;'
                          f'animation-duration:{rng.uniform(3, 6):.1f}s">{rng.choice(".,`.")}</text>')
    title = f'x="40" y="332" font-family="{TITLE_FONT}" font-size="330" font-weight="800" letter-spacing="-6"'
    defs = "\n".join(frond_path(i) for i in range(7))
    texts = "\n".join(f'<text id="t{i}" class="fr"><textPath href="#p{i}">{s}</textPath></text>'
                      for i, s in enumerate(GLYPHS))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
<title id="t">kelp</title>
<desc id="d">The word kelp cut out of a kelp canopy seen from above: lines of ASCII characters drift like golden fronds on turquoise water. Below it: sentinel-2, olmoearth, kelp map.</desc>
<defs>
<style>
.fr{{font-family:{MONO};font-size:16px;font-weight:700}}
.w{{transform-origin:0 0;animation:w 9s ease-in-out infinite alternate;animation-delay:var(--d)}}
@keyframes w{{from{{transform:rotate(-7deg)}}to{{transform:rotate(7deg)}}}}
.g{{font-family:{MONO};font-size:15px;font-weight:700;fill:{GLINT};animation:g 4s ease-in-out infinite}}
@keyframes g{{0%,100%{{opacity:.1}}50%{{opacity:.85}}}}
@media (prefers-reduced-motion:reduce){{.w,.g{{animation:none}}}}
</style>
<linearGradient id="water" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{WATER_TOP}"/><stop offset="1" stop-color="{WATER_BOTTOM}"/></linearGradient>
<linearGradient id="ramp" x1="0" y1="0" x2="{W}" y2="0" gradientUnits="userSpaceOnUse"><stop offset="0.53" stop-color="#d0d0d0"/><stop offset="0.84" stop-color="#000"/></linearGradient>
<filter id="soft" x="-10%" y="-20%" width="120%" height="140%"><feGaussianBlur stdDeviation="7"/></filter>
<mask id="dim" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">
<rect width="{W}" height="{H}" fill="url(#ramp)"/>
<text {title} fill="none" stroke="#ececec" stroke-width="18" filter="url(#soft)">kelp</text>
<text {title} fill="#000">kelp</text>
</mask>
{defs}
{texts}
</defs>
<rect width="{W}" height="{H}" fill="url(#water)"/>
{chr(10).join(glints)}
{chr(10).join(f for _, f in fronds)}
<rect width="{W}" height="{H}" fill="{DIM}" mask="url(#dim)"/>
<text x="58" y="472" xml:space="preserve" font-family="{MONO}" font-size="22" fill="{CREAM}" fill-opacity="0.94">sentinel-2  →  olmoearth  →  kelp map</text>
</svg>
'''


SECTIONS = {
    "results": ("01", "Results so far", "What the runs show; every error is a disagreement with Kelpwatch"),
    "layout": ("02", "Layout", "Code, cluster jobs, hand labels and the full record"),
    "todo": ("03", "Still to do", "The next checks, in order"),
}
BAR, NUM, FG, MUTED = "#06343a", "#e2c487", "#eef0dc", "#93bdb6"


def mix(a, b, t):
    pa, pb = ([int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(pa, pb))


def section(num, title, sub, phase):
    """A dark bar with a number, a title, a subtitle, and 15 x 4 strokes turning in a wave. Each section starts the
    wave later, so reading down the page plays it forward."""
    strokes = []
    for r in range(4):
        for c in range(15):
            u = c / 15
            ang = 0.95 + 0.75 * math.sin(2 * math.pi * (1.1 * u + 0.18 * r) - phase)
            lum = 0.5 + 0.5 * math.sin(2 * math.pi * (0.8 * u - 0.12 * r) - phase + 1.3)
            fade = min(1.0, (c + 1) / 5)
            strokes.append(f'<g transform="translate({823 + 22 * c} {40 + 24 * r}) rotate({-math.degrees(ang):.0f})">'
                           f'<line class="s" x1="-8.5" y1="0" x2="8.5" y2="0" stroke="{mix(GOLD[5], GOLD[0], lum)}" '
                           f'opacity="{fade:.2f}" style="animation-delay:{-(0.18 * c + 0.45 * r + phase):.2f}s"/></g>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="148" viewBox="0 0 1200 148" role="img" aria-labelledby="t d">
<title id="t">{num} {title}</title>
<desc id="d">{sub}</desc>
<style>
.s{{transform-origin:0 0;animation:s 3.6s ease-in-out infinite alternate}}
@keyframes s{{from{{transform:rotate(-28deg)}}to{{transform:rotate(28deg)}}}}
@media (prefers-reduced-motion:reduce){{.s{{animation:none}}}}
</style>
<rect width="1200" height="148" rx="22" fill="{BAR}"/>
<text x="56" y="80" font-family="{MONO}" font-size="26" font-weight="600" fill="{NUM}">{num}</text>
<text x="112" y="82" font-family="{SANS}" font-size="44" font-weight="700" fill="{FG}">{title}</text>
<text x="114" y="118" font-family="{SANS}" font-size="21" fill="{MUTED}">{sub}</text>
<g stroke-width="3.4" stroke-linecap="round">
{chr(10).join(strokes)}
</g>
</svg>
'''


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "hero_procedural.svg"), "w") as f:
        f.write(hero())
    for k, (key, (num, title, sub)) in enumerate(SECTIONS.items()):
        with open(os.path.join(out, f"section-{key}.svg"), "w") as f:
            f.write(section(num, title, sub, 1.1 * k))
    print("wrote hero_procedural.svg and", len(SECTIONS), "section headers to", out)
