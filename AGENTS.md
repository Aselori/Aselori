# Aselori GitHub profile README

Animated header "Count" for the github.com/Aselori profile page: an empty chair on a cracked
checkerboard floor, a count from 1000 down by 7 scratched around it, then the stack carved into
the tiles, in a print (screentone) look.

## How it works

- `README.md` embeds `assets/header/count*.webp` through `<picture>`: desktop loop, phone loop
  (`max-width: 600px`, a 3x3-tile crop that leaves out the two side tiles), and a still of the
  reading frame for each when the viewer asks for reduced motion. GitHub's renderer keeps all
  four `media` queries (checked with `gh api markdown`, 2026-12-18). Keep each loop under about
  8 MB. The alt text carries everything the image says.
- `header/build.sh` rebuilds all four files and copies them into `assets/header/` (about 3
  minutes; `--render` also re-renders the Blender frames, about 10 more). It needs the venv
  `~/.cache/aselori-blender` (Python 3.13, bpy 5.3.1, numpy, scipy, Pillow, OpenEXR) and
  `img2webp`. Intermediate files go to `header/work/` and `header/out/` (ignored, several GB).
- Parts of `header/`: `layers.py` (floor maps: grime, cracks, count, words, and the timing and
  camera path), `marks.py` (the scratched hand, cracks, chips), `scene.py` (Blender passes),
  `ink.py` and `post.py` (print look), `assemble.py` (WebP), `preview.html` with `check.cjs`
  (plays `out/loop.webp` in Chromium), `readme-check.cjs` (which file the README loads at each
  width and motion setting), `flat.py` (the floor seen flat from above, for quick checks).
- Playwright for the checks lives in `~/.cache/aselori-playwright`, launched with the
  `chromium_headless_shell-1243` executable in `~/.cache/ms-playwright`.

## Changing the words

- The words live in `header/layers.py`: `CATS` (the eight categories around the chair, a heading
  and item lines each) and `SIDES` (the tagline and the location tiles). Then run
  `header/build.sh` and update the README's alt text to match. No Blender render is needed.
- Keep each block short: it shrinks to fit its tile, and long lines get hard to read. The phone
  version doesn't show `SIDES`.
- Check the result in `header/out/read.png` (the reading frame) and with
  `xdg-open header/preview.html` before committing.

## GitHub image constraints

- README images are sanitized: no JavaScript, no external URLs inside SVGs, no hover or clicks
  (links must wrap the image in `README.md`). `<picture>` with `media` on `<source>` works.
- Animated WebP was picked over AVIF (AVIF froze at random in headless Chromium) and over SVG
  (the scene is rendered, not drawn). img2webp needs `-kmin 3 -kmax 24`; the halftone
  compresses badly, so motion is 12 fps at quality 36.
- Not tested yet: github.com itself, Firefox, Safari, and the GitHub mobile app.

This repo is public: keep private project names and details out of every file.

## Design lessons

- A photoreal, nicely lit hero shot with text over it reads as AI-generated ("slop"), however
  well it is made. Rejected twice that way (the flight, the spider lily field).
- What worked better (concept B): the scene itself becomes the layout, it carries an idea
  that can't come from a prompt, and the camera moves to reveal it.
- Whatever makes the words appear has to come from the place itself.
- Every element needs a reason to be in the place (a lily on the checkerboard had none), and
  the stack is the payoff of the scene, not a separate section the camera moves to.
- Text must be made the way the rest of the scene's marks are made (the count): the same hand,
  same size class, one block per tile on one colour. Lines of text across the checkerboard flip
  colour mid-word and need a clean backing, which reads as a layer on top.
- Camera: the owner finds the opening (close, tilted, rolling, fisheye) the strongest part. Keep
  the camera on the chair: it may move and circle, but starts and ends in the middle. Fisheye
  is liked. Keep the categories in the stack, and keep the mess controlled.
- Print look and text: the screentone turns any grey into dots, so marks must be solid with hard
  edges (no thin faces, no grey passes, no random skips), or lines read as broken.
- Cracks belong inside single tiles, as in the reference floor: edge to edge, jagged, stopping at
  joints, chips off corners; dark on white tiles, barely visible on black. Long lines running
  across many tiles read as drawn on top.
- Grime or any tone on the floor must sit well below the tile's albedo (the lamp lifts the floor
  about 1.4x and the tone curve prints anything over 0.8 as paper) and be several screentone dots
  wide (about 4.5 px apart at 960 px), or it vanishes.
- No transition for the stack (the ink burst was hated): it builds into the world, made by the
  same act that made the rest of the scene (the hand that scratched the count carves it).

## Ideas and open items

- Drop "open to internships" from `SIDES` once the owner has one.
