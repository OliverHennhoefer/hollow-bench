#!/usr/bin/env python3
"""Regenerate the HollowBench logo SVGs (marks, stacked lockup, inline lockup, favicons).

The wordmark is set in Inter Display SemiBold (SIL Open Font License) and converted to
outlines, so the SVGs need no font. Needs: pip install fonttools; Inter 4.x from
https://github.com/rsms/inter/releases (set FONT below). Writes to /tmp/logo/out; copy the
chosen files into site/assets/brand/ and site/favicon.svg. PNG/ICO sizes were rendered from
these SVGs with a headless browser and Pillow.

Variants: "shell" (in use: a thick-walled hollow triangle), "open" (base broken), "echo"
(nested outlines). The mark is an original equilateral triangle, not derived from any
existing logo.
"""
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
import math, json
FONT = TTFont('/tmp/fonts/inter/extras/ttf/InterDisplay-SemiBold.ttf')
gs = FONT.getGlyphSet(); cmap = FONT.getBestCmap(); upm = FONT['head'].unitsPerEm
hmtx = FONT['hmtx']
def text_path(s, size, x0, y0, tracking=-0.02, anchor="middle"):
    sc = size / upm
    # width
    names = [cmap[ord(c)] for c in s]
    adv = [hmtx[n][0] * sc + tracking * size for n in names]
    w = sum(adv) - tracking * size
    x = x0 - (w / 2 if anchor == "middle" else 0)
    d = ""
    for n, a in zip(names, adv):
        pen = SVGPathPen(gs)
        tp = TransformPen(pen, (sc, 0, 0, -sc, x, y0))
        gs[n].draw(tp)
        d += pen.getCommands()
        x += a
    return d, w

def tri(cx, cy_base, side):
    h = side * math.sqrt(3) / 2
    return [(cx, cy_base - h), (cx + side / 2, cy_base), (cx - side / 2, cy_base)]
def scale_about(pts, c, s):
    return [(c[0] + (x - c[0]) * s, c[1] + (y - c[1]) * s) for x, y in pts]
def poly(pts):
    return "M" + "L".join(f"{x:.2f},{y:.2f}" for x, y in pts) + "Z"

SIDE, BASE, CX = 94, 89, 50
outer = tri(CX, BASE, SIDE)
h = SIDE * math.sqrt(3) / 2
inc = (CX, BASE - h / 3); r = h / 3

def mark_A(t=11):  # Shell: thick hollow triangle
    inner = scale_about(outer, inc, (r - t) / r)
    return f'<path fill-rule="evenodd" d="{poly(outer)}{poly(inner[::-1])}"/>'
def mark_B(t=11):  # Open: hollow triangle whose base is broken in the middle
    inner = scale_about(outer, inc, (r - t) / r)
    g = 9  # half gap
    (ax, ay), (bx, by), (cx_, cy_) = outer
    (ix, iy), (jx, jy), (kx, ky) = inner
    d = (f"M{ax:.2f},{ay:.2f}L{bx:.2f},{by:.2f}L{CX+g:.2f},{by:.2f}L{CX+g:.2f},{jy:.2f}L{jx:.2f},{jy:.2f}L{ix:.2f},{iy:.2f}"
         f"L{kx:.2f},{ky:.2f}L{CX-g:.2f},{ky:.2f}L{CX-g:.2f},{cy_:.2f}L{cx_:.2f},{cy_:.2f}Z")
    return f'<path d="{d}"/>'
def mark_C():  # Echo: nested outlines fading inward
    out = ""
    for k, (s, op, sw) in enumerate([(1, 1, 6.5), (0.62, .55, 5), (0.28, .25, 4)]):
        p = scale_about(tri(CX, BASE - 3.3, SIDE - 6.5), inc, s)
        out += f'<path d="{poly(p)}" fill="none" stroke="currentColor" stroke-opacity="{op}" stroke-width="{sw}" stroke-linejoin="miter"/>'
    return out

MARKS = {"shell": mark_A(), "open": mark_B(), "echo": mark_C()}
FAV = {"shell": mark_A(15), "open": mark_B(15), "echo": mark_C()}

def mark_svg(body, color="#1d1d1f", bg=None, pad=4):
    vb = f"{-pad} {-pad} {100 + 2 * pad} {100 + 2 * pad}"
    b = f'<rect x="{-pad}" y="{-pad}" width="{100+2*pad}" height="{100+2*pad}" rx="22" fill="{bg}"/>' if bg else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{100+2*pad}" height="{100+2*pad}" style="color:{color}">{b}<g fill="{color}">{body}</g></svg>'

def lockup_svg(body, color="#1d1d1f"):
    # mark 100 wide on top, two lines centred below
    d1, w1 = text_path("Hollow", 44, 50, 136)
    d2, w2 = text_path("Bench", 44, 50, 182)
    W = max(100, w1, w2) + 8
    x0 = 50 - W / 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.1f} -2 {W:.1f} 194" width="{W:.0f}" height="194" style="color:{color}">'
            f'<g fill="{color}"><g transform="translate(13,0) scale(.74)">{body}</g><path d="{d1}"/><path d="{d2}"/></g></svg>')

def inline_svg(body, color="#1d1d1f"):
    d, w = text_path("HollowBench", 60, 120, 76, anchor="start")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {120 + w + 4:.1f} 100" width="{120 + w + 4:.0f}" height="100" style="color:{color}">'
            f'<g fill="{color}">{body}<path d="{d}"/></g></svg>')

import os
os.makedirs('/tmp/logo/out', exist_ok=True)
for k, body in MARKS.items():
    open(f'/tmp/logo/out/mark-{k}.svg', 'w').write(mark_svg(body))
    open(f'/tmp/logo/out/lockup-{k}.svg', 'w').write(lockup_svg(body))
    open(f'/tmp/logo/out/inline-{k}.svg', 'w').write(inline_svg(body))
    open(f'/tmp/logo/out/favicon-{k}.svg', 'w').write(mark_svg(FAV[k], pad=3))
print("ok")
