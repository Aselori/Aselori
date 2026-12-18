"""Floor layers in world space: grime, cracks, the count and the stack.

Everything printed on the floor lives here, as maps over the floor plane, so the camera move
only has to look them up. Run with the Blender venv's Python; writes work/layers.npz.

World: metres, floor at z=0, chair on the white tile whose centre is CHAIR. Tile (i, j) covers
[i*TS, (i+1)*TS] x [j*TS, (j+1)*TS] and is white when i+j is even.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

TS = 0.7                       # tile size
L = 6.6                        # texture covers [-L, L] in x and y
PPM = 350                      # texture pixels per metre
N = round(2 * L * PPM)
CHAIR = (0.35, 0.35)

# Final framing: 830 CSS px wide, 1.6:1, straight down. The frame is placed so tile joints
# fall between text lines: a vertical joint at u = 34 and a horizontal one at v = JA.
FW, FH = 5.6, 3.5
CSS = 830 / FW                 # CSS px per metre in the final frame
TC = TS * CSS                  # a tile, in CSS px
JA = 52                        # top of the tile row that holds the title
CX = -5 * TS + (415 - 34) / CSS
CY = 3 * TS + (JA - FH * CSS / 2) / CSS

# The count, from 1000 down by seven, and when each number is scratched.
COUNT = 22
T_COUNT0 = 0.7
GAPS = [0.58 - 0.45 * (k / (COUNT - 1)) ** 0.8 for k in range(COUNT)]
T_NUM = [T_COUNT0 + sum(GAPS[:k]) for k in range(COUNT)]

# After the count, the same hand carves the stack into the free tiles: the title slowly, then
# each line faster, like the count. (start, duration) for each, in reading order.
T_TEXT0 = T_NUM[-1] + 0.6
T_TITLE = (T_TEXT0, 0.9)
T_TAG = (T_TITLE[0] + T_TITLE[1] + 0.2, 0.6)
T_LINES = []
_t = T_TAG[0] + T_TAG[1] + 0.12
for _k in range(9):            # eight stack lines and the footer
    _d = 0.42 - 0.22 * _k / 8
    T_LINES.append((_t, _d))
    _t += _d + 0.06
T_TEXT_END = _t

# "Orbit" layout: the camera stays on the chair. It starts close and tilted, circles the chair
# about twice while it rises, and ends straight above it. Each number is scratched where the
# camera is passing, facing it, so the count rings the chair; then each category is carved in
# the tile the camera is passing; last, the name is carved into the seat.
ORBIT = __import__('os').environ.get('LAYOUT') == 'orbit'
if ORBIT:
    FW, FH = 3.6, 3.6 / 1.6
    CSS = 830 / FW
    TC = TS * CSS
    CX, CY = CHAIR
    COUNT = 10
    GAPS = [0.85 - 0.45 * (k / (COUNT - 1)) ** 0.9 for k in range(COUNT)]
    T_NUM = [T_COUNT0 + sum(GAPS[:k]) for k in range(COUNT)]
    # Categories in the order the camera passes their tiles (clockwise from the south).
    CATS = [((0, -1), 'Frontend', ['React, Next.js', 'Astro, Three.js']),
            ((-1, -1), 'Data & cloud', ['PostgreSQL, SQLite', 'Cloudflare, Vercel']),
            ((-1, 0), 'Testing', ['Unit, database', 'concurrency', 'end-to-end']),
            ((-1, 1), 'Systems', ['API design', 'data modeling', 'state machines']),
            ((0, 1), 'Reliability', ['Idempotency', 'outbox', 'webhooks']),
            ((1, 1), 'Security', ['Row-level security', 'roles, 2FA']),
            ((1, 0), 'Backend', ['TypeScript, Node.js', 'Python, FastAPI']),
            ((1, -1), 'Learning', ['AWS, Docker', 'networking'])]
    SIDES = [((-2, 0), ['Full-stack', 'developer,', 'moving into', 'backend & cloud']),
             ((2, 0), ['Monterrey, MX', 'open to', 'internships'])]
    T_CAT0 = T_NUM[-1] + 0.55
    T_CATS = [(T_CAT0 + 0.62 * k, 0.52) for k in range(8)]
    T_SIDE = [(T_CATS[-1][0] + 0.6 + 0.45 * k, 0.4) for k in range(2)]
    T_NAME = (T_SIDE[-1][0] + 0.55, 1.0)
    T_CAM1 = T_NUM[-1] + 0.8        # the camera is still from here; the words go in after
    T_TEXT_END = T_NAME[0] + T_NAME[1]
    PHI_NUM0, PHI_STEP = -90.0, -30.0       # camera azimuth (degrees) at each number
    H_END = 4.3


def _smooth_interp(T, ts, vs):
    """Piecewise smoothstep through keys."""
    if T <= ts[0]:
        return vs[0]
    for a, b, va, vb in zip(ts, ts[1:], vs, vs[1:]):
        if T <= b:
            u = (T - a) / (b - a)
            u = u * u * (3 - 2 * u)
            return va + (vb - va) * u
    return vs[-1]


def cam_path(T):
    """Orbit camera at time T: azimuth (deg), horizontal distance, height (m), image-up angle
    (deg), extra roll (rad), field of view (deg)."""
    # Azimuth: most of the turn in the opening, then home; still once the count ends.
    from scipy.interpolate import PchipInterpolator
    phi = float(PchipInterpolator([0.0, 3.0, T_CAM1], [-250, -330, -390])(min(max(T, 0), T_CAM1)))
    d = _smooth_interp(T, [0, 2.4, 4.6, T_CAM1], [0.55, 0.95, 0.75, 0.0])
    h = _smooth_interp(T, [0, 2.4, 4.6, T_CAM1], [1.15, 1.3, 2.2, H_END])
    # Last, it rises and narrows straight above the chair, so the chair shrinks back.
    fov = _smooth_interp(T, [0, 2.4, 4.6, T_CAM1],
                         [100, 95, 82, math.degrees(2 * math.atan(FW / 2 / H_END))])
    # Image up: towards the chair while counting, then north, so the words end upright.
    w = _smooth_interp(T, [3.2, T_CAM1 - 0.4], [0.0, 1.0])
    up = (1 - w) * (phi + 180) + w * -270
    roll = 0.2 * math.sin(T * 1.3) * max(0.0, 1 - T / 4.0)
    return phi, d, h, up, roll, fov


# One number per tile around the chair, clockwise from behind it, then the two side tiles.
NUM_TILES = [(0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1), (2, 0), (-2, 0)]


def near_offsets(i, j):
    """Where a tile's number and its text block sit, relative to the tile centre (metres)."""
    # Words stay centred in their tile so no line crosses a joint and flips colour.
    if abs(i) == 2:                           # far left and right: number above the words
        return (0.0, 0.26), (0.0, -0.07)
    if j == 0:                                # beside the chair: words clear of its arms
        return (0.0, 0.26), (0.06 * i, -0.07)
    if i == 0:                                # in front and behind: number next to the chair
        return (0.0, -0.25 * j), (0.0, 0.05 * j)
    return (-0.24 * i, -0.27 * j), (0.0, 0.05 * j)   # corners: number at the inner corner


