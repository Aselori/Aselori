#!/usr/bin/env bash
# Rebuild the profile header and copy it into assets/header/.
#
#   header/build.sh            floor, print look, encode (uses the Blender frames in work/r4)
#   header/build.sh --render   also re-render the Blender frames (camera, chair, lamp changed,
#                              or work/r4 missing; about 10 minutes on the desktop CPU)
#
# Needs the venv ~/.cache/aselori-blender (Python 3.13, bpy 5.3.1, numpy, scipy, Pillow,
# OpenEXR) and img2webp. The words live in layers.py (CATS and SIDES); after changing them,
# update the alt text in README.md too.
set -euo pipefail
cd "$(dirname "$0")"
source ~/.cache/aselori-blender/bin/activate
export LAYOUT=orbit
mkdir -p work out

python layers.py > work/layers.log
if [[ "${1:-}" == --render || ! -d work/r4 ]]; then
  T=$(python -c "import layers; print(layers.T_CAM1)")
  THREADS=${THREADS:-11} python scene.py work/r4 12 0 "$T" 960 24 > work/r4.log 2>&1
fi
rm -rf work/frames
LAYERS=work/layers-orbit.npz PROCS=${PROCS:-9} python post.py work/r4 work/frames > work/post.log 2>&1

# Desktop: 960 px. Phone: the 3x3 tiles around the chair. Each loop must stay under about 8 MB.
KEYS="-kmin 3 -kmax 24" Q=36 FPS_OUT=12 python assemble.py work/frames
NAME=loop-mobile CROP=178,0,782,600 KEYS="-kmin 3 -kmax 24" Q=46 FPS_OUT=12 python assemble.py work/frames

cp out/loop.webp ../assets/header/count.webp
cp out/loop-still.webp ../assets/header/count-still.webp
cp out/loop-mobile.webp ../assets/header/count-mobile.webp
cp out/loop-mobile-still.webp ../assets/header/count-mobile-still.webp
ls -l ../assets/header
