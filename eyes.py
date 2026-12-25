import sys

import cv2
import numpy as np
import pygame

VIDEO_PATH = sys.argv[1] if len(sys.argv) > 1 else "eye.mp4"
COLS = 180
FONT_SIZE = 10
ASCII_CHARS = " .'`:-~=+*xoXO#%&@"

# Dark -> bright color gradients. None = original video colors.
THEMES = [
    ("Original", None),
    ("Cyberpunk", [(40, 0, 90), (255, 0, 150), (0, 240, 255)]),
    ("Matrix", [(0, 40, 0), (0, 220, 70), (200, 255, 200)]),
    ("Fire", [(90, 0, 0), (255, 90, 0), (255, 240, 150)]),
    ("Ice", [(10, 20, 80), (0, 150, 255), (230, 250, 255)]),
    ("Rainbow", "rainbow"),
]

if sys.platform == "win32":
    import ctypes
    ctypes.windll.user32.SetProcessDPIAware()

pygame.init()
font = pygame.font.SysFont("consolas,dejavusansmono,couriernew", FONT_SIZE, bold=True)
CELL_W, CELL_H = font.size("A")[0], font.get_linesize()

cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    sys.exit(f"Cannot open video: {VIDEO_PATH}")

fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
ret, frame = cap.read()
if not ret:
    sys.exit("No video frames!")

h, w = frame.shape[:2]
ROWS = max(1, int(COLS * h / w * CELL_W / CELL_H))

FILL = True  # True: full screen fill (edges thore crop ho sakte hain)
screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN | pygame.HWSURFACE | pygame.DOUBLEBUF)
SW, SH = screen.get_size()
pygame.mouse.set_visible(False)
pygame.display.set_caption("ASCII Cinema")
clock = pygame.time.Clock()

