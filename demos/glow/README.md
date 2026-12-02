# GLOW (20 second animated short)

A small firefly named **Pip** sits alone on a mossy rock in a cold, foggy forest. Its light flickers,
sputters and goes out. Then a warm glow appears in the mist: **Bloom**. The two touch antennae,
Pip's light comes back, and the whole forest fills with rising fireflies.

`glow.mp4`: 20 s, 24 fps, 1920×1080 (upscaled from a 960×540 render), with a stereo mix (AAC).

## How it was made
Everything was built from code. There are no downloaded models, textures, rigs, motion clips, sound effects or music.

| Part | Where | Approach |
|---|---|---|
| Models | `build_scene.py` | Quad-sphere characters (clean all-quad topology + subdivision), lathe mushrooms, procedural fern fronds, displaced rock, buttressed trunks, grass clumps, leaves, pebbles |
| Materials | `build_scene.py` | Procedural shader networks: subsurface skin with sheen and cheek blush, glowing belly mask, eyes with iris striations and wet coat layer, thin-film wings, moss-on-stone, bark, leaf litter |
| Rigging | `build_scene.py` | Armature per character: body squash/stretch (volume-preserving), eyes, upper and lower lids, brows, skinned 2-bone antennae, arms, wings, mouth shape keys (neutral/smile/frown/open/big smile) |
| Animation | `build_scene.py` | Pose keys with monotone-cubic eases, parabolic hops with anticipation and landing squash, blinks, saccades. The antennae run on a spring simulation driven by body acceleration (follow-through). IK keeps the antenna touch in real contact, and the feet are planted with no sliding |
| Lighting | `build_scene.py` | Cycles path tracing: moon spot shafts through a holed leaf canopy into volumetric fog, key/fill/rim plus a catch-light. The grade moves from cold blue to warm gold |
| Cameras | `build_scene.py` | 5 shots (establishing push-in, close-up, over-the-shoulder with a rack focus, two-shot, crane-up) with depth of field and motion blur |
| Sound | `make_audio.py` | Synthesized score (celesta, Karplus-Strong harp/pizzicato, string pads) going A minor → C major, plus sound design locked to the animation data (wind gust, crickets, sputters, wing flutters, taps, the touch chime, sparks, firefly pings) and a convolution reverb |

## Rebuild
```
blender -b -P build_scene.py -- out/glow.blend          # writes out/anim_data.json too
blender -b out/glow.blend -a                             # Cycles render (960x540, 12 spp + OIDN)
python3 make_audio.py out/anim_data.json out/mix.wav
```
Render time: about 1 h 50 min on 4 CPU cores.
