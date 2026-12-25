# External skills installed here

Copied from public GitHub repos on 2026-12-15 (shallow clone of the default branch). Each folder keeps its upstream LICENSE.

| Skills | Source | License | Left out |
|---|---|---|---|
| ffmpeg-skill | github.com/kajisho5/ffmpeg-skill | MIT | docs, demos, tests, MCP server |
| video-shotcraft | github.com/Vincentwei1021/video-shotcraft | Apache-2.0 | assets/audio (BGM), demos, gallery, readme images |
| remotion-* (13) | github.com/remotion-dev/skills | see upstream | none |
| cut-silences, cut-mistakes, edit-video, short-form-edit, video-storytelling, hyperframes*, gsap, make-a-video, motion-showreel, style-library, website-to-hyperframes | github.com/nateherkai/herk-edit-kit | MIT | short-form-video (legacy, needs their example files) |
| directing-stickman-videos | github.com/doorlessai/stickman-video-director | MIT | assets (~700 MB), examples, tests |
| cinetic, cinetic-studio | github.com/Leonxlnx/cinetic (v3.0.0) | MIT | docs, examples, evals, launch film |
| lemo-opuscar (launcher: clones the 99-style library to ~/lemo-opuscar on first use) | github.com/lemomo-ai/lemo-opuscar | code MIT, docs CC BY-NC 4.0; films you make are yours, commercial included | the library itself (fetched by scripts/setup.sh) |
| pixelfx | github.com/patch-gg/pixelfx | MIT | library checkout (skill clones it when used) |
| motionforge (toolkit vendored at /motionforge, launcher skill .claude/skills/motionforge) | github.com/aykutucesai/motionforge | MIT | docs, examples, preview GIFs |
| rea-video (CLI: pip install from the repo, extra [ocr]) | github.com/JuneYaooo/rea-video | Apache-2.0 | docs, eval, i18n |
| hyperframes, hyperframes-cli, hyperframes-registry, reverse-any-video, style-sampling | github.com/heygen-com/hyperframes (official; replaced the edit-kit copies, older reference files kept for website-to-hyperframes) | Apache-2.0 | other skills |
| gsap-* (8) | github.com/greensock/gsap-skills | MIT | none |
| motion-principles (renamed from motion-design to avoid a clash) | github.com/LottieFiles/motion-design-skill | MIT | none |
| reanimate | github.com/NiazMorshed2007/reanimate | MIT | none |
| motionmaxxing | github.com/Tejashmakwana/motionmaxxing | Apache-2.0 | docs |
| explainer-video (clones its template library to ~/.cache on first use) | github.com/doorlessai/explainer-video | MIT | library |
| cartoon-3d-short | github.com/mromidev/claude-animated-shorts | MIT | references/sheets (reference images) |
| video-use, manim-video | github.com/browser-use/video-use | MIT | static, tests (transcription uses ELEVENLABS_API_KEY) |
| earshot, real-sound (CLI: pip install from the repo; the name on PyPI is another project) | github.com/Leonxlnx/earshot | MIT | package code (installed with pip) |

Studio scripts need: `pip install numpy scipy skia-python uharfbuzz opencv-python-headless` + FFmpeg.

Heavy assets: run `scripts/fetch-skill-assets.sh` (both) or with `stickman` / `shotcraft`.

Notes:
- motion-showreel calls paid APIs (kie.ai, ElevenLabs) only when run with KIE_API_KEY / ELEVENLABS_API_KEY set.
- motion-showreel's description was quoted so its YAML header parses; no other upstream edits.
- Not installed: anything2explainer (PolyForm Noncommercial: commercial use needs the author's permission), Popost (works through a popost.ai account/API key), claude-animation-skills, iart motion-skills, claude-remotion-skill, transitions.dev (overlap), blender-skills (needs Blender running; the Higgsfield connector already has Blender skills).
- Also not installed: OpenMotion (a hosted MCP service with OAuth sign-in, not a local skill), Apify MCP (needs an Apify token), Claude Shorts (reverses Arabic caption word order).
