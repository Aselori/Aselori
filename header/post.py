"""Turn the rendered passes into printed frames. args: renders_dir out_dir [frame ...]

Writes out_dir/NNN.png at 960 x 600 and out_dir/timing.json (frame, milliseconds).
"""
import json
import math
import os
import sys
from multiprocessing import Pool

import numpy as np
import OpenEXR
from PIL import Image
from scipy import ndimage as nd

import ink
import layers as Lr

FPS = 12
W, H = 1920, 1200              # working size, halved at the end
LAST_RENDER = round((Lr.T_CAM1 if Lr.ORBIT else Lr.T_NUM[-1] + 0.05) * FPS)
T_END_MOVE = LAST_RENDER / FPS
T_HOLD = Lr.T_TEXT_END + 0.5   # the reading frame from here
HOLD_S = 11.5
FADE_S = 1.0
FISHEYE_END = float(os.environ.get('FISHEYE_END', 0.08 if Lr.ORBIT else 0.15))   # some of the lens stays
LIGHT = 1.9                    # the floor's rendered light at the centre of the pool
LAMP = (Lr.CHAIR[0] - 1.0, Lr.CHAIR[1] + 0.2)

_floor = None


def ease(a):
    a = min(1.0, max(0.0, a))
    return a * a * a * (a * (a * 6 - 15) + 10)


def passes(path):
    f = OpenEXR.File(path, separate_channels=True)
    P = {p.name().split('.')[-1]: p.channels for p in f.parts}
    g = lambda part, ch: P[part][f'ViewLayer.{part}.{ch}'].pixels
    comb = 0.2126 * g('Combined', 'R') + 0.7152 * g('Combined', 'G') + 0.0722 * g('Combined', 'B')
    pos = np.stack([g('Position', c) for c in 'XYZ'], 2)
    nrm = np.stack([g('Normal', c) for c in 'XYZ'], 2)
    return comb, pos, g('Object Index', 'X'), nrm, g('Depth', 'Z')


def up(a, order=1):
    k = (W / a.shape[1], H / a.shape[0]) + (1,) * (a.ndim - 2)
    return nd.zoom(a, k, order=order, grid_mode=True, mode='nearest')


def ink_lines(idx, nrm, depth):
    """Black outlines where objects meet and where the chair's surfaces turn."""
    e = np.zeros(idx.shape, bool)
    for ax in (0, 1):
        e |= np.abs(np.diff(idx, axis=ax, prepend=np.take(idx, [0], axis=ax))) > 0.5
    chair = idx > 2.5
    dn = sum(np.abs(np.gradient(nrm[..., c], axis=ax)) for c in range(3) for ax in (0, 1))
    ld = np.log(np.maximum(depth, 1e-3))
    dd = np.abs(np.gradient(ld, axis=0)) + np.abs(np.gradient(ld, axis=1))
    e |= chair & ((dn > 0.35) | (dd > 0.012))
    return nd.binary_dilation(e, iterations=1)


def fisheye(img, s):
    """Barrel distortion that keeps the corners: strong at the start, none at the end."""
    if s <= 1e-4:
        return img
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = (x - W / 2) / (W / 2), (y - H / 2) / (W / 2)
    corner = 1 + (H / W) ** 2
    q = (1 + s * (u * u + v * v)) / (1 + s * corner)
    return nd.map_coordinates(img, [v * q * W / 2 + H / 2, u * q * W / 2 + W / 2], order=1,
                              mode='nearest')


def frame(i):
    global _floor
    if _floor is None:
        _floor = ink.Floor()
    T = i / FPS if i <= LAST_RENDER + round((T_HOLD - T_END_MOVE) * FPS) else T_HOLD
    comb, pos, idx, nrm, depth = passes(f'{SRC}/{min(i, LAST_RENDER):03d}.exr')
    comb, pos, nrm, depth = up(comb), up(pos), up(nrm), up(depth)
    idx = up(idx, 0)
    floor = idx < 1.5
    col, row = Lr.to_px(pos[..., 0], pos[..., 1])
    alb = _floor.sample(np.where(floor, col, col[floor].mean() if floor.any() else 0),
                        np.where(floor, row, row[floor].mean() if floor.any() else 0), T)
    # The lamp's pool: bright between the chair and the writing, dim towards the wall.
    rr = np.hypot(pos[..., 0] - LAMP[0], pos[..., 1] - LAMP[1])
    pool = np.clip(1.12 - 0.035 * rr ** 2, 0.25, 1.1)
    # Early on the lamp dips a little at each number: tension, never a flash.
    dip = sum(0.06 * math.exp(-(T - t) * 9) for t in Lr.T_NUM[:8] if T >= t)
    light = comb / LIGHT * pool * (1 - dip)
    v = np.where(floor, alb * light / 0.8, np.clip(light * 1.6, 0, 1))
    if Lr.ORBIT:
        # The name, scratched light into the top of the seat boards.
        top = (idx > 11.5) & (idx < 15.5) & (nrm[..., 2] > 0.7)
        if top.any():
            sc, sr = np.where(top, col, col[top].mean()), np.where(top, row, row[top].mean())
            sv = _floor.sample(sc, sr, T, 'seat', 't_seat')
            # Cut solid dark into a chipped rim of bare wood, like the letters on the floor.
            rim = nd.grey_dilation(sv, size=(7, 7))
            v = np.where(top, v * (1 - rim) + 0.97 * rim, v)
            v = np.where(top, v * (1 - sv) + 0.02 * sv, v)
    g = ink.halftone(ink.tone(v))
    g = np.where(ink_lines(idx, nrm, depth), 0.0, g)
    move = ease((T - 2.2) / (T_END_MOVE - 2.2))
    g = fisheye(g, 0.42 - (0.42 - FISHEYE_END) * move)
    # Corners darken like the edge of a cell; softer once the camera is up.
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u, w_ = (x - W / 2) / (W / 2), (y - H / 2) / (H / 2)
    vig = np.clip(u * u * 0.55 + w_ * w_ * 0.75 - 0.35, 0, 1) * (0.75 - 0.5 * move)
    g = g * (1 - vig)
    g = ink.downsample(g)
    fade = min(1.0, T / 0.6)
    img = ink.colourize(g) * fade
    Image.fromarray((img * 255 + 0.5).astype('u1')).save(f'{OUT}/{i:03d}.png')
    return i


SRC, OUT = sys.argv[1], sys.argv[2]
if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    n_move = LAST_RENDER + round((T_HOLD - T_END_MOVE) * FPS)
    todo = [int(a) for a in sys.argv[3:]] or list(range(n_move + 1))
    with Pool(int(os.environ.get('PROCS', 4))) as p:
        for k in p.imap_unordered(frame, todo):
            print('post', k, flush=True)
    timing = [(k, round(1000 / FPS)) for k in range(n_move)] + [(n_move, round(HOLD_S * 1000))]
    json.dump({'frames': timing, 'fade_s': FADE_S}, open(f'{OUT}/timing.json', 'w'))
