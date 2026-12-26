---
name: motionforge
description: "Make a motion-design video in code with the motionforge toolkit (100 styles in 20 categories: creators, e-commerce, real estate, football, documentary, food, news...; 3D scenes with three.js; word-timed captions; faceless/avatar presenters; QA before delivery). Use when the user asks for motionforge, or for a reel/short/explainer in one of its categories (real estate tour, matchday graphics, product turntable, flight-arc globe, tactics board)."
license: MIT
---

# motionforge (vendored)

The toolkit lives at `motionforge/` in the root of this repository (upstream: github.com/aykutucesai/motionforge, MIT). Its own skills use paths relative to that folder.

1. Set `MF=<repo root>/motionforge`. Read `$MF/AGENTS.md`, then follow `$MF/skills/motion-director/SKILL.md`. Its sibling skills (script-and-hooks, voice-and-timing, style-library, brand-kit, qa-review, faceless-ugc) are under `$MF/skills/`; read them from there when it says to. Do not confuse its `style-library` with the HyperFrames `style-library` skill in `.claude/skills/`.
2. Run its tools from `$MF` (`cd "$MF" && ...`). Put each video project in its own folder outside `.claude/skills/`, never inside `$MF`.
3. Style previews (GIFs), docs and examples were left out to keep the repo small; see each style's `STYLE.md`, or the gallery upstream.
4. Arabic: write the script in Egyptian Arabic unless told otherwise, use an Arabic font (Cairo, Alexandria, Lalezar, Aref Ruqaa) and check RTL shaping and glyph coverage in the QA step.
5. No paid call (TTS, image/video generation, lip-sync) without the user's explicit yes and a cost estimate.
