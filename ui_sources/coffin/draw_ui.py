"""Draws the Deep Freezer container panels (coffin frame, claws, ice) for any grid.

Stdlib only; needs ImageMagick (`magick`) on PATH to rasterise the SVG.
Usage: python draw_ui.py OUT_DIR [2x2 3x4 ...]
Slots are not drawn: the game puts its own inv_slot.tex on top of the panel.
The slot grid centre is always the exact centre of the PNG, so it lines up with
the 75 px grid in modmain.lua without any offset.
"""
import math, os, random, subprocess, sys

SLOT = 75          # grid step used by the game
SS = 3             # supersampling
GRIDS = ["2x2", "2x3", "3x3", "3x4", "4x4", "5x4", "5x5"]

INK = "#08090c"


# ---------------------------------------------------------------- ink strokes
class Noise:
    def __init__(self, rnd):
        self.v = [rnd.uniform(-1, 1) for _ in range(512)]

    def __call__(self, x):
        i = math.floor(x)
        f = x - i
        f = f * f * (3 - 2 * f)
        return self.v[i % 512] * (1 - f) + self.v[(i + 1) % 512] * f


def bez(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
                    a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def resample(pts, step):
    out = [pts[0]]
    acc = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        if L == 0:
            continue
        d = step - acc
        while d <= L:
            out.append((x0 + (x1 - x0) * d / L, y0 + (y1 - y0) * d / L))
            d += step
        acc = L - (d - step)
    if math.hypot(out[-1][0] - pts[-1][0], out[-1][1] - pts[-1][1]) > step * 0.3:
        out.append(pts[-1])
    return out


def d_poly(pts, close=True):
    return "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pts) + ("Z" if close else "")


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def mirror(pts):
    return [(-x, y) for x, y in pts]


class Pen:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.n = Noise(self.r)
        self.o = 0.0

    def ink(self, pts, w, color=INK, op=1.0, taper=0.25, wob=0.7, minw=0.15, step=2.5):
        """Brush stroke of uneven width: the hand-drawn line everything is built from."""
        p = resample(pts, step)
        if len(p) < 2:
            return ""
        self.o += 37.7
        L, R, n = [], [], len(p)
        for i, (x, y) in enumerate(p):
            a, b = p[max(0, i - 1)], p[min(n - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            l = math.hypot(dx, dy) or 1
            nx, ny = -dy / l, dx / l
            t = i / (n - 1)
            k = 1.0
            if taper > 0:
                k = min(1.0, (min(t, 1 - t) / taper) ** 0.7 + minw)
            ww = w * k * (1 + 0.28 * self.n(self.o + i * 0.21) + 0.12 * self.n(self.o + 90 + i * 0.9)) / 2
            off = wob * self.n(self.o + 200 + i * 0.13)
            L.append((x + nx * (ww + off), y + ny * (ww + off)))
            R.append((x - nx * (ww - off), y - ny * (ww - off)))
        return f'<path d="{d_poly(L + R[::-1])}" fill="{color}" fill-opacity="{op:.3f}"/>'

    def outline(self, pts, w, **kw):
        """Closed shape inked edge by edge, with corners slightly overshot."""
        out = []
        for a, b in zip(pts, pts[1:] + pts[:1]):
            l = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
            e = 2.0 / l
            out.append(self.ink([lerp(a, b, -e), lerp(a, b, 1 + e)], w, taper=0.06, minw=0.55, **kw))
        return "".join(out)

    def hatch(self, a, b, direction, length, n, w=1.3, op=0.8, color=INK):
        """Row of short tapering strokes starting on segment a-b."""
        out = []
        for i in range(n):
            p = lerp(a, b, (i + self.r.uniform(0.1, 0.9)) / n)
            l = length * self.r.uniform(0.45, 1.15)
            ang = direction + self.r.uniform(-0.16, 0.16)
            q = (p[0] + math.cos(ang) * l, p[1] + math.sin(ang) * l)
            out.append(self.ink([p, q], w * self.r.uniform(0.7, 1.3), color=color, op=op, taper=0.7, wob=0.3))
        return "".join(out)

    def crack(self, x, y, ang, length, w, color, op, depth=2):
        pts, out = [(x, y)], []
        steps = max(3, int(length / 7))
        for i in range(steps):
            ang += self.r.uniform(-0.55, 0.55)
            x += math.cos(ang) * 7
            y += math.sin(ang) * 7
            pts.append((x, y))
            if depth and self.r.random() < 0.22:
                out.append(self.crack(x, y, ang + self.r.choice((-1, 1)) * self.r.uniform(0.6, 1.1),
                                      length * self.r.uniform(0.3, 0.5), w * 0.65, color, op, depth - 1))
        out.append(self.ink(pts, w, color=color, op=op, taper=0.85, wob=0.5))
        return "".join(out)

    def burst(self, x, y, a0, a1, rmin, rmax, n, op, color="#b4d6de"):
        """Jagged frost growing out of a corner between two directions."""
        pts = [(x, y)]
        tips = []
        for i in range(2 * n + 1):
            t = i / (2 * n)
            a = a0 + (a1 - a0) * t + (self.r.uniform(-.05, .05) if 0 < i < 2 * n else 0)
            edge = 1 + .45 * abs(2 * t - 1) ** 2
            r = (rmin * self.r.uniform(.8, 1.2) if i % 2 else rmax * self.r.uniform(.6, 1.0)) * edge
            q = (x + math.cos(a) * r, y + math.sin(a) * r)
            pts.append(q)
            if i % 2 == 0:
                tips.append(q)
        out = [f'<path d="{d_poly(pts)}" fill="{color}" fill-opacity="{op}"/>']
        for q in tips:
            out.append(self.ink([lerp((x, y), q, .25), lerp((x, y), q, .88)], 1.5, color="#eaf6f8", op=op * .9, taper=.6, wob=.3))
        return "".join(out)

    def rime(self, a, b, normal, h, op, color="#b4d6de"):
        """Low jagged strip of frost along an edge."""
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(3, int(L / 9))
        pts = [a]
        for i in range(n + 1):
            p = lerp(a, b, min(1, max(0, (i + self.r.uniform(-.3, .3)) / n)))
            k = h * (self.r.uniform(.15, .4) if i % 2 else self.r.uniform(.45, 1.0))
            pts.append((p[0] + normal[0] * k, p[1] + normal[1] * k))
        return f'<path d="{d_poly(pts + [b])}" fill="{color}" fill-opacity="{op}"/>'

    def shard(self, x, y, ang, length, w):
        """Ice crystal: two flat facets, thick outline, one glint (see exported/base/base-3.png)."""
        c, s = math.cos(ang), math.sin(ang)
        T = lambda u, v: (x + c * u - s * v, y + s * u + c * v)
        tip, l, r, bl, br, m = T(length, w * .1), T(length * .68, -w / 2), T(length * .74, w / 2), T(0, -w * .42), T(0, w * .42), T(length * .62, w * .12)
        mb = T(0, w * .1)
        return (f'<path d="{d_poly([bl, l, tip, m, mb])}" fill="#b3d4da"/><path d="{d_poly([mb, m, tip, r, br])}" fill="#7fa5b0"/>'
                + self.ink([T(length * .18, -w * .22), T(length * .62, -w * .26)], w * .17, color="#f3fbfc", op=.95, taper=.5, wob=.2)
                + self.ink([mb, m, tip], 1.4, taper=.3, op=.7, wob=.2)
                + self.outline([bl, l, tip, r, br], 3.6, wob=.4))


# ---------------------------------------------------------------- ornaments
def stud(pen, x, y, r):
    """Round blue cabochon, as on the freezer's lid."""
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r + 1.9:.1f}" fill="{INK}"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="url(#stud)"/>'
            f'<ellipse cx="{x - r * .3:.1f}" cy="{y - r * .38:.1f}" rx="{r * .36:.1f}" ry="{r * .25:.1f}" '
            f'fill="#fff" fill-opacity=".95" transform="rotate(-35 {x - r * .3:.1f} {y - r * .38:.1f})"/>')


def claw(pen, x, y, side, s, tilt=0):
    top = bez((-17, 2), (-15, -11), (2, -11), (14, -14)) + bez((14, -14), (24, -17), (33, -25), (38, -36))[1:]
    bot = bez((38, -36), (39, -16), (29, 5), (12, 11)) + bez((12, 11), (-2, 16), (-18, 14), (-17, 2))[1:]
    g = [f'<g transform="translate({x:.1f} {y:.1f}) scale({side * s:.3f} {s:.3f}) rotate({tilt})">']
    g.append(f'<path d="{d_poly(top + bot[1:])}" fill="url(#claw)"/>')
    # light ridge on the upper side, scratches following the horn
    g.append(pen.ink(bez((-11, -2), (-4, -7), (12, -8), (24, -17)), 3.4, color="#f4f7f8", op=.9, taper=.6))
    for k in range(6):
        t = k / 5
        g.append(pen.ink(bez((-12 + 7 * t, 10 - 1.5 * t), (2 + 7 * t, 9 - 5 * t), (14 + 6 * t, 3 - 9 * t), (23 + 8 * t, -9 - 12 * t)),
                         1.2, color="#cfd5d9" if k % 2 else INK, op=.55 if k % 2 else .85, taper=.8, wob=.3))
    g.append(pen.ink(top, 4.6, taper=.05, minw=.6))
    g.append(pen.ink(bot, 5.0, taper=.05, minw=.5))
    g.append("</g>")
    return "".join(g)


def icicle(pen, x, y, w, h):
    lean = pen.r.uniform(-1.2, 1.2)
    l = bez((x - w / 2, y), (x - w * .34, y + h * .35), (x - w * .16 + lean, y + h * .7), (x + lean, y + h), 10)
    r = bez((x + lean, y + h), (x + w * .16 + lean, y + h * .7), (x + w * .34, y + h * .35), (x + w / 2, y), 10)
    return (f'<path d="{d_poly(l + r)}" fill="url(#ice)"/>'
            + pen.ink([lerp(l[1], r[-2], .3), (x - w * .05 + lean * .8, y + h * .72)], max(1, w * .16), color="#fff", op=.9, taper=.7, wob=.1)
            + pen.ink(l, 2.4, taper=.12, minw=.5, wob=.2) + pen.ink(r, 2.4, taper=.12, minw=.5, wob=.2))


def big_gem(pen, x, y, rx, ry):
    """Oval of ice glass, a small echo of the freezer's door."""
    g = [f'<ellipse cx="{x}" cy="{y}" rx="{rx + 6.6}" ry="{ry + 6}" fill="{INK}"/>',
         f'<ellipse cx="{x}" cy="{y}" rx="{rx + 3.8}" ry="{ry + 3.4}" fill="url(#rim)"/>',
         f'<ellipse cx="{x}" cy="{y}" rx="{rx + 1.6}" ry="{ry + 1.6}" fill="{INK}"/>',
         f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="url(#glass)"/>']
    a = [(x + rx * .76 * math.cos(t), y + ry * .70 * math.sin(t)) for t in [math.radians(d) for d in range(-165, -60, 6)]]
    g.append(pen.ink(a, 4.2, color="#fff", op=.95, taper=.5, wob=.2))
    b = [(x + rx * .74 * math.cos(t), y + ry * .66 * math.sin(t)) for t in [math.radians(d) for d in range(15, 75, 6)]]
    g.append(pen.ink(b, 2.2, color="#fff", op=.75, taper=.6, wob=.2))
    return "".join(g)


DEFS = f'''
<radialGradient id="stud" cx=".4" cy=".35" r=".75"><stop offset="0" stop-color="#a9d3da"/><stop offset=".5" stop-color="#5f9fb0"/><stop offset="1" stop-color="#234b5a"/></radialGradient>
<linearGradient id="claw" x1="0" y1="0" x2=".35" y2="1"><stop offset="0" stop-color="#aeb4ba"/><stop offset=".45" stop-color="#62686f"/><stop offset="1" stop-color="#1b1d22"/></linearGradient>
<linearGradient id="ice" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8fb5bf"/><stop offset="1" stop-color="#cfe6ea"/></linearGradient>
<linearGradient id="rim" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f2f4f5"/><stop offset="1" stop-color="#6d737a"/></linearGradient>
<linearGradient id="glass" x1="0" y1="0" x2="1" y2=".6"><stop offset="0" stop-color="#7c9fa9"/><stop offset=".3" stop-color="#9cc3cb"/><stop offset="1" stop-color="#add0d6"/></linearGradient>
'''


# ---------------------------------------------------------------- the panel
def geometry(cols, rows):
    gw, gh = cols * SLOT / 2, rows * SLOT / 2          # half sizes of the grid
    small = cols <= 2
    g = dict(gw=gw, gh=gh, small=small)
    g["win"], g["winb"] = gw + 12, gw + 8               # opening: shoulder / bottom
    g["wout"], g["woutb"] = gw + 28, gw + 23            # frame: shoulder / bottom
    g["ysh"] = -gh + 2                                  # shoulder line
    g["rise"] = 24 if small else 27
    g["ytin"] = -gh - g["rise"]                         # top of the arch
    g["yto"] = g["ytin"] - (20 if small else 22)        # top of the frame
    g["wt"] = g["wout"] - (40 if small else min(66, 34 + 10 * (cols - 1)))
    g["ybi"], g["ybo"] = gh + 9, gh + 25
    return g


def panel(cols, rows, seed=7):
    G = geometry(cols, rows)
    pen = Pen(seed + cols * 10 + rows)
    R = pen.r
    gw, gh = G["gw"], G["gh"]
    win, winb, wout, woutb, ysh = G["win"], G["winb"], G["wout"], G["woutb"], G["ysh"]
    ytin, yto, wt, ybi, ybo = G["ytin"], G["yto"], G["wt"], G["ybi"], G["ybo"]

    W = int(2 * (wout + 44))
    H = int(2 * (-yto + 20))
    W += W % 2
    H += H % 2

    A, B, C, D = (-woutb, ybo), (-wout, ysh), (-wt, yto), (wt, yto)
    E, F = (wout, ysh), (woutb, ybo)
    outer = [A, B, C, D, E, F]
    arcL = bez((-win, ysh), (-win + 3, ysh - G["rise"] * .95), (-win * .62, ytin), (0, ytin), 30)
    arc = arcL + mirror(arcL)[::-1][1:]
    rc = 13
    inner = (bez((-winb + rc, ybi), (-winb + 4, ybi), (-winb, ybi - 4), (-winb, ybi - rc), 8)
             + arc
             + bez((winb, ybi - rc), (winb, ybi - 4), (winb - 4, ybi), (winb - rc, ybi), 8))
    ring = d_poly(outer) + d_poly(inner)

    def facet(pts, fill):
        return f'<path d="{d_poly(pts)}" fill="{fill}"/>'

    iL, iR = (-winb, ybi), (winb, ybi)
    headL = [p for p in arcL]
    k = len(arcL) // 2
    cut = arcL[k]

    # ---- frame: five planes of the coffin, each with its own light
    f = []
    f.append(facet([A, B, (-win, ysh), iL], "#9a9c9d"))
    f.append(facet([F, E, (win, ysh), iR], "#777a7c"))
    f.append(facet([B, C, cut] + headL[:k][::-1], "#b2b4b4"))
    f.append(facet([E, D, mirror([cut])[0]] + mirror(headL[:k])[::-1], "#8d9092"))
    f.append(facet([C, D] + mirror(arcL[k:]) + arcL[k:][::-1], "#c0c2c1"))
    f.append(facet([A, iL, iR, F], "#6b6e71"))

    # marble: soft dark clouds, airbrushed edges
    shade = [f'<path d="{d_poly(outer)}" fill="none" stroke="#0b0c10" stroke-width="7" stroke-opacity=".55" filter="url(#b3)"/>',
             f'<path d="{d_poly(inner)}" fill="none" stroke="#0b0c10" stroke-width="4" stroke-opacity=".45" filter="url(#b2)"/>']
    per = [(A, B), (B, C), (C, D), (D, E), (E, F), (F, A)]
    for a, b in per:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        for _ in range(max(1, int(L / 60))):
            p = lerp(a, b, R.random())
            shade.append(f'<ellipse cx="{p[0] + R.uniform(-8, 8):.1f}" cy="{p[1] + R.uniform(-12, 12):.1f}" rx="{R.uniform(6, 14):.1f}" '
                         f'ry="{R.uniform(3, 7):.1f}" fill="#0c0d12" fill-opacity="{R.uniform(.2, .45):.2f}" filter="url(#b5)"/>')

    # veins and scratches
    det = []
    for a, b in per:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        base = math.atan2(b[1] - a[1], b[0] - a[0])
        for _ in range(max(2, int(L / 46))):
            p = lerp(a, b, R.random())
            det.append(pen.crack(p[0], p[1], base + math.pi / 2 + R.uniform(-1.1, 1.1), R.uniform(12, 24), 1.5, INK, .8))
    hl = []
    # long white glints along the sides, as on the freezer's body
    for s, op in ((-1, .95), (1, .5)):
        xo, xb = (win + wout) / 2, (winb + woutb) / 2
        y0, y1 = ysh + 12, ybo - 26
        hl.append(pen.ink([(s * (xo + 2), y0), (s * (xb + 2), y1)], 2.2, color="#e9ebeb", op=op * .75, taper=.35))
    hl.append(pen.ink([lerp(B, C, .16), lerp(B, C, .84)], 2.2, color="#eceeee", op=.75, taper=.4).replace("<path", '<path transform="translate(4 3.6)"'))
    hl.append(pen.ink([(-wt + 8, yto + 5), (wt * .35, yto + 5)], 2.2, color="#eceeee", op=.8, taper=.35))
    hl.append(pen.ink([(-winb + 22, ybi + 6), (winb * .25, ybi + 6)], 1.8, color="#e8edf0", op=.6, taper=.4))
    # hatching in the shadowed planes
    hat = [pen.hatch((E[0], E[1] + 8), (F[0], F[1] - 6), math.pi - .25, 8, int(gh / 6), op=.85),
           pen.hatch((A[0] + 6, ybo), (F[0] - 6, ybo), -math.pi / 2 + .12, 7, int(gw / 5), op=.85),
           pen.hatch(lerp(E, D, .08), lerp(E, D, .9), math.pi * .80, 8, 9, op=.8),
           pen.hatch((A[0], A[1] - 6), (lerp(A, B, .45)), -.2, 6, int(gh / 10), op=.75)]

    lines = [pen.ink([A, iL], 2.2, taper=.2), pen.ink([F, iR], 2.2, taper=.2),
             pen.ink([B, (-win, ysh)], 2.2, taper=.2), pen.ink([E, (win, ysh)], 2.2, taper=.2),
             pen.ink([C, cut], 2.0, taper=.3), pen.ink([D, mirror([cut])[0]], 2.0, taper=.3)]
    edge = [pen.outline(outer, 4.8, wob=.8),
            pen.ink(inner + [inner[0]], 3.8, taper=0, wob=.8),
            pen.ink([lerp(p, (0, 0), .012) for p in inner[6:-6]], 1.6, taper=.1, op=.8, wob=1.4)]

    # ---- the cold inside
    ins = [f'<path d="{d_poly(inner)}" fill="#14171f"/>',
           f'<ellipse cx="0" cy="{-gh * .15:.1f}" rx="{gw * 1.02:.1f}" ry="{gh * 1.0:.1f}" fill="#2b3140" fill-opacity=".85" filter="url(#b25)"/>']
    for _ in range(3 + cols * rows // 3):
        ins.append(pen.crack(R.uniform(-gw, gw), R.uniform(-gh, gh), R.uniform(0, 6.28), R.uniform(40, 90), 1.8, "#0a0c14", .75))
    ins.append(f'<path d="{d_poly(inner)}" fill="none" stroke="#05060a" stroke-width="30" stroke-opacity=".6" filter="url(#b8)"/>')
    ins.append(f'<path d="{d_poly(inner)}" fill="none" stroke="#8db4c0" stroke-width="9" stroke-opacity=".35" filter="url(#b5)"/>')
    frost = []
    big = 34 if G["small"] else 42
    for s, t in ((-1, 1), (1, 1), (-1, -1), (1, -1)):
        x, y = s * ((winb if t > 0 else win) + 2), (ybi + 2 if t > 0 else ysh - 8)
        a0, a1 = (math.pi if s > 0 else 0), (-math.pi / 2 if t > 0 else math.pi / 2)
        if s > 0:
            a1 = a1 if t < 0 else 3 * math.pi / 2
        frost.append(pen.burst(x, y, a0, a1, big * .5, big, 5, .34))
        frost.append(pen.burst(x, y, a0, a1, big * .28, big * .62, 4, .5, "#cfe5ea"))
    for s in (-1, 1):
        frost.append(pen.rime((s * (win + 1), ysh), (s * (winb + 1), ybi), (-s, 0), 11, .45))
    frost.append(pen.rime((-winb, ybi + 1), (winb, ybi + 1), (0, -1), 10, .5))

    ici = []
    n = cols + 4
    for i in range(n):
        t = (i + .5 + R.uniform(-.22, .22)) / n
        x = (t * 2 - 1) * win * .9
        y = min(arc, key=lambda p: abs(p[0] - x))[1]
        depth = (-gh + 2) - y                          # free room above the first row of slots
        ici.append(icicle(pen, x, y - 1, R.uniform(8, 12), max(8, min(depth, 28) * (R.uniform(.75, 1.0) if i % 2 else R.uniform(.4, .6)))))

    # ---- ornaments
    orn = []
    rows_claws = 2 if rows <= 3 else 3
    cs = .66 if G["small"] else .76
    for i in range(rows_claws):
        t = (i + .62) / (rows_claws + .35)
        p = lerp(B, A, t)
        for s in (-1, 1):
            orn.append(claw(pen, s * (abs(p[0]) + 2), p[1], s, cs * (1.06 - .07 * i), tilt=R.uniform(-5, 5)))
    # chain of studs following the head of the coffin
    path = []
    for p in resample([lerp(B, C, .0), C, (0, yto)], 2):
        q = min(arcL, key=lambda z: math.hypot(z[0] - p[0], z[1] - p[1]))
        path.append(lerp(p, q, .52))
    for _ in range(12):
        path = [path[0]] + [((a[0] + 2 * b[0] + c[0]) / 4, (a[1] + 2 * b[1] + c[1]) / 4) for a, b, c in zip(path, path[1:], path[2:])] + [path[-1]]
    dense = resample(path, 1)[10:]
    gem_rx = 17 if G["small"] else 20
    lim = [p for p in dense if abs(p[0]) > gem_rx + 13]
    cnt = max(3, round(len(lim) / 24))
    orn.append(pen.ink(lim, 2.2, taper=.02, minw=.8, op=.9))
    orn.append(pen.ink(mirror(lim), 2.2, taper=.02, minw=.8, op=.9))
    for i in range(cnt):
        p = lim[round((len(lim) - 1) * i / (cnt - 1))]
        for s in (1, -1):
            orn.append(stud(pen, s * p[0], p[1], 3.9))
    orn.append(big_gem(pen, 0, yto + 7, gem_rx, 11.5))
    nb = 3 if cols < 5 else 5
    for i in range(nb):
        orn.append(stud(pen, (i - (nb - 1) / 2) * 18, (ybi + ybo) / 2 + .5, 3.9))
    ice = []
    for s in (-1, 1):
        up = -math.pi / 2
        k = .66 if G["small"] else .76
        x0 = woutb + 1
        for dx, a, l, w in ((-13, -.10, 25, 13), (9, .62, 30, 13), (-2, .22, 46, 17)) if s < 0 else ((-16, .05, 20, 12), (8, .70, 24, 12), (-4, .30, 36, 15)):
            ice.append(pen.shard(s * (x0 + dx * k), ybo + 4, up + s * a, l * k, w * k))

    sil = d_poly(outer)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W * SS}" height="{H * SS}" viewBox="{-W / 2} {-H / 2} {W} {H}">
<defs>{DEFS}
<clipPath id="cin"><path d="{d_poly(inner)}"/></clipPath>
<clipPath id="cfr"><path clip-rule="evenodd" d="{ring}"/></clipPath>
{"".join(f'<filter id="b{b}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{b}"/></filter>' for b in (2, 3, 5, 8, 25))}
</defs>
<path d="{sil}" fill="{INK}" stroke="{INK}" stroke-width="8" stroke-linejoin="round"/>
<g clip-path="url(#cin)">{"".join(ins)}{"".join(frost)}{"".join(ici)}</g>
<g clip-path="url(#cfr)">{"".join(f)}{"".join(shade)}{"".join(det)}{"".join(hat)}{"".join(hl)}</g>
{"".join(lines)}{"".join(edge)}{"".join(orn)}{"".join(ice)}
</svg>'''
    return svg, W, H


# ---------------------------------------------------------------- output
def render(svg, w, h, out, rough=1.0):
    tmp = out + ".svg"
    open(tmp, "w", encoding="utf-8").write(svg)
    W, H = w * SS, h * SS
    # a displacement map gives every edge the dry, uneven look of ink on paper
    subprocess.check_call([
        "magick", "-background", "none", "RSVG:" + tmp,
        "(", "-size", f"{W}x{H}", "-seed", "11", "xc:gray50", "+noise", "Random", "-virtual-pixel", "tile",
        "-blur", "0x9", "-colorspace", "Gray", "-normalize", "-alpha", "off", ")",
        "-virtual-pixel", "transparent", "-define", f"compose:args={rough * SS}x{rough * SS}",
        "-compose", "displace", "-composite",
        "-filter", "Lanczos", "-resize", f"{w}x{h}!", "PNG32:" + out])
    os.remove(tmp)


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for g in sys.argv[2:] or GRIDS:
        c, r = map(int, g.split("x"))
        svg, w, h = panel(c, r)
        render(svg, w, h, os.path.join(out, f"ui_deepfreezer_{g}.png"))
        print(g, w, h)
