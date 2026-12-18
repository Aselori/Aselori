"""Compose the floor at time T and give any frame the print look."""
import os

import numpy as np
from scipy import ndimage as nd

import layers as Lr


RIM = 0.85                     # strength of the worn rim of clean tile around every mark


class Floor:
    def __init__(self, path=None):
        path = path or os.environ.get('LAYERS', 'work/layers.npz')
        z = np.load(path)
        # Kept in float16; each slice is widened when it is used.
        self.z = {k: z[k] for k in z.files}
        self.t_num = self.z['t_num']

    def value(self, sl, T):
        """Albedo of the floor in texture slice sl at time T."""
        g = lambda k: self.z[k][sl].astype(np.float32)
        alb, clean = g('alb'), g('clean')
        inv = 1 - clean
        v = alb.copy()
        crack = (g('cracks') <= T).astype(np.float32)
        if Lr.ORBIT:
            white = clean > 0.5
            # Dirt along the cracks (darker on white, dusty on black), then chips showing the
            # grey body, then the crack itself: dark on white tiles, faint grey on black.
            ch = g('chalo') * (g('t_chalo') <= T)
            # (The lamp lifts the floor about 1.4x and tone() prints anything over 0.8 as paper,
            # so the dirt has to sit well below the tile's albedo to show as dots.)
            v = v * (1 - ch) + np.where(white, 0.28, np.minimum(v + 0.12, 1)) * ch
            cp = g('chip') * (g('t_chip') <= T)
            v = v * (1 - cp) + np.where(white, 0.5, 0.3) * cp
            v = v * (1 - crack) + np.where(white, 0.06, 0.36) * crack
        else:
            v = v * (1 - crack) + inv * crack
        # The count stays on the floor.
        ids = self.z['ids'][sl].astype(np.int32)
        shown = np.concatenate([[False], self.t_num <= T])[ids]
        m = g('nmask') * shown
        # A worn rim of clean tile, so a scratch on a mouldy tile still reads.
        h = RIM * nd.grey_dilation(m, size=(7, 7))
        v = v * (1 - h) + clean * h
        v = v * (1 - m) + inv * m
        # The stack, carved letter by letter: the title shows the tile's own grime inverted,
        # the small text inverts the clean tile, each on a chipped rim of clean tile.
        rim = g('rim') * (g('t_rim') <= T)
        t = g('title') * (g('t_title') <= T)
        v = v * (1 - rim) + clean * rim
        v = v * (1 - t) + (1 - alb) * t
        h = g('halo') * (g('t_halo') <= T)
        s = g('small') * (g('t_small') <= T)
        v = v * (1 - h) + clean * h
        v = v * (1 - s) + inv * s
        return v

    def sample(self, col, row, T, layer=None, tlayer=None):
        """Floor albedo at texture coordinates (float arrays of any shape)."""
        n = Lr.N
        c0, c1 = int(max(0, np.floor(col.min()) - 2)), int(min(n, np.ceil(col.max()) + 3))
        r0, r1 = int(max(0, np.floor(row.min()) - 2)), int(min(n, np.ceil(row.max()) + 3))
        if c1 <= c0 or r1 <= r0:
            return np.zeros(col.shape, np.float32)
        sl = (slice(r0, r1), slice(c0, c1))
        if layer:
            tex = self.z[layer][sl].astype(np.float32) * (self.z[tlayer][sl].astype(np.float32) <= T)
        else:
            tex = self.value(sl, T)
        # Texels per output pixel: blur first when the texture is minified, to avoid shimmer.
        gy, gx = np.gradient(col)
        m = float(np.median(np.hypot(gx, gy)))
        if m > 1.3:
            tex = nd.gaussian_filter(tex, 0.45 * m)
        return nd.map_coordinates(tex, [row - r0, col - c0], order=1, mode='nearest')


def halftone(v, period=9.0, angle=0.785, soft=3.0):
    """Screentone: dots grow with darkness. v in [0, 1], returns [0, 1]."""
    h, w = v.shape
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u = (x * np.cos(angle) + y * np.sin(angle)) * 2 * np.pi / period
    q = (-x * np.sin(angle) + y * np.cos(angle)) * 2 * np.pi / period
    d = (np.cos(u) + np.cos(q)) / 4 + 0.5
    return np.clip((v - d) * soft * 2 + 0.5, 0, 1)


def tone(v, lo=0.16, hi=0.80):
    """Push towards ink and paper, keeping a band of midtones for the dots."""
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def downsample(a, k=2):
    h, w = a.shape[0] // k * k, a.shape[1] // k * k
    a = a[:h, :w]
    return a.reshape(h // k, k, w // k, k, *a.shape[2:]).mean((1, 3))


PAPER = np.array([0.945, 0.937, 0.912], np.float32)
INK = np.array([0.035, 0.035, 0.040], np.float32)


def colourize(g):
    return INK + (PAPER - INK) * g[..., None]
