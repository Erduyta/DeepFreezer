"""Builds the freezer's container panels into anim/*.zip (anim.bin, build.bin, atlas-0.tex).

    python ui_sources/build_ui.py            # from the mod folder

coffin : ui_sources/coffin/ui_deepfreezer_*.png (drawn by coffin/draw_ui.py)
classic: the game's own chest frame, widened for grids the game has no panel for;
         the resulting PNGs are kept in ui_sources/classic for reference.

Stdlib only; needs ImageMagick (`magick`) on PATH.
"""
import os, struct, subprocess, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.dirname(HERE)
GAME_ANIM = os.path.join(MOD, "..", "..", "data", "anim")
TEX = 512
KTEX_HEADER = 0xFFFD4220           # DXT5, 2D, 10 mips: same as the game's panels

COFFIN = ["2x2", "2x3", "3x3", "3x4", "4x4", "5x4", "5x5"]
CLASSIC = ["2x3", "4x4", "5x4", "5x5"]   # the game already has 2x2, 3x3 and 3x4


# ---------------------------------------------------------------- pixels
def magick(*args, data=None):
    return subprocess.run(["magick", *args], input=data, stdout=subprocess.PIPE, check=True).stdout


def load(path):
    w, h = map(int, magick("identify", "-format", "%w %h", path).split())
    return w, h, bytearray(magick(path, "-depth", "8", "RGBA:-"))


def ink_box(w, h, px):
    rows = [y for y in range(h) if any(px[y * w * 4 + 3:(y + 1) * w * 4:4])]
    cols = [x for x in range(w) if any(px[x * 4 + 3::w * 4])]
    return cols[0], rows[0], cols[-1] + 1, rows[-1] + 1


def crop(w, h, px, x0, y0, x1, y1):
    return bytearray(b"".join(px[(y * w + x0) * 4:(y * w + x1) * 4] for y in range(y0, y1)))