def number_angle(k):
    """Three numbers at each corner of the chair, clockwise from the front right."""
    return -45 - 90 * (k // 3) + 20 * (1 - k % 3)

FONT_MONO = '/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf'
FONT_MONO_B = '/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Bold.ttf'
FONT_TITLE = '/usr/share/fonts/noto/NotoSerifDisplay-Black.ttf'
FONT_NUM = '/usr/share/fonts/noto/NotoSans-ExtraCondensedThin.ttf'

STACK = [
    ('Systems', 'API design, data modeling, state machines'),
    ('Reliability', 'Idempotency, outbox, webhooks'),
    ('Security', 'Row-level security, roles, 2FA'),
    ('Testing', 'Unit, database, concurrency, end-to-end'),
    ('Backend', 'TypeScript, Node.js, Python, FastAPI'),
    ('Data & cloud', 'PostgreSQL, SQLite, Cloudflare, Vercel'),
    ('Frontend', 'React, Next.js, Astro, Three.js'),
    ('Learning', 'AWS, Docker, networking'),
]

# (1, 0) is left out: the chair overhangs it when seen from above.
COUNT_TILES = [(0, 1), (0, -1), (1, 1), (1, -1), (-1, -1), (2, 0), (2, -1), (2, 1), (0, 2),
               (1, 2), (-2, -1), (2, 2), (0, -2), (1, -2), (-1, -2), (-3, -1), (2, -2), (-2, -2),
               (0, 3), (1, 3), (-4, -1), (-1, 3)]

# Layout where every word sits inside one tile, like the numbers (variants.py tiles).
TILES = __import__('os').environ.get('LAYOUT') == 'tiles'
if TILES:
    # One word per tile, in the same hand as the count (variants.py hand). The count takes the
    # three free tiles beside the chair, then runs out to the edges of the frame.
    WORDS = [
        ['TypeScript', 'Node.js', 'Python', 'FastAPI', 'PostgreSQL', None, 'SQLite'],
        ['React', 'Next.js', 'Astro', 'Three.js'],
        ['APIs', 'Testing', 'Security', 'Cloudflare', 'Vercel', None, 'Docker'],
    ]
    WORD_TILES = [(i, j, w) for j, row in zip((1, 0, -1), WORDS)
                  for i, w in zip(range(-5, 2), row) if w]
    _taken = {(i, j) for i, j, _ in WORD_TILES} | {(i, 2) for i in range(-5, 2)} | {(0, 0), (1, 0)}
    _free = [(i, j) for i in range(-6, 3) for j in range(-2, 4) if (i, j) not in _taken]
    _r = np.random.default_rng(3)
    _first = [(0, 1), (-1, 0), (0, -1)]
    COUNT_TILES = _first + sorted((t for t in _free if t not in _first),
                                  key=lambda t: math.hypot(t[0], t[1]) + _r.uniform(0, 0.8))

# Cracks: in the orbit layout the camera is close and the floor texture is magnified about 1.5x,
# so hairlines need more width and fewer, straighter branches to stay crisp and deep.
CRACK_WOBBLE, CRACK_BRANCH, CRACK_W = 0.07, 0.0016, (2, 1)
if __import__('os').environ.get('LAYOUT') == 'orbit':
    CRACK_WOBBLE, CRACK_BRANCH, CRACK_W = 0.045, 0.0009, (3, 2)

rng = np.random.default_rng(7)


def to_px(x, y):
    """World metres to texture (column, row)."""
    return (x + L) * PPM - 0.5, (L - y) * PPM - 0.5


def css_to_px(u, v):
    """Final-frame CSS px to texture (column, row)."""
    return to_px(CX + (u - 415) / CSS, CY - (v - FH * CSS / 2) / CSS)


def fbm(scale_m, octaves=5, gain=0.55, seed=0):
    """Fractal value noise in [0, 1] with features about scale_m metres wide."""
    r = np.random.default_rng(seed)
    out = np.zeros((N, N), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        cells = max(4, round(2 * L / (scale_m / 2 ** o)))
        if cells > N // 3:
            break
        g = r.random((cells + 3, cells + 3)).astype(np.float32)
        z = nd.zoom(g, N / cells, order=3, prefilter=False)[:N, :N]
        out += amp * z
        total += amp
        amp *= gain
    out /= total
    lo, hi = np.percentile(out[::8, ::8], [1, 99])
    return np.clip((out - lo) / (hi - lo), 0, 1)


def grid():
    c = np.arange(N, dtype=np.float32)
    x = -L + (c + 0.5) / PPM
    y = L - (c + 0.5) / PPM
    return x[None, :], y[:, None]


def base_floor():
    """Checkerboard albedo with grime, before any mark. Returns (albedo, clean)."""
    x, y = grid()
    ix, iy = np.floor(x / TS), np.floor(y / TS)
    white = ((ix + iy) % 2 == 0)
    clean = np.where(white, 0.93, 0.05).astype(np.float32)

    big = fbm(1.6, seed=1)
    mid = fbm(0.35, seed=2)
    fine = fbm(0.06, octaves=3, seed=3)
    grain = rng.random((N, N), dtype=np.float32)

    # How far into a tile: 0 at the joint, 0.5 at the centre. Grime gathers at the edges.
    fx, fy = x / TS - ix, y / TS - iy
    edge = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy))
    rim = np.clip(1 - edge / 0.18, 0, 1)

    # Scrubbed lighter where the stack is written, so the words keep their contrast.
    u, v = 415 + (x - CX) * CSS, FH * CSS / 2 - (y - CY) * CSS
    block = np.clip(np.minimum((620 - u) / 60, (u - 20) / 30), 0, 1) * \
        np.clip(np.minimum((JA + 3 * TC + 40 - v) / 40, (v - JA + 10) / 30), 0, 1)
    if ORBIT:
        block = 0
    dirt = 0.62 * big + 0.18 * mid + 0.10 * fine + 0.30 * rim ** 2 - 0.30 * block
    alb = clean.copy()

    # White tiles: dark stains with dry-brush boundaries, and a halftone wash around them.
    stain = dirt + 0.10 * (grain - 0.5)
    w_tone = np.clip((stain - 0.60) / 0.12, 0, 1)
    w_ink = (stain > 0.78) & (grain < 0.55 + 0.5 * (stain - 0.78))
    w = 0.93 - 0.40 * w_tone
    w = np.where(w_ink, 0.08, w)

    # Black tiles: pale mould in clouds, made of speckle, denser at the core.
    mould = 0.6 * fbm(0.9, seed=4) + 0.3 * mid + 0.1 * fine + 0.15 * rim
    b_frost = np.clip((mould - 0.56) / 0.16, 0, 1)
    b_dot = grain < 0.85 * b_frost ** 1.4
    b = np.where(b_dot, 0.88, 0.05 + 0.30 * b_frost * (grain < 0.5))

    alb = np.where(white, w, b).astype(np.float32)

    # Spray: sparse specks of the opposite tone everywhere.
    spray = rng.random((N, N), dtype=np.float32)
    specks = nd.binary_dilation(spray < 0.0016, iterations=1) & (rng.random((N, N)) < 0.6)
    alb = np.where(specks, 1 - clean * 0.95, alb)

    # Joints: a thin dark line with chipped corners.
    joint = edge * TS * PPM < (1.6 + 1.6 * (fine > 0.72))
    alb = np.where(joint, 0.03, alb)
    clean = np.where(joint, 0.03, clean)

    # Distance from the room's centre, for the wall's grime.
    r = np.hypot(x - CHAIR[0], y - CHAIR[1])
    wall_dirt = np.clip((r - 4.2) / 2.0, 0, 1)
    alb = alb * (1 - 0.6 * wall_dirt * (big > 0.45))
    return alb.astype(np.float32), clean.astype(np.float32), white


