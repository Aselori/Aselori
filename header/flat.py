"""Flat preview of the floor from straight above, in the final framing. args: T out.png"""
import sys

import numpy as np
from PIL import Image

import ink
import layers as Lr

T, out = float(sys.argv[1]), sys.argv[2]
W, H = 1920, 1200
f = ink.Floor()
y, x = np.mgrid[0:H, 0:W].astype(np.float32)
wx = Lr.CX + (x + 0.5 - W / 2) / W * Lr.FW
wy = Lr.CY - (y + 0.5 - H / 2) / W * Lr.FW
col, row = Lr.to_px(wx, wy)
v = f.sample(col, row, T)
# A stand-in for the lamp: a broad pool of light centred between the text and the chair.
r = np.hypot((x - W * 0.55) / W, (y - H * 0.5) / W)
light = np.clip(1.08 - 0.9 * r ** 2, 0, 1)
g = ink.halftone(ink.tone(v * light))
img = ink.colourize(ink.downsample(g))
Image.fromarray((img * 255 + .5).astype('u1')).save(out)
