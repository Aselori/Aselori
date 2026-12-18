"""Letters made the way the floor's other marks are made: scratched by hand, or cracked open.

Each function lays out one line of text in texture pixels and returns (mask, origin, edges):
the mask array, the texture (column, row) of its top left corner, and the texture columns where
each letter starts (plus the end), for the carving times.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

FONT_SCRATCH = '/usr/share/fonts/noto/NotoSans-ExtraCondensedThin.ttf'
FONT_SCRATCH_B = '/usr/share/fonts/noto/NotoSans-ExtraCondensedLight.ttf'
FONT_SCRATCH_M = '/usr/share/fonts/noto/NotoSans-ExtraCondensedMedium.ttf'


def _shear_rotate(im, sh, rot):
    im = im.transform(im.size, Image.Transform.AFFINE, (1, sh, -sh * im.size[1] / 2, 0, 1, 0),
                      Image.Resampling.BICUBIC)
    return im.rotate(rot, Image.Resampling.BICUBIC, expand=True)


def _noise(shape, sigma, r):
    n = nd.gaussian_filter(r.normal(0, 1, shape).astype(np.float32), sigma)
    return n / (n.std() + 1e-6)


def _warp(m, amp, sigma, r):
    yy, xx = np.mgrid[0:m.shape[0], 0:m.shape[1]].astype(np.float32)
    return nd.map_coordinates(m, [yy + _noise(m.shape, sigma, r) * amp,
                                  xx + _noise(m.shape, sigma, r) * amp], order=1)


def scratch_glyph(ch, font, r):
    """One letter gone over three or four times with a nail, like the count's digits."""
    s = font.size
    box = font.getbbox(ch)
    pad = int(0.2 * s) + 4
    im = Image.new('L', (box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad), 0)
    d = ImageDraw.Draw(im)
    for p in range(r.integers(3, 5)):
        d.text((pad - box[0] + r.normal(0, 0.018 * s), pad - box[1] + r.normal(0, 0.018 * s)), ch,
               255 if p < 2 else 150, font)
    im = _shear_rotate(im, r.uniform(0.08, 0.22), r.uniform(-5, 5))
    m = np.asarray(im, np.float32) / 255
    m = _warp(m, max(0.4, 0.007 * s), max(1.5, 0.037 * s), r)
    skips = nd.gaussian_filter(r.random(m.shape), max(1.0, 0.011 * s)) > 0.38
    return np.clip(m * 1.4, 0, 1) * skips


def crack_glyph(ch, font, r):
    """One letter as a fissure: a jagged, uneven split along the stroke, with short branches."""
    s = font.size
    box = font.getbbox(ch)
    pad = int(0.3 * s) + 6
    im = Image.new('L', (box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad - box[0], pad - box[1]), ch, 255, font)
    im = _shear_rotate(im, r.uniform(0.0, 0.12), r.uniform(-3, 3))
    m = np.asarray(im, np.float32) / 255
    # Jagged rather than wobbly: displacement with a short correlation length.
    m = _warp(m, max(0.6, 0.012 * s), 1.0, r)
    core = m > 0.35
    # Opens wider in places, as a crack does where it has worked loose.
    wide = nd.gaussian_filter(r.random(m.shape), max(2, 0.05 * s)) > 0.5
    stroke = core | (nd.binary_dilation(core) & wide)
    # Short branches off the stroke.
    out = Image.fromarray((stroke * 255).astype('u1'))
    d = ImageDraw.Draw(out)
    ys, xs = np.nonzero(core)
    for k in r.choice(len(ys), size=min(len(ys), int(r.integers(1, 4))), replace=False):
        a, ln = r.uniform(0, 2 * math.pi), r.uniform(0.08, 0.25) * s
        pts = [(xs[k], ys[k])]
        for _ in range(5):
            a += r.normal(0, 0.5)
            pts.append((pts[-1][0] + ln / 5 * math.cos(a), pts[-1][1] + ln / 5 * math.sin(a)))
        d.line(pts, 200, 1)
    m = np.asarray(out, np.float32) / 255
    # Chips along the edge.
    chips = nd.binary_dilation(core, iterations=2) & (r.random(m.shape) < 0.08)
    return np.maximum(m, chips * 0.8)