def crack_path(x0, y0, length, angle):
    """A hairline: a jittery walk that keeps its general direction, with short branches."""
    pts, branches = [], []
    step = 0.6 / PPM
    a = angle
    x, y = x0, y0
    n = int(length / step)
    for k in range(n):
        a += rng.normal(0, CRACK_WOBBLE) + (angle - a) * 0.02
        if rng.random() < 0.004:
            a += rng.choice([-1, 1]) * rng.uniform(0.4, 0.9)
        x += step * math.cos(a)
        y += step * math.sin(a)
        pts.append((x, y, k / n))
        if rng.random() < CRACK_BRANCH and length > 0.25:
            branches.append((x, y, k / n, a + rng.choice([-1, 1]) * rng.uniform(0.5, 1.1)))
    return pts, branches


def stamp_crack(tmap, x0, y0, length, angle, t0, dur, depth=0):
    pts, branches = crack_path(x0, y0, length, angle)
    if not pts:
        return
    p = np.array(pts, np.float32)
    c, r = to_px(p[:, 0], p[:, 1])
    t = (t0 + dur * p[:, 2]).astype(np.float32)
    width = CRACK_W[min(depth, 1)]   # main cracks wider than their branches
    for dc, dr in [(0, 0), (1, 0), (0, 1), (1, 1)][:width]:
        ci = np.clip(np.round(c).astype(int) + dc, 0, N - 1)
        ri = np.clip(np.round(r).astype(int) + dr, 0, N - 1)
        np.minimum.at(tmap, (ri, ci), t)
    if depth < 2:
        for bx, by, s, ba in branches:
            stamp_crack(tmap, bx, by, length * rng.uniform(0.2, 0.45), ba,
                        t0 + dur * s, dur * 0.5, depth + 1)


