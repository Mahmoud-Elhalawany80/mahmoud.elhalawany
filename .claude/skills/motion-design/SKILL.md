---
name: motion-design
description: Make a short motion-design video (logo reveal, title card, promo, event invite, text animation) in a chosen visual style, rendered to MP4 from HTML/CSS/JS. Use for "make a motion video", "animated intro", "فيديو موشن ديزاين", "promo animation", or when the user picks a style like art deco, neon, minimal, glitch or kinetic type.
---

# Motion Design (HTML → MP4)

## 1. Brief
Get or assume: the text/brand, length (default 8 s), format (1080x1920 vertical, 1080x1080, or 1920x1080), and the style. If no style is given, offer 3 from the library below with a one-line description each.

## 2. Style library (pick one, or mix two)
| Style | Look |
|---|---|
| Art Deco | Gold line art on black, sunburst rays, symmetric arches, serif caps (e.g. "MIDNIGHT at the Starlight Hotel") |
| Neon Noir | Glowing tubes, flicker-on, wet reflections |
| Swiss Minimal | Grid, Helvetica-like type, hard cuts, one accent color |
| Kinetic Type | Words punch in on the beat, scale/rotate, high contrast |
| Glitch / Cyber | RGB split, scanlines, data blocks |
| Liquid Gradient | Blobs morphing, soft grain, rounded type |
| Paper Cut | Layered shapes with drop shadows, parallax |
| Retro 80s | Synth grid, chrome text, sunset |
| Brutalist | Huge type, raw boxes, stark black/white |
| Luxury Editorial | Slow fades, thin serif, lots of space |
Make up new styles freely: the list is a starting point, not a limit.

## 3. Build
Write `scene.html`: a fixed-size stage. All animation runs from ONE function `render(t)` (t in seconds) that sets every element from t — no CSS transitions or real-time timers — so frames are deterministic. Use easing curves (easeOutExpo, easeInOutCubic), layered timing (stagger 60–120 ms), and an intro/hold/outro structure.

## 4. Render
```bash
node .claude/skills/motion-design/scripts/render.js scene.html out.mp4 8 30 1080 1920
```
The script steps `render(t)` frame by frame in Playwright, takes screenshots and encodes them with ffmpeg (H.264, yuv420p). Check 3 frames (start, middle, end) before delivering. Add music only if the user supplies it.
