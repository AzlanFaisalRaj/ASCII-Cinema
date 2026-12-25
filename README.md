# ASCII Cinema

Real-time video-to-ASCII renderer in Python using OpenCV, NumPy, and Pygame. Converts video frames into full-screen ASCII art with color gradients, dual-layer neon bloom, animated phosphor scanlines, a breathing vignette, neon edge aura, and a particle swirl intro—with zero on-screen buttons or HUD clutter.

## Features

- **Particle Swirl Intro:** ASCII glyphs spiral inward from the edges with motion trails to form the opening frame.
- **Color Themes:** Built-in `THEMES` list (`Cyberpunk` active by default, plus `Original`, `Matrix`, `Fire`, `Ice`, and `Rainbow`).
- **Post-Processing Effects:** Dual-layer bloom (`glow_near` and `glow_far`), moving CRT beam, static scanlines, pulsing vignette, edge aura, and optional blended video detail (`DETAIL`).
- **Cached Glyph Tinting:** Pre-rendered base glyphs tinted with quantized RGB keys for faster playback.
- **Full-Screen Loop:** Borderless full-screen playback with automatic video looping.

## Requirements

- Python 3.9+
- `opencv-python`
- `numpy`
- `pygame`

Install dependencies:

```bash
pip install opencv-python numpy pygame
