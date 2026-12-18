"""Encode the loop and the deliverables. args: frames_dir

Writes out/loop.webp, out/read.png and out/filmstrip.png. Env: NAME (output name, default
loop; also writes out/NAME-still.webp, the reading frame for reduced motion), CROP=x0,y0,x1,y1
(crop every frame first, for the phone version), WIDTH, Q, KEYS, FPS_OUT.
"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

src = sys.argv[1]
t = json.load(open(f'{src}/timing.json'))
frames = [(f'{src}/{k:03d}.png', ms) for k, ms in t['frames']]
# Motion at a lower rate than rendered, to fit GitHub's size budget: pick the nearest frames.
FPS_OUT = float(os.environ.get('FPS_OUT', 12))
motion, hold_f = frames[:-1], frames[-1]
n_out = round(len(motion) / 12 * FPS_OUT)
frames = [(motion[min(len(motion) - 1, round(k * 12 / FPS_OUT))][0], round(1000 / FPS_OUT))
          for k in range(n_out)] + [hold_f]
os.makedirs('out', exist_ok=True)
NAME = os.environ.get('NAME', 'loop')
CROP = tuple(int(v) for v in os.environ['CROP'].split(',')) if os.environ.get('CROP') else None
hold = Image.open(frames[-1][0]).convert('RGB')
if CROP:
    hold = hold.crop(CROP)
if NAME == 'loop':
    hold.save('out/read.png')

rendered = list(frames)
with tempfile.TemporaryDirectory() as d:
    # Optionally encode smaller than rendered (WIDTH env): the profile shows it at 830 px.
    width = int(os.environ.get('WIDTH', 0))
    if width or CROP:
        for k, (p, ms) in enumerate(frames):
            im = Image.open(p).convert('RGB')
            if CROP:
                im = im.crop(CROP)
            if width:
                im = im.resize((width, round(im.height * width / im.width)), Image.Resampling.LANCZOS)
            q = f'{d}/s{k:03d}.png'
            im.save(q)
            frames[k] = (q, ms)
        hold = Image.open(frames[-1][0])
    # The reading frame alone, for viewers who ask for reduced motion.
    hold.convert('RGB').save(f'out/{NAME}-still.webp', quality=90, method=6)
    seq = list(frames)
    # Darken back into the close shot, which fades in from black.
    n = 6
    a = np.asarray(hold, np.float32)
    for k in range(1, n + 1):
        p = f'{d}/fade{k:02d}.png'
        Image.fromarray((a * (1 - k / n) ** 1.6).astype('u1')).save(p)
        seq.append((p, round(t['fade_s'] * 1000 / n)))
    args = []
    for p, ms in seq:
        q = '88' if ms > 1000 else os.environ.get('Q', '55')
        args += ['-lossy', '-q', q, '-m', '6', '-d', str(ms), p]
    subprocess.run(['img2webp', '-loop', '0', *os.environ.get('KEYS', '-kmin 0 -kmax 1').split(), *args, '-o', f'out/{NAME}.webp'],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    total = sum(ms for _, ms in seq) / 1000

if NAME != 'loop':
    print(f'{len(seq)} frames, {total:.1f} s, {os.path.getsize(f"out/{NAME}.webp") / 1e6:.2f} MB')
    sys.exit()
# Nine moments, for review.
picks = np.linspace(0, len(rendered) - 1, 9).round().astype(int)
sheet = Image.new('RGB', (3 * 480 + 20, 3 * 300 + 20), (13, 17, 23))
for k, i in enumerate(picks):
    sheet.paste(Image.open(rendered[i][0]).convert('RGB').resize((480, 300), Image.Resampling.LANCZOS),
                ((k % 3) * 490, (k // 3) * 310))
sheet.save('out/filmstrip.png')
size = os.path.getsize('out/loop.webp')
print(f'{len(seq)} frames, {total:.1f} s, {size / 1e6:.2f} MB, reading frame {frames[-1][1] / 1000:.1f} s')