canvas_w, canvas_h = COLS * CELL_W, ROWS * CELL_H
canvas = pygame.Surface((canvas_w, canvas_h)).convert()
glow_surface = pygame.Surface((max(1, canvas_w // 6), max(1, canvas_h // 6))).convert()

# Precomputed vignette + subtle horizontal scanlines
yy, xx = np.mgrid[-1:1:ROWS * 1j, -1:1:COLS * 1j]
vignette = np.clip(1.18 - 0.24 * (xx**2 + yy**2), 0.65, 1.0).astype(np.float32)

scanlines = pygame.Surface((canvas_w, canvas_h), pygame.SRCALPHA)
scanlines.fill((0, 0, 0, 0))
for y in range(0, canvas_h, 3):
    pygame.draw.line(scanlines, (0, 0, 0, 38), (0, y), (canvas_w, y))

# Pre-render white glyphs once; tint via BLEND_RGB_MULT for speed
base_glyphs = [
    font.render(ch, True, (255, 255, 255)).convert_alpha()
    for ch in ASCII_CHARS
]
tinted_cache = {}

# Precompute coordinates for fast blitting
grid_x = (np.arange(COLS) * CELL_W).astype(np.int32)
grid_y = (np.arange(ROWS) * CELL_H).astype(np.int32)
GX, GY = np.meshgrid(grid_x, grid_y)

# Precompute static rainbow hue map
RAINBOW_HUE = ((np.arange(COLS) * 1.5 + np.arange(ROWS)[:, None] * 2.0) % 180).astype(np.float32)


def get_tinted_glyph(char_idx, color_tuple):
    key = (char_idx, color_tuple)
    surf = tinted_cache.get(key)
    if surf is None:
        if len(tinted_cache) > 12000:
            tinted_cache.clear()
        surf = base_glyphs[char_idx].copy()
        tint = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        tint.fill((*color_tuple, 255))
        surf.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        tinted_cache[key] = surf
    return surf


def colorize(small, theme, tick):
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    lum = gray.astype(np.float32) / 255.0

    if theme is None:
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 1] = np.clip(hsv[..., 1] * 1.22, 0, 255)
        hsv[..., 2] = np.clip(hsv[..., 2] * 1.12, 0, 255)
        rgb = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
    elif isinstance(theme, str):
        hsv = np.empty((ROWS, COLS, 3), dtype=np.uint8)
        hsv[..., 0] = ((RAINBOW_HUE + tick * 0.04) % 180).astype(np.uint8)
        hsv[..., 1] = 225
        hsv[..., 2] = np.clip(55 + lum * 200, 0, 255).astype(np.uint8)
        rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB).astype(np.float32)
    else:
        stops = np.asarray(theme, dtype=np.float32)
        rgb = np.stack(
            [np.interp(lum, [0.0, 0.5, 1.0], stops[:, c]) for c in range(3)],
            axis=-1,
        )

    rgb = np.clip(rgb * vignette[..., None], 0, 255).astype(np.uint8)
    # Quantize to 16 levels so glyph tint cache stays tiny and hits stay high
    q_rgb = (rgb >> 4) << 4
    index = np.clip((lum * (len(ASCII_CHARS) - 1)).astype(np.int32), 0, len(ASCII_CHARS) - 1)
    return index, q_rgb


def draw_ascii(index, q_rgb, glow=True):
    canvas.fill((4, 4, 10))
    ys, xs = np.nonzero(index)
    if len(xs):
        idxs = index[ys, xs].tolist()
        cols = q_rgb[ys, xs].tolist()
        positions = list(zip((xs * CELL_W).tolist(), (ys * CELL_H).tolist()))
        batch = [
            (get_tinted_glyph(i, (c[0], c[1], c[2])), pos)
            for i, c, pos in zip(idxs, cols, positions)
        ]
        canvas.blits(batch, doreturn=False)

    if glow:
        pygame.transform.scale(canvas, glow_surface.get_size(), glow_surface)
        bloom = pygame.transform.smoothscale(glow_surface, (canvas_w, canvas_h))
        bloom.fill((58, 58, 68), special_flags=pygame.BLEND_RGB_MULT)
        canvas.blit(bloom, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    canvas.blit(scanlines, (0, 0))


def present():
    scale = (max if FILL else min)(SW / canvas_w, SH / canvas_h)
    out_w, out_h = int(canvas_w * scale), int(canvas_h * scale)
    scaled = pygame.transform.smoothscale(canvas, (out_w, out_h))
    screen.fill((0, 0, 0))
    screen.blit(scaled, ((SW - out_w) // 2, (SH - out_h) // 2))
    pygame.display.flip()


def quit_requested():
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            return True
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            return True
    return False


def particle_intro(index, q_rgb, duration=2.4):
    ys, xs = np.nonzero(index)
    if len(xs) == 0:
        return True

    # Subsample if huge so intro stays smooth at 60 FPS
    max_particles = 4500
    if len(xs) > max_particles:
        pick = np.random.default_rng().choice(len(xs), max_particles, replace=False)
        ys, xs = ys[pick], xs[pick]

    n = len(xs)
    rng = np.random.default_rng()
    target = np.column_stack([xs * CELL_W, ys * CELL_H]).astype(np.float32)
    angles = rng.uniform(0, 2 * np.pi, n).astype(np.float32)
    radii = (rng.uniform(0.35, 0.92, n) * max(canvas_w, canvas_h)).astype(np.float32)
    start = np.column_stack([
        canvas_w * 0.5 + np.cos(angles) * radii,
        canvas_h * 0.5 + np.sin(angles) * radii,
    ])
    delays = rng.uniform(0.0, 0.30, n).astype(np.float32)
    dx, dy = (start - target).T

    idxs = index[ys, xs].tolist()
    cols = q_rgb[ys, xs].tolist()
    sprites = [get_tinted_glyph(i, (c[0], c[1], c[2])) for i, c in zip(idxs, cols)]

    fade = pygame.Surface((canvas_w, canvas_h)).convert()
    fade.set_alpha(85)
    canvas.fill((0, 0, 0))
    begin = pygame.time.get_ticks()

    while True:
        if quit_requested():
            return False
        t = min((pygame.time.get_ticks() - begin) / 1000.0 / duration, 1.0)
        p = np.clip((t - delays) / (1.0 - delays), 0.0, 1.0)
        ease = 1.0 - (1.0 - p) ** 3
        spin = (1.0 - ease) * 2.2
        rem = (1.0 - ease)[:, None]

        pos_x = target[:, 0] + (dx * np.cos(spin) - dy * np.sin(spin)) * rem[:, 0]
        pos_y = target[:, 1] + (dx * np.sin(spin) + dy * np.cos(spin)) * rem[:, 0]
        coords = list(zip(pos_x.tolist(), pos_y.tolist()))

        canvas.blit(fade, (0, 0))
        canvas.blits(list(zip(sprites, coords)), doreturn=False)
        present()
        clock.tick(60)
        if t >= 1.0:
            return True


DETAIL = 70
blend = 0
theme = THEMES[0][1]

small_init = cv2.resize(frame, (COLS, ROWS), interpolation=cv2.INTER_AREA)
index, q_rgb = colorize(small_init, theme, 0)
running = particle_intro(index, q_rgb)
flash_level = 55

while running:
    if quit_requested():
        break

    tick = pygame.time.get_ticks()
    small = cv2.resize(frame, (COLS, ROWS), interpolation=cv2.INTER_AREA)
    idx, qcol = colorize(small, theme, tick)
    draw_ascii(idx, qcol, glow=True)

    if DETAIL > 0:
        blend = min(blend + 3, DETAIL)
        real_small = cv2.resize(frame, (canvas_w // 2, canvas_h // 2), interpolation=cv2.INTER_LINEAR)
        real_rgb = cv2.cvtColor(real_small, cv2.COLOR_BGR2RGB)
        real_surf = pygame.image.frombuffer(real_rgb.tobytes(), (canvas_w // 2, canvas_h // 2), "RGB")
        real_surf = pygame.transform.scale(real_surf, (canvas_w, canvas_h))
        real_surf.set_alpha(blend)
        canvas.blit(real_surf, (0, 0))

    if flash_level > 0:
        canvas.fill((flash_level, flash_level, flash_level), special_flags=pygame.BLEND_RGB_ADD)
        flash_level = max(flash_level - 4, 0)

    present()
    clock.tick(fps)

    ok, new = cap.read()
    if not ok:
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ok, new = cap.read()
    if ok:
        frame = new

cap.release()
pygame.quit()