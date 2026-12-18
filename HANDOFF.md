# Handoff

Updated 2026-12-18. Branch: `main`. The header is live on the profile since 2026-12-18.

## Objective

A more impressive profile README with an updated stack. Done: the animated header "Count"
replaces the old terminal SVG. How it works and how to change the words: `AGENTS.md`.

## State

- The owner approved the header on 2026-12-18. `README.md` embeds `assets/header/count.webp`
  (960x600, 26.9 s loop, 7.88 MB), `count-mobile.webp` (604x600 crop of the 3x3 tiles, 5.74 MB)
  and a still of each for reduced motion.
- Verified: `header/build.sh` rebuilds byte-identical files from `header/`;
  `gh api markdown` keeps every `<source media>`; `header/readme-check.cjs` loads the right file
  for desktop, phone and both with reduced motion in Chromium.
- The old terminal header (`generate.py`, both SVGs, the GIF, the fonts) was removed on the
  owner's word; `main`'s history still has it.
- The branch was squashed into one commit on top of `main`: earlier mockup rounds stay only on
  this machine, ignored, in `mockups/`. The unsquashed history is the local branch
  `redesign-profile-full`: never push it (old commits have a private project name in a path,
  and an image-model picture).
- Local only, ignored: `header/work/` (Blender frames `work/r4`, about 14 GB with old
  experiments, safe to prune except `r4`) and `header/out/`.

## Live check

- github.com/Aselori, Chromium through the sandbox proxy, 2026-12-18: desktop 1280 px loads
  `count.webp` (846 px wide), phone 390 px loads `count-mobile.webp` (308 px), and with reduced
  motion each loads its still. The owner checked it on a real phone and liked it.
- Not tested: Firefox, Safari.
- The remote branch `redesign-profile` is merged and can be deleted.

## Later

- Drop "open to internships" from `SIDES` in `header/layers.py` once the owner has one.
