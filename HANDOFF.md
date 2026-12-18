# Handoff

Updated 2026-12-18. Branch: `redesign-profile` (local, not pushed yet).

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

1. Owner's go-ahead to push `redesign-profile`.
2. Test on github.com: desktop, phone browser, the GitHub mobile app, reduced motion. Also
   Firefox and Safari if available.
3. Merge into `main` (its own go-ahead), which puts it on the profile.

## Later

- Drop "open to internships" from `SIDES` in `header/layers.py` once the owner has one.