def mark_line(text, font_path, size_px, glyph_fn, seed, spacing=1.0):
    """A line of hand-made letters. size_px in texture pixels; origin at the left baseline."""
    r = np.random.default_rng(seed)
    font = ImageFont.truetype(font_path, round(size_px))
    ascent = font.getmetrics()[0]
    placed, edges = [], []
    x, drift = 0.0, 0.0
    for ch in text:
        edges.append(x)
        adv = font.getlength(ch) * spacing * r.uniform(0.96, 1.06)
        if ch != ' ':
            g = glyph_fn(ch, font, r)
            box = font.getbbox(ch)
            cx = x + (box[0] + box[2]) / 2
            cy = (box[1] + box[3]) / 2 - ascent + drift + r.normal(0, 0.02 * size_px)
            placed.append((cx, cy, g))
        x += adv
        drift += r.normal(0, 0.01 * size_px)
    edges.append(x)
    x0 = min(cx - g.shape[1] / 2 for cx, _, g in placed)
    y0 = min(cy - g.shape[0] / 2 for _, cy, g in placed)
    x1 = max(cx + g.shape[1] / 2 for cx, _, g in placed)
    y1 = max(cy + g.shape[0] / 2 for _, cy, g in placed)
    m = np.zeros((int(y1 - y0) + 2, int(x1 - x0) + 2), np.float32)
    for cx, cy, g in placed:
        r0, c0 = int(cy - g.shape[0] / 2 - y0), int(cx - g.shape[1] / 2 - x0)
        sl = (slice(r0, r0 + g.shape[0]), slice(c0, c0 + g.shape[1]))
        m[sl] = np.maximum(m[sl], g)
    return m, (x0, y0), np.array(edges, np.float32)


FONT_HAND = '/usr/share/fonts/noto/NotoSans-ExtraCondensedMedium.ttf'


def scratch_word(text, size_px, r, font_path=FONT_HAND, crazy=1.0, drag=0.0, slash=0.6):
    """A word or number scratched by someone on edge: the one hand for the count and the stack.

    Each letter is gouged over and over with a shaky hand, so its strokes double up; letters
    lean, turn, change size and jump off the line; now and then a slash goes through a letter or
    the hand drags a line under the word. Every stroke stays solid with a hard edge: grey would
    turn into screentone dots and read as broken. Returns the mask, the baseline's left end
    inside it (column, row), and each letter's start column plus the end.
    """
    font = ImageFont.truetype(font_path, round(size_px))
    s = size_px
    c = crazy
    ascent = font.getmetrics()[0]
    lw = max(2, round(0.075 * s))           # width of a slash, about a stroke
    placed, edges, x = [], [], 0.0
    for ch in text:
        edges.append(x)
        adv = font.getlength(ch) * r.uniform(0.94, 1.1)
        if ch != ' ':
            box = font.getbbox(ch)
            pad = int(0.3 * s) + 6
            im = Image.new('L', (box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad), 0)
            d = ImageDraw.Draw(im)
            for p in range(r.integers(3, 6)):
                d.text((pad - box[0] + r.normal(0, 0.022 * c * s),
                        pad - box[1] + r.normal(0, 0.022 * c * s)), ch, 255, font)
            if r.random() < 0.16 * c * slash:
                # A slash through the letter.
                a = r.uniform(-0.9, 0.9) + (math.pi / 2 if r.random() < 0.3 else 0)
                ln = r.uniform(0.5, 0.9) * s
                mx, my = im.size[0] / 2, im.size[1] / 2
                d.line((mx - ln / 2 * math.cos(a), my - ln / 2 * math.sin(a),
                        mx + ln / 2 * math.cos(a), my + ln / 2 * math.sin(a)), 255, lw)
            im = _shear_rotate(im, r.uniform(0.05, 0.3), r.normal(0, 7 * c))
            sc = r.uniform(1 - 0.12 * c, 1 + 0.16 * c)
            im = im.resize((max(1, round(im.size[0] * sc)), max(1, round(im.size[1] * sc))),
                           Image.Resampling.BICUBIC)
            g = np.asarray(im, np.float32) / 255
            cx = x + (box[0] + box[2]) / 2
            cy = (box[1] + box[3]) / 2 - ascent + r.normal(0, 0.05 * c * s)
            placed.append((cx, cy, g))
        x += adv
    edges.append(x)
    x0 = min(cx - g.shape[1] / 2 for cx, _, g in placed) - 0.1 * s
    y0 = min(cy - g.shape[0] / 2 for _, cy, g in placed) - 0.3 * s
    x1 = max(cx + g.shape[1] / 2 for cx, _, g in placed) + 0.3 * s
    y1 = max(cy + g.shape[0] / 2 for _, cy, g in placed) + 0.45 * s
    m = np.zeros((int(y1 - y0) + 2, int(x1 - x0) + 2), np.float32)
    for cx, cy, g in placed:
        r0, c0 = int(cy - g.shape[0] / 2 - y0), int(cx - g.shape[1] / 2 - x0)
        sl = (slice(r0, r0 + g.shape[0]), slice(c0, c0 + g.shape[1]))
        m[sl] = np.maximum(m[sl], g)
    im = Image.fromarray((m * 255).astype('u1'))
    d = ImageDraw.Draw(im)
    bx, by = -x0, -y0
    # Where the hand slipped: a stray stroke or two, sometimes a line dragged under the word.
    # (Through the letters at a steep angle, never under them: under the line it reads as an
    # underline.)
    for _ in range(int(r.random() < 0.5 * c)):
        sx, sy = r.uniform(0.1, 0.9) * im.size[0], by - r.uniform(0.25, 0.6) * s
        a = r.uniform(0.6, 1.2) * r.choice([-1, 1])
        ln = r.uniform(0.3, 0.55) * s
        d.line((sx, sy, sx + ln * math.cos(a), sy + ln * math.sin(a)), 255, max(1, lw - 1))
    if r.random() < 0.35 * c * drag:
        for _ in range(r.integers(1, 3)):
            yy = by + r.uniform(0.14, 0.24) * s
            d.line((bx + r.uniform(-0.1, 0.1) * s, yy + r.normal(0, 0.03 * s),
                    bx + x + r.uniform(-0.1, 0.25) * s, yy + r.normal(0, 0.05 * s)), 255, lw)
    rot = r.normal(0, 4 * c)
    im = im.rotate(rot, Image.Resampling.BICUBIC, center=(bx + x / 2, by))
    m = np.asarray(im, np.float32) / 255
    m = _warp(m, max(0.5, 0.01 * c * s), max(1.5, 0.04 * s), r)
    return np.clip((m - 0.3) * 3.5, 0, 1), (bx, by), np.array(edges, np.float32)


