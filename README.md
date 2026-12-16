# av-labs

Audio-visual experiments combining SuperCollider synthesis, GLSL shaders, 2D pixel-art engines, and low-poly N64-style 3D OpenGL rendering (ModernGL).

All source scripts are maintained as a single canonical file per lab, using `jj` history to track every iteration. Rendered milestone videos are preserved in `out/` as a visual progression record.

## Visuals (`visuals/`)
- `detroit_demoscene.py` — Audio-reactive GLSL demoscene & glitch visualizer
- `frutiger_vortex.py` — 3D Verlet volumetric & Frutiger vortex shader lab
- `pondi_fractal_melt.py` — Crystal-clear Pondi fractal melt shader lab
- `framebuffer_story.py` — Multi-scene framebuffer feedback, hairy trees, snake head & coral tunnel
- `sonic2_halfpipe.py` — Sonic 2-inspired pastel half-pipe with Mr. Teehee, mustard oil bottles, bomb rings & warp transition
- `megaman_cake.py` — Mega Man X-inspired pastel cake side-scroller with audio-reactive enemy spawning, gothic dash capsule & Dr. Light hologram
- `shadow_forest.py` — Low-poly N64 *Ocarina of Time* × *Majora's Mask* × *Dark Souls* Shadow Forest with Mr. Teehee, reactive tactical AI, stateless lock-on camera, starry pink aurora sky, low-poly 3D Majora Teehee Moon, Crumbins, `mr_stig`, Helicopter Beard Papa & Eldritch Pink Layer Cake

## Audio (`audio/`)
- `detroit_techno.scd` — Chill Detroit techno SuperCollider patch
- `art_of_stalking_fm.scd` — Sega Genesis FM-style *Art of Stalking* remix with detuned trance saws & dark grime piano
- `atmospheric_dnb.scd` — Atmospheric drum & bass (*Demons Theme*-inspired) SuperCollider patch

## Directories
- `assets/` — Sprites, textures, and reference graphics
- `shaders/` — Standalone GLSL fragment shaders
- `out/` — Chronological archive of rendered lab videos