def stretch(w, h, px, xs, ys):
    """Resample with piecewise-linear maps: xs / ys are lists of (dest, source) knots."""
    def table(knots, size):
        out, k = [], 0
        for d in range(knots[-1][0]):
            while d + .5 > knots[k + 1][0]:
                k += 1
            (d0, s0), (d1, s1) = knots[k], knots[k + 1]
            s = s0 + (d + .5 - d0) * (s1 - s0) / (d1 - d0) - .5
            i = max(0, min(size - 1, int(s // 1)))
            out.append((i, min(size - 1, i + 1), max(0.0, s - i)))
        return out
    tx, ty = table(xs, w), table(ys, h)
    out = bytearray()
    for a, b, fy in ty:
        ra, rb = px[a * w * 4:(a + 1) * w * 4], px[b * w * 4:(b + 1) * w * 4]
        row = ra if fy < .004 else bytearray(int(p + (q - p) * fy + .5) for p, q in zip(ra, rb))
        for i, j, fx in tx:
            if fx < .004:
                out += row[i * 4:i * 4 + 4]
            else:
                out += bytes(int(row[i * 4 + c] + (row[j * 4 + c] - row[i * 4 + c]) * fx + .5) for c in range(4))
    return len(tx), len(ty), out


# ---------------------------------------------------------------- KTEX
def dxt5(size, px):
    dds = magick("-size", f"{size}x{size}", "-depth", "8", "RGBA:-",
                 "-define", "dds:compression=dxt5", "-define", "dds:mipmaps=0",
                 "-define", "dds:cluster-fit=true", "-define", "dds:weight-by-alpha=false", "DDS:-", data=bytes(px))
    return dds[128:128 + max(1, (size + 3) // 4) ** 2 * 16]


def ktex(w, h, px):
    """px is premultiplied RGBA; the atlas is stored bottom row first, like every .tex."""
    canvas = bytearray(TEX * TEX * 4)
    for y in range(h):
        o = (TEX - 1 - y) * TEX * 4
        canvas[o:o + w * 4] = px[y * w * 4:(y + 1) * w * 4]
    size, mips = TEX, []
    while True:
        mips.append((size, dxt5(size, canvas)))
        if size == 1:
            break
        half, small = size // 2, bytearray((size // 2) ** 2 * 4)
        for y in range(half):
            a = canvas[2 * y * size * 4:(2 * y + 1) * size * 4]
            b = canvas[(2 * y + 1) * size * 4:(2 * y + 2) * size * 4]
            for c in range(4):
                small[y * half * 4 + c:(y + 1) * half * 4:4] = bytes(
                    (p + q + r + s + 2) // 4 for p, q, r, s in zip(a[c::8], a[c + 4::8], b[c::8], b[c + 4::8]))
        size, canvas = half, small
    assert len(mips) == 10
    out = b"KTEX" + struct.pack("<I", KTEX_HEADER)
    for s, d in mips:
        out += struct.pack("<3HI", s, s, max(1, (s + 3) // 4) * 16, len(d))
    return out + b"".join(d for _, d in mips)


# ---------------------------------------------------------------- BILD / ANIM
def khash(s):
    h = 0
    for c in s.lower():
        h = (ord(c) + (h << 6) + (h << 16) - h) & 0xFFFFFFFF
    return h


def string(s):
    return struct.pack("<I", len(s)) + s.encode()


def hashes(names):
    return struct.pack("<I", len(names)) + b"".join(struct.pack("<I", khash(n)) + string(n) for n in names)


def build_bin(name, w, h, cx, cy):
    """One symbol "frame" with one w x h quad centred on (cx, cy); y points down."""
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    u1, v0, v1 = w / TEX, 1.0, 1 - h / TEX
    quad = [(x0, y0, 0, v0), (x1, y0, u1, v0), (x0, y1, 0, v1), (x1, y0, u1, v0), (x1, y1, u1, v1), (x0, y1, 0, v1)]
    return (b"BILD" + struct.pack("<3I", 6, 1, 1) + string(name) + struct.pack("<I", 1) + string("atlas-0.tex")
            + struct.pack("<2I", khash("frame"), 1) + struct.pack("<2I4f2I", 0, 1, cx, cy, w, h, 0, len(quad))
            + struct.pack("<I", len(quad)) + b"".join(struct.pack("<6f", x, y, 0, u, v, 0) for x, y, u, v in quad)
            + hashes(["frame"]))


def native_scales():
    """The open / close bounce of the game's own panels, as (x, y) scales per frame."""
    a = zipfile.ZipFile(os.path.join(GAME_ANIM, "ui_chest_3x3.zip")).read("anim.bin")
    o, anims = 24, []
    for _ in range(struct.unpack("<5I", a[4:24])[4]):
        n, = struct.unpack("<I", a[o:o + 4])
        name = a[o + 4:o + 4 + n].decode()
        o += 4 + n + 1
        _, rate, count = struct.unpack("<IfI", a[o:o + 12])
        o += 12
        frames = []
        for _ in range(count):
            events, = struct.unpack("<I", a[o + 16:o + 20])
            o += 20 + 4 * events
            elements, = struct.unpack("<I", a[o:o + 4])
            o += 4
            frames.append(None)
            for _ in range(elements):
                m = struct.unpack("<3I7f", a[o:o + 40])
                frames[-1] = (m[3], m[6])
                o += 40
        anims.append((name, rate, frames))
    ex, ey = dict((n, f) for n, _, f in anims)["open"][-1]     # resting size becomes exactly 1:1
    return [(n, r, [f and (f[0] / ex, f[1] / ey) for f in fr]) for n, r, fr in anims]


def anim_bin(name, w, h, cx, cy, anims):
    frames = [f for _, _, fr in anims for f in fr]
    out = b"ANIM" + struct.pack("<5I", 4, sum(f is not None for f in frames), len(frames), 0, len(anims))
    for n, rate, fr in anims:
        out += string(n) + b"\xff" + struct.pack("<IfI", khash(name), rate, len(fr))
        for f in fr:
            if f is None:
                out += struct.pack("<4f2I", 0, 0, 0, 0, 0, 0)
            else:
                sx, sy = f
                out += struct.pack("<4f2I", cx * sx, cy * sy, w * sx, h * sy, 0, 1)
                out += struct.pack("<3I7f", khash("frame"), 0, khash("Layer 1"), sx, 0, 0, sy, 0, 0, -5)
    return out + hashes(["Layer 1", name, "frame"])


def pack(name, w, h, px, gx, gy, anims):
    """(gx, gy) is the pixel under the centre of the slot grid."""
    x0, y0, x1, y1 = ink_box(w, h, px)
    x0, y0, x1, y1 = max(0, x0 - 2), max(0, y0 - 2), min(w, x1 + 2), min(h, y1 + 2)
    cw, ch = x1 - x0, y1 - y0
    assert cw <= TEX and ch <= TEX, (name, cw, ch)
    cx, cy = (x0 + x1) / 2 - gx, (y0 + y1) / 2 - gy
    files = {"anim.bin": anim_bin(name, cw, ch, cx, cy, anims), "build.bin": build_bin(name, cw, ch, cx, cy),
             "atlas-0.tex": ktex(cw, ch, crop(w, h, px, x0, y0, x1, y1))}
    with zipfile.ZipFile(os.path.join(MOD, "anim", name + ".zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), d, zipfile.ZIP_DEFLATED)
    print(f"{name}: {cw}x{ch}, offset {cx:+.1f} {cy:+.1f}")


# ---------------------------------------------------------------- the classic frame
def native_panel(name):
    """Panel pixels (premultiplied) and the point its animation puts in the centre of the grid."""
    z = zipfile.ZipFile(os.path.join(GAME_ANIM, name + ".zip"))
    t, b = z.read("atlas-0.tex"), z.read("build.bin")
    h, = struct.unpack("<I", t[4:8])
    w, hh, _, size = struct.unpack("<3HI", t[8:18])
    off = 8 + 10 * ((h >> 13) & 31)
    dds = (b"DDS " + struct.pack("<7I", 124, 0x81007, hh, w, size, 0, 0) + b"\0" * 44 + struct.pack("<2I", 32, 4)
           + b"DXT5" + b"\0" * 20 + struct.pack("<5I", 0x1000, 0, 0, 0, 0) + t[off:off + size])
    px = bytearray(magick("DDS:-", "-flip", "-depth", "8", "RGBA:-", data=dds))
    o = 16
    n, = struct.unpack("<I", b[o:o + 4]); o += 4 + n + 4
    n, = struct.unpack("<I", b[o:o + 4]); o += 4 + n + 8
    _, _, cx, cy, fw, fh, _, _ = struct.unpack("<2I4f2I", b[o:o + 32])
    fw, fh = int(fw), int(fh)
    return fw, fh, crop(w, hh, px, 0, 0, fw, fh), fw / 2 - cx, fh / 2 - cy


def classic(grid):
    cols, rows = map(int, grid.split("x"))
    if grid == "2x3":
        w, h, px, gx, gy = native_panel("ui_icepack_2x3")
    else:
        # Corners and the two carved ornaments keep their size, only the plain bars grow.
        w, h, px, gx, gy = native_panel("ui_chester_shadow_3x4")
        dx, dy = (cols - 3) * 75, (rows - 4) * 75
        l0, l1 = BAR_L
        r0, r1 = BAR_R
        xs = [(0, 0), (l0, l0), (l1 + dx // 2, l1), (r0 + dx // 2, r0), (r1 + dx, r1), (w + dx, w)]
        ys = [(0, 0), (BAR_V[0], BAR_V[0]), (BAR_V[1] + dy, BAR_V[1]), (h + dy, h)]
        w, h, px = stretch(w, h, px, xs, ys)
        gx, gy = gx + dx / 2, gy + dy / 2
    return w, h, px, gx, gy


# plain parts of the bars in ui_chester_shadow_3x4, in pixels
BAR_L, BAR_R, BAR_V = (77, 99), (244, 271), (100, 310)


def main():
    anims = native_scales()
    for g in COFFIN:
        w, h, px = load(os.path.join(HERE, "coffin", f"ui_deepfreezer_{g}.png"))
        for c in range(3):                                     # premultiply
            px[c::4] = bytes((v * a + 127) // 255 for v, a in zip(px[c::4], px[3::4]))
        pack(f"ui_deepfreezer_coffin_{g}", w, h, px, w / 2, h / 2, anims)
    os.makedirs(os.path.join(HERE, "classic"), exist_ok=True)
    for g in CLASSIC:
        w, h, px, gx, gy = classic(g)
        straight = bytearray(px)
        for c in range(3):
            straight[c::4] = bytes(min(255, v * 255 // a) if a else 0 for v, a in zip(px[c::4], px[3::4]))
        magick("-size", f"{w}x{h}", "-depth", "8", "RGBA:-", "PNG32:" + os.path.join(HERE, "classic", f"ui_deepfreezer_{g}.png"), data=bytes(straight))
        pack(f"ui_deepfreezer_classic_{g}", w, h, px, gx, gy, anims)


if __name__ == "__main__":
    main()