FONT_SKETCH = '/usr/share/fonts/noto/NotoSans-ExtraCondensedLight.ttf'


def sketch_number(text, size_px, r):
    """The count, in the earlier sketchy style: tall condensed digits, each gone over three or
    four times with thin offset lines, leaning and turning on its own, packed tight. Every
    pass is full strength so the lines stay solid."""
    font = ImageFont.truetype(FONT_SKETCH, round(size_px))
    s = size_px
    digits = []
    for ch in text:
        box = font.getbbox(ch)
        pad = int(0.15 * s) + 4
        im = Image.new('L', (box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad), 0)
        d = ImageDraw.Draw(im)
        for _ in range(r.integers(3, 5)):
            d.text((pad - box[0] + r.normal(0, 0.03 * s), pad - box[1] + r.normal(0, 0.03 * s)),
                   ch, 255, font)
        im = _shear_rotate(im, r.uniform(0.08, 0.26), r.uniform(-9, 9))
        digits.append(np.asarray(im, np.float32) / 255)
    hh = max(g.shape[0] for g in digits) + int(0.15 * s)
    m = np.zeros((hh, sum(g.shape[1] for g in digits) + 4), np.float32)
    xo = 0
    for g in digits:
        yo = int(min(max((hh - g.shape[0]) / 2 + r.normal(0, 0.03 * s), 0), hh - g.shape[0]))
        m[yo:yo + g.shape[0], xo:xo + g.shape[1]] = np.maximum(m[yo:yo + g.shape[0], xo:xo + g.shape[1]], g)
        xo += int(g.shape[1] * r.uniform(0.5, 0.58))
    m = m[:, :xo + digits[-1].shape[1] // 3 + 4]
    im = Image.fromarray((m * 255).astype('u1'))
    d = ImageDraw.Draw(im)
    # A slip of the nail through the digits.
    if r.random() < 0.6:
        sx, sy = r.uniform(0.1, 0.7) * im.size[0], r.uniform(0.3, 0.7) * im.size[1]
        a = r.uniform(-0.5, 0.5)
        ln = r.uniform(0.3, 0.6) * s
        d.line((sx, sy, sx + ln * math.cos(a), sy + ln * math.sin(a)), 255, max(1, round(0.04 * s)))
    im = im.rotate(r.uniform(-8, 8), Image.Resampling.BICUBIC, expand=True)
    m = np.asarray(im, np.float32) / 255
    m = _warp(m, max(0.5, 0.007 * s), max(1.5, 0.037 * s), r)
    return np.clip((m - 0.3) * 3.5, 0, 1)


def tile_crack(i, j, ts, ppm, r, side=None):
    """One crack inside tile (i, j): from a point on an edge (side 0..3 = left, right, bottom,
    top, or random) to another edge or into the tile, jagged, sometimes with a short branch.
    Returns world-space polylines; the caller draws them."""
    x0, y0 = i * ts, j * ts
    ins = 0.012
    def edge_point(k, u):
        return [(x0 + ins, y0 + u * ts), (x0 + ts - ins, y0 + u * ts),
                (x0 + u * ts, y0 + ins), (x0 + u * ts, y0 + ts - ins)][k]
    k0 = int(r.integers(0, 4)) if side is None else side
    a = edge_point(k0, r.uniform(0.15, 0.85))
    if r.random() < 0.7:
        k1 = int(r.choice([k for k in range(4) if k != k0]))
        b = edge_point(k1, r.uniform(0.1, 0.9))
    else:
        b = (x0 + r.uniform(0.25, 0.75) * ts, y0 + r.uniform(0.25, 0.75) * ts)
    n = int(r.integers(5, 10))
    dx, dy = b[0] - a[0], b[1] - a[1]
    L_ = math.hypot(dx, dy) + 1e-6
    px, py = -dy / L_, dx / L_
    off, pts = 0.0, []
    n *= 3                                    # fine zig-zag on top of the coarse turns
    for q in range(n + 1):
        u = q / n
        if q % 3 == 0:
            off = off * 0.5 + r.normal(0, 0.018 * ts / 0.7) * (0 < q < n)
        fine = r.normal(0, 0.004 * ts / 0.7) * (0 < q < n)
        pts.append((a[0] + dx * u + px * (off + fine), a[1] + dy * u + py * (off + fine)))
    lines = [pts]
    if r.random() < 0.35:
        q = int(r.integers(1, n))
        bx, by = pts[q]
        ang = math.atan2(dy, dx) + r.choice([-1, 1]) * r.uniform(0.6, 1.3)
        ln = r.uniform(0.08, 0.22) * ts / 0.7
        bp = [(bx, by)]
        for _ in range(3):
            ang += r.normal(0, 0.3)
            bp.append((bp[-1][0] + ln / 3 * math.cos(ang), bp[-1][1] + ln / 3 * math.sin(ang)))
        lines.append(bp)
    return lines


def tile_chip(i, j, ts, r):
    """A small piece chipped off a tile's corner or edge, as a world-space polygon."""
    x0, y0 = i * ts, j * ts
    if r.random() < 0.6:
        cx, cy = x0 + ts * r.integers(0, 2), y0 + ts * r.integers(0, 2)
    else:
        e = r.integers(0, 4)
        u = r.uniform(0.15, 0.85) * ts
        cx, cy = [(x0, y0 + u), (x0 + ts, y0 + u), (x0 + u, y0), (x0 + u, y0 + ts)][e]
    rad = r.uniform(0.012, 0.045) * ts / 0.7
    k = int(r.integers(4, 7))
    return [(cx + rad * r.uniform(0.4, 1.2) * math.cos(2 * math.pi * q / k + r.normal(0, 0.3)),
             cy + rad * r.uniform(0.4, 1.2) * math.sin(2 * math.pi * q / k + r.normal(0, 0.3)))
            for q in range(k)]


def spalls(line, ts, r):
    """Flakes of glaze broken out along a crack: small polygons sitting on the line."""
    out = []
    for q in range(1, len(line) - 1):
        if r.random() < 0.12:
            cx, cy = line[q]
            rad = r.uniform(0.006, 0.02) * ts / 0.7
            k = int(r.integers(4, 7))
            out.append([(cx + rad * r.uniform(0.4, 1.3) * math.cos(2 * math.pi * t / k),
                         cy + rad * r.uniform(0.4, 1.3) * math.sin(2 * math.pi * t / k))
                        for t in range(k)])
    return out
