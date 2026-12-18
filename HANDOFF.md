# Handoff

Updated 2026-12-18. Branch: `redesign-profile`, pushed to GitHub on 2026-12-18 (not merged).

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

## Next

- Checked on github.com (branch page, Chromium through the sandbox proxy, 2026-12-18): desktop
  1280 px loads `count.webp` at 838 px wide, phone 390 px loads `count-mobile.webp` at 324 px,
  and with reduced motion each loads its still. GitHub serves the files from
  `/raw/redesign-profile/...` as `image/webp`.
- Waiting on the owner: their check on a real phone (browser and the GitHub app), then "merge"
  to put it on the profile (fast-forward `main` and push it).
- Not tested: Firefox, Safari.

## Later

- Drop "open to internships" from `SIDES` in `header/layers.py` once the owner has one.
