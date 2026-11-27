---
name: teardown
description: Build an interactive 3D teardown (exploded view) of a machine, device or system as a single HTML page, so the user can take it apart and learn how it works. Use for "how does X work", "explode / disassemble X", "3D model of an engine/camera/robot/phone", "مجسم تفاعلي", "فكك الآلة".
---

# Teardown — interactive exploded view

Output: one self-contained `teardown.html` (Three.js from cdnjs, pinned version), published as an Artifact or sent as a file.

## Build
1. **Research the parts.** List 6–15 real components of the object: name, what it does, rough shape, and where it sits. Get the order of assembly right.
2. **Model with primitives.** Box, Cylinder, Sphere, Torus, Lathe and Tube geometry. Use a clean studio look: light background, soft shadows, an accent color for the selected part. Group each component as its own `THREE.Group` with `userData = {name, role, explodeDir}`.
3. **Explode control.** A slider from 0 (assembled) to 1 (exploded). Each part moves along its `explodeDir` with easing. Add an "Animate" button that runs the sequence.
4. **Interaction.** OrbitControls; clicking a part highlights it (others fade to 30% opacity) and opens a side panel with the name, its role, and how it connects to its neighbours. Show a list of parts that you can also click.
5. **Learn mode.** A "How it works" button that steps through the working cycle (e.g. intake → compression → power → exhaust), highlighting the parts involved in each step with one-line captions.
6. **Polish.** HUD labels with leader lines, a part count, keyboard shortcuts (E = explode, R = reset), and a layout that works on a phone.

Check it in Chromium (Playwright) with a screenshot before you deliver. Fix any part that clips or floats in the wrong spot.