def text_mask(draw_fn):
    im = Image.new('L', (N, N), 0)
    draw_fn(ImageDraw.Draw(im))
    return np.asarray(im, np.float32) / 255


def hatch(shape, angle, spacing, width, seed):
    """Parallel scratches, broken up, for filling scratched numbers."""
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float32)
    d = xx * math.cos(angle) + yy * math.sin(angle)
    wob = nd.gaussian_filter(r.normal(0, 1, shape).astype(np.float32), 6) * 8
    ph = (d + wob) % spacing
    lines = (ph < width).astype(np.float32)
    breaks = nd.gaussian_filter(r.random(shape).astype(np.float32), 3) > 0.47
    return lines * breaks


def numbers():
    """Each number scratched into a tile near the chair: id map plus scratch mask."""
    ids = np.zeros((N, N), np.int16)
    mask = np.zeros((N, N), np.float32)
    tiles = []
    # Outwards from the chair, through the tiles the stack leaves free: right of the chair,
    # the row under the stack, and the edges of the frame.
    for i, j in COUNT_TILES:
        tx, ty = (i + 0.5) * TS, (j + 0.5) * TS
        if TILES:
            pass
        elif j == -1 and i < 0:
            ty -= 0.14 * TS        # clear of the footer line at the top of that row
        if not TILES and i == 0 and j > 0:
            tx += 0.08 * TS        # clear of the line ends on the left
        tiles.append((0, tx, ty))
    if TILES:
        import marks
        for k in range(COUNT):
            _, tx, ty = tiles[k]
            g, (bx, by), _e = marks.scratch_word(str(1000 - 7 * k), TS * PPM * rng.uniform(0.52, 0.6), rng)
            c, r = to_px(tx + rng.uniform(-0.05, 0.05) * TS, ty + rng.uniform(-0.05, 0.05) * TS)
            # Centre the number's ink in the tile.
            ys, xs = np.nonzero(g > 0.3)
            r0, c0 = int(r - (ys.min() + ys.max()) / 2), int(c - (xs.min() + xs.max()) / 2)
            sl = (slice(r0, r0 + g.shape[0]), slice(c0, c0 + g.shape[1]))
            mask[sl] = np.maximum(mask[sl], g)
            ids[sl][g > 0.25] = k + 1
        return ids, mask, tiles[:COUNT]
    for k in range(COUNT):
        _, tx, ty = tiles[k]
        label = str(1000 - 7 * k)
        size = int(TS * PPM * rng.uniform(0.50, 0.60))
        f = ImageFont.truetype(FONT_NUM, size)
        # Digit by digit, each with its own lean, gone over three or four times with a nail.
        digits = []
        for ch in label:
            box = f.getbbox(ch)
            pad = 18
            im = Image.new('L', (box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad), 0)
            d = ImageDraw.Draw(im)
            for p in range(rng.integers(3, 5)):
                d.text((pad - box[0] + rng.normal(0, 2.4), pad - box[1] + rng.normal(0, 2.4)), ch,
                       255 if p < 2 else 150, f)
            sh = rng.uniform(0.08, 0.26)
            im = im.transform(im.size, Image.Transform.AFFINE, (1, sh, -sh * im.size[1] / 2, 0, 1, 0),
                              Image.Resampling.BICUBIC)
            im = im.rotate(rng.uniform(-9, 9), Image.Resampling.BICUBIC, expand=True)
            digits.append(np.asarray(im, np.float32) / 255)
        hh = max(g.shape[0] for g in digits) + 20
        m = np.zeros((hh, sum(g.shape[1] for g in digits)), np.float32)
        xo = 0
        for g in digits:
            yo = int((hh - g.shape[0]) / 2 + rng.normal(0, 4))
            yo = min(max(yo, 0), hh - g.shape[0])
            m[yo:yo + g.shape[0], xo:xo + g.shape[1]] = np.maximum(m[yo:yo + g.shape[0], xo:xo + g.shape[1]], g)
            xo += int(g.shape[1] * rng.uniform(0.58, 0.70))
        m = m[:, :xo + digits[-1].shape[1] // 3 + 10]
        # A couple of stray scratches where the hand slipped.
        im = Image.fromarray((m * 255).astype('u1'))
        d = ImageDraw.Draw(im)
        for _ in range(rng.integers(1, 3)):
            x0, y0 = rng.uniform(0, im.size[0]), rng.uniform(0.6, 1.0) * im.size[1]
            d.line((x0, y0, x0 + rng.uniform(30, 90), y0 + rng.uniform(-14, 14)), 200, 2)
        im = im.rotate(rng.uniform(-10, 10), Image.Resampling.BICUBIC, expand=True)
        m = np.asarray(im, np.float32) / 255
        sh = m.shape
        dy = nd.gaussian_filter(rng.normal(0, 1, sh), 5) * 16
        dx = nd.gaussian_filter(rng.normal(0, 1, sh), 5) * 16
        yy, xx = np.mgrid[0:sh[0], 0:sh[1]]
        m = nd.map_coordinates(m, [yy + dy, xx + dx], order=1)
        skips = nd.gaussian_filter(rng.random(sh), 1.5) > 0.38
        glyph = np.clip(m * 1.4, 0, 1) * skips
        c, r = to_px(tx + rng.uniform(-0.06, 0.06) * TS, ty + rng.uniform(-0.06, 0.06) * TS)
        r0, c0 = int(r - m.shape[0] / 2), int(c - m.shape[1] / 2)
        sl = (slice(r0, r0 + m.shape[0]), slice(c0, c0 + m.shape[1]))
        mask[sl] = np.maximum(mask[sl], glyph)
        ids[sl][glyph > 0.25] = k + 1
    return ids, mask, tiles[:COUNT]


def carve_times(tmap, edges, r_base, size_px, t0, dur, seed):
    """When each pixel of a line is carved: letter by letter, each scratched left to right.

    edges: texture columns where each letter's advance starts, plus the end of the last one.
    """
    r = np.random.default_rng(seed)
    n = len(edges) - 1
    pad = 10
    ra, rb = int(r_base - 1.2 * size_px), int(r_base + 0.5 * size_px)
    ca, cb = int(edges[0]) - pad, int(edges[-1]) + pad
    cols = np.arange(ca, cb, dtype=np.float32)
    idx = np.clip(np.searchsorted(edges, cols, side='right') - 1, 0, n - 1)
    frac = np.clip((cols - edges[idx]) / (edges[idx + 1] - edges[idx]), 0, 1)
    # An uneven hand: some letters take longer.
    pace = r.uniform(0.6, 1.5, n)
    starts = np.concatenate([[0], np.cumsum(pace)]) / pace.sum()
    tc = t0 + dur * (starts[idx] + (starts[idx + 1] - starts[idx]) * frac)
    # A ragged front inside each letter, so it reads as strokes going in, not a wipe.
    noise = nd.gaussian_filter(r.random((rb - ra, cb - ca)).astype(np.float32), 2.5)
    noise = (noise - noise.mean()) / (noise.std() + 1e-6)
    t = tc[None, :] + noise * 0.35 * dur / n
    tmap[ra:rb, ca:cb] = np.minimum(tmap[ra:rb, ca:cb], t)


def stack_text():
    """The stack, in final-frame CSS px, carved into the floor.

    Returns the masks (small, title), their carving times, and where each line ends."""
    k = 1 / CSS * PPM          # texture px per CSS px
    mono = lambda s: ImageFont.truetype(FONT_MONO, round(s * k))
    bold = lambda s: ImageFont.truetype(FONT_MONO_B, round(s * k))
    title_f = ImageFont.truetype(FONT_TITLE, round(70 * k))
    t_small = np.full((N, N), np.inf, np.float32)
    t_title = np.full((N, N), np.inf, np.float32)
    ends = []

    # Four lines to a tile row, so no line straddles a horizontal joint.
    line = lambda row, n: JA + row * TC + 22 + 25.6 * n

    def put(d, tmap, u, v, s, font, size, t0, dur, seed):
        c, r = css_to_px(u, v)
        d.text((c, r), s, 255, font, anchor='ls')
        edges = np.array([c + font.getlength(s[:j]) for j in range(len(s) + 1)], np.float32)
        carve_times(tmap, edges, r, size * k, t0, dur, seed)
        ends.append((edges[-1], r, t0 + dur))

    def small(d):
        put(d, t_small, 44, line(0, 3), 'Full-stack developer moving into backend and cloud',
            mono(15), 15, *T_TAG, 1)
        rows = STACK + [('Monterrey, MX  ·  Open to internships', None)]
        for n, (key, val) in enumerate(rows):
            t0, dur = T_LINES[n]
            v = line(1 + n // 4, n % 4) if val else line(3, 0)
            if val is None:
                put(d, t_small, 44, v, key, bold(15), 15, t0, dur, 10 + n)
                continue
            put(d, t_small, 44, v, key, bold(15), 15, t0, 0.3 * dur, 10 + n)
            put(d, t_small, 170, v, val, bold(15), 15, t0 + 0.3 * dur, 0.7 * dur, 30 + n)

    def title(d):
        put(d, t_title, 38, line(0, 2) - 4, 'aselori', title_f, 70, *T_TITLE, 2)

    sm, ti = text_mask(small), text_mask(title)
    return sm, ti, t_small, t_title, ends


def paste(dst, tmap, g, c, r, t0, dur, seed, edges=None, bx=0):
    """Put a mark centred (by its ink) at texture (c, r), with its carving times."""
    ys, xs = np.nonzero(g > 0.3)
    r0, c0 = int(r - (ys.min() + ys.max()) / 2), int(c - (xs.min() + xs.max()) / 2)
    sl = (slice(r0, r0 + g.shape[0]), slice(c0, c0 + g.shape[1]))
    dst[sl] = np.maximum(dst[sl], g)
    if tmap is None:
        return sl
    rr = np.random.default_rng(seed)
    cols = np.arange(g.shape[1], dtype=np.float32)
    if edges is None:
        frac = cols / g.shape[1]
    else:
        n = len(edges) - 1
        idx = np.clip(np.searchsorted(edges + bx, cols, side='right') - 1, 0, n - 1)
        pace = rr.uniform(0.6, 1.5, n)
        st = np.concatenate([[0], np.cumsum(pace)]) / pace.sum()
        e = edges + bx
        f = np.clip((cols - e[idx]) / (e[idx + 1] - e[idx]), 0, 1)
        frac = st[idx] + (st[idx + 1] - st[idx]) * f
    noise = nd.gaussian_filter(rr.random(g.shape).astype(np.float32), 2.5)
    noise = (noise - noise.mean()) / (noise.std() + 1e-6)
    t = t0 + dur * frac[None, :] + noise * 0.04 * dur
    tmap[sl] = np.where(g > 0.02, np.minimum(tmap[sl], t), tmap[sl])
    return sl


def orbit_marks():
    """The count around the chair, the categories in the tiles around it, the name on the seat."""
    import marks
    ids = np.zeros((N, N), np.int16)
    nmask = np.zeros((N, N), np.float32)
    small = np.zeros((N, N), np.float32)
    t_small = np.full((N, N), np.inf, np.float32)
    seat = np.zeros((N, N), np.float32)
    t_seat = np.full((N, N), np.inf, np.float32)
    starts = []
    for k in range(COUNT):
        i, j = NUM_TILES[k]
        (nx, ny), _ = near_offsets(i, j)
        x, y = (i + 0.5) * TS + nx, (j + 0.5) * TS + ny
        g = marks.sketch_number(str(1000 - 7 * k), 0.15 * PPM, rng)
        c, r = to_px(x, y)
        sl = paste(nmask, None, g, c, r, 0, 0, 0)
        ids[sl][g > 0.25] = k + 1
        starts.append((x, y, rng.uniform(0, 2 * math.pi)))

    def block(lines, cx_, cy_, t0, dur, seed, head=True, width=0.58):
        """Heading and item lines centred at world (cx_, cy_), carved line by line."""
        sizes = [0.125 if (head and q == 0) else 0.1 for q in range(len(lines))]
        step = 0.12
        y = cy_ + step * (len(lines) - 1) / 2
        per = dur / len(lines)
        for q, (txt, sz) in enumerate(zip(lines, sizes)):
            rr = np.random.default_rng(seed + q)
            cz = 0.5 if (head and q == 0) else 0.3       # small lines stay steadier
            g, (bx, by), edges = marks.scratch_word(txt, sz * PPM, rr, crazy=cz)
            ys, xs = np.nonzero(g > 0.3)
            span = (xs.max() - xs.min()) / (width * PPM)
            if span > 1:
                g, (bx, by), edges = marks.scratch_word(txt, sz * PPM / span, np.random.default_rng(seed + q),
                                                        crazy=cz)
            c, r = to_px(cx_, y - step * q)
            paste(small, t_small, g, c, r, t0 + per * q, per, seed + q, edges, bx)

    for n, ((i, j), head, items) in enumerate(CATS):
        _, (ox, oy) = near_offsets(i, j)
        cxx, cyy = (i + 0.5) * TS + ox, (j + 0.5) * TS + oy
        block([head] + items, cxx, cyy, *T_CATS[n], 40 + 7 * n, width=0.5 if j == 0 else 0.58)
    for n, ((i, j), lines) in enumerate(SIDES):
        _, (ox, oy) = near_offsets(i, j)
        block(lines, (i + 0.5) * TS + ox, (j + 0.5) * TS + oy, *T_SIDE[n], 120 + 7 * n)
    # Cut deeper than the floor's scratches, along the second seat board from the front.
    # Gouged deeper than the floor's marks and gone over more, inside one seat board.
    g, (bx, _), edges = marks.scratch_word('aselori', 0.2 * PPM, np.random.default_rng(5),
                                           crazy=1.0)
    ys, xs = np.nonzero(g > 0.3)
    span = (xs.max() - xs.min()) / (0.46 * PPM)
    if span > 1:
        g, (bx, _), edges = marks.scratch_word('aselori', 0.2 * PPM / span,
                                               np.random.default_rng(5), crazy=1.0)
    g = np.clip(nd.grey_dilation(g, size=(2, 2)), 0, 1)
    c, r = to_px(CHAIR[0], CHAIR[1] - 0.015)
    paste(seat, t_seat, g, c, r, *T_NAME, 9, edges, bx)
    return ids, nmask, small, t_small, seat, t_seat, starts


def build_orbit():
    alb, clean, white = base_floor()
    cracks = np.full((N, N), np.inf, np.float32)
    ids, nmask, small, t_small, seat, t_seat, starts = orbit_marks()
    # Cracks live inside single tiles, as in a real tiled floor: edge to edge, jagged, stopping
    # at the joints, with chips off corners and edges. Old ones are there from the start; with
    # each number its tile cracks from the edge nearest the chair.
    import marks
    cr = np.random.default_rng(21)
    chip = np.zeros((N, N), np.float32)
    t_chip = np.full((N, N), np.inf, np.float32)

    def flake(poly, t0):
        pts = [to_px(*p) for p in poly]
        xs_, ys_ = [p[0] for p in pts], [p[1] for p in pts]
        ca, ra = int(min(xs_)) - 2, int(min(ys_)) - 2
        im = Image.new('L', (int(max(xs_)) - ca + 3, int(max(ys_)) - ra + 3), 0)
        ImageDraw.Draw(im).polygon([(x - ca, y - ra) for x, y in pts], 255)
        m = np.asarray(im) > 127
        sl = (slice(ra, ra + im.size[1]), slice(ca, ca + im.size[0]))
        chip[sl][m] = 1
        tc = t_chip[sl]
        tc[m] = np.minimum(tc[m], t0)
        rim = Image.new('L', im.size, 0)
        ImageDraw.Draw(rim).line([(x - ca, y - ra) for x, y in pts + pts[:1]], 255, 1)
        tm = cracks[sl]
        rm = np.asarray(rim) > 127
        tm[rm] = np.minimum(tm[rm], t0)

    def draw(lines, t0, dur, width=2):
        for fp in marks.spalls(lines[0], TS, cr):
            flake(fp, t0 + dur * 0.5)
        segs = [(a, b, q / max(1, len(ln) - 1)) for ln in lines for q, (a, b) in enumerate(zip(ln, ln[1:]))]
        xs = [p[0] for ln in lines for p in ln]
        ys = [p[1] for ln in lines for p in ln]
        c0, r0 = to_px(min(xs), max(ys))
        c1, r1 = to_px(max(xs), min(ys))
        c0, r0 = int(c0) - 4, int(r0) - 4
        w, h = int(c1) - c0 + 8, int(r1) - r0 + 8
        for (pa, pb, u) in segs:
            im = Image.new('L', (w, h), 0)
            ca, ra = to_px(*pa)
            cb, rb = to_px(*pb)
            # Widest where it starts, thinning to a hairline.
            ww = max(1, round(width * (1 - 0.6 * u)))
            ImageDraw.Draw(im).line((ca - c0, ra - r0, cb - c0, rb - r0), 255, ww)
            m = np.asarray(im) > 127
            sl = (slice(r0, r0 + h), slice(c0, c0 + w))
            tm = cracks[sl]
            tm[m] = np.minimum(tm[m], t0 + dur * u)

    for i in range(-9, 9):
        for j in range(-9, 9):
            if (i, j) == (0, 0):
                continue
            for _ in range(int(cr.random() < 0.4) + int(cr.random() < 0.12)):
                lines = marks.tile_crack(i, j, TS, PPM, cr)
                draw(lines[:1], -1, 0.01, 3)
                if len(lines) > 1:
                    draw(lines[1:], -1, 0.01, 1)
            for _ in range(int(cr.integers(0, 3) * (cr.random() < 0.5))):
                flake(marks.tile_chip(i, j, TS, cr), -1)
    for k in range(COUNT):
        i, j = NUM_TILES[k]
        sides = ([0] if i > 0 else [1] if i < 0 else []) + ([2] if j > 0 else [3] if j < 0 else [])
        for q in range(2):
            lines = marks.tile_crack(i, j, TS, PPM, cr, side=int(cr.choice(sides)))
            draw(lines[:1], T_NUM[k] + 0.1 * q, 0.45, 3)
            if len(lines) > 1:
                draw(lines[1:], T_NUM[k] + 0.3, 0.3, 1)
    # Grime gathers along every crack: a soft dirty band, grown with the crack.
    has = np.isfinite(cracks).astype(np.float32)
    chalo = np.clip(nd.gaussian_filter(has, 11.0) * 9.0, 0, 0.8) ** 1.3
    t_chalo = nd.grey_erosion(cracks, size=(41, 41))
    # The written tiles were wiped before the hand went in: grime lighter, never gone.
    for (i, j) in [c[0] for c in CATS] + [c[0] for c in SIDES]:
        c0, r1 = to_px(i * TS, j * TS)
        c1, r0 = to_px((i + 1) * TS, (j + 1) * TS)
        sl = (slice(int(r0), int(r1) + 1), slice(int(c0), int(c1) + 1))
        alb[sl] = alb[sl] + 0.35 * (clean[sl] - alb[sl])
    import ink
    halo = ink.RIM * nd.grey_dilation(small, size=(7, 7))
    t_halo = nd.grey_erosion(t_small, size=(7, 7))
    h = lambda a: a.astype(np.float16)
    z = np.zeros((N, N), np.float16)
    np.savez('work/layers-orbit.npz', alb=h(alb), clean=h(clean), cracks=h(cracks), ids=ids,
             nmask=h(nmask), small=h(small), t_small=h(t_small), halo=h(halo), t_halo=h(t_halo),
             title=z, t_title=z, rim=z, t_rim=z, seat=h(seat), t_seat=h(t_seat),
             chip=h(chip), t_chip=h(t_chip), chalo=h(chalo), t_chalo=h(t_chalo),
             t_num=np.array(T_NUM, np.float32))


def build():
    if ORBIT:
        return build_orbit()
    alb, clean, white = base_floor()
    cracks = np.full((N, N), np.inf, np.float32)
    # Old cracks, there from the start.
    for _ in range(46):
        x0, y0 = rng.uniform(-L + .5, L - .5, 2)
        stamp_crack(cracks, x0, y0, rng.uniform(0.3, 1.6), rng.uniform(0, 2 * math.pi), -1, 0.01)
    ids, nmask, tiles = numbers()
    # Each number opens a new crack from its tile's edge.
    for k, (_, tx, ty) in enumerate(tiles):
        a = rng.uniform(0, 2 * math.pi)
        x0, y0 = tx + 0.5 * TS * math.cos(a), ty + 0.5 * TS * math.sin(a)
        stamp_crack(cracks, x0, y0, rng.uniform(0.5, 1.3), a + rng.uniform(-.8, .8), T_NUM[k],
                    0.45 + 0.2 * rng.random())
    small, title, t_small, t_title, ends = stack_text()
    # The floor answers the carving too: a hairline runs on from the end of some lines.
    for n, (c, r, t) in enumerate(ends):
        if n in (0, 8, 12, 17, 18):   # ends with free floor to their right
            x0, y0 = (c + 0.5) / PPM - L + 0.03, L - (r + 0.5) / PPM + 0.02
            stamp_crack(cracks, x0, y0, rng.uniform(0.3, 0.6), rng.uniform(-0.15, 0.35), t, 0.5)
    # The chipped rim around each letter shows the clean tile, so text reads over grime. It
    # chips away as the letter goes in.
    halo = nd.grey_dilation(small, size=(7, 7))
    t_halo = nd.grey_erosion(t_small, size=(7, 7))
    rim = nd.grey_dilation(title, size=(9, 9))
    t_rim = nd.grey_erosion(t_title, size=(9, 9))
    Path('work').mkdir(exist_ok=True)
    h = lambda a: a.astype(np.float16)
    np.savez(__import__('os').environ.get('OUT', 'work/layers.npz'), alb=h(alb), clean=h(clean), cracks=h(cracks), ids=ids,
             nmask=h(nmask), small=h(small), title=h(title), t_small=h(t_small),
             t_title=h(t_title), halo=h(halo), t_halo=h(t_halo), rim=h(rim), t_rim=h(t_rim),
             t_num=np.array(T_NUM, np.float32))


if __name__ == '__main__':
    build()
    print('count', [round(t, 2) for t in T_NUM], 'title', T_TITLE, 'text end', round(T_TEXT_END, 2))
