#!/usr/bin/env python3
"""
Stage 9: Mode-13h Framebuffer Megademo ("The Entire Story" in 4 Chapters)
Native 320x180 uint8 indexed framebuffer in pure NumPy, nearest-neighbor upscaled 4x to 1280x720.
Synced to stage3_b_full_cut.wav (128 BPM, 16.8s):
  - Bars 0-2 (0.00-3.75s): Palette Cycling & Copper Bars (CLUT tricks + Bayer-dithered sprite)
  - Bars 2-4 (3.75-7.50s): Precomputed LUT Polar Tunnel -> Affine Rotozoomer
  - Bars 4-6 (7.50-11.25s): 2D Integer Water Ripples (heightfield ping-pong refracting Mr. Teehee)
  - Bars 6-8 (11.25-16.8s): Doom Cellular Fire Buffer (seeded on Mr. Teehee) + 8x8 Bayer Dithering
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image

WAV_PATH = "/home/antigravity/labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/labs/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/labs/out/stage9_framebuffer_story.mp4"

FB_W, FB_H = 320, 180
OUT_W, OUT_H = 1280, 720
FPS = 30
BPM = 128.0
BAR_DUR = 60.0 / BPM * 4.0  # 1.875s


def analyze_audio(wav_path: str, fps: int):
    sr, data = wavfile.read(wav_path)
    mono = data.mean(axis=1) if data.ndim > 1 else data.astype(np.float64)
    mono = mono / (np.max(np.abs(mono)) + 1e-9)

    duration = len(mono) / sr
    num_frames = int(np.floor(duration * fps))
    win_size = 2048
    freqs = np.fft.rfftfreq(win_size, 1.0 / sr)
    window = np.hanning(win_size)

    low_raw = np.zeros(num_frames)
    mid_raw = np.zeros(num_frames)
    high_raw = np.zeros(num_frames)

    low_mask = (freqs >= 25) & (freqs <= 125)
    mid_mask = (freqs >= 220) & (freqs <= 1200)
    high_mask = (freqs >= 1400) & (freqs <= 5500)

    for i in range(num_frames):
        center = int((i / fps) * sr)
        start = max(0, center - win_size // 2)
        chunk = mono[start : start + win_size]
        if len(chunk) < win_size:
            chunk = np.pad(chunk, (0, win_size - len(chunk)))
        spec = np.abs(np.fft.rfft(chunk * window))
        low_raw[i] = np.sqrt(np.mean(spec[low_mask] ** 2))
        mid_raw[i] = np.sqrt(np.mean(spec[mid_mask] ** 2))
        high_raw[i] = np.sqrt(np.mean(spec[high_mask] ** 2))

    def smooth_norm(arr, attack=0.65, release=0.22):
        arr = arr / (np.percentile(arr, 98) + 1e-9)
        arr = np.clip(arr, 0.0, 1.2)
        out = np.zeros_like(arr)
        val = 0.0
        for idx, x in enumerate(arr):
            coeff = attack if x > val else release
            val = val + coeff * (x - val)
            out[idx] = val
        return np.clip(out, 0.0, 1.0)

    return (
        num_frames,
        smooth_norm(low_raw, 0.80, 0.28),
        smooth_norm(mid_raw, 0.45, 0.18),
        smooth_norm(high_raw, 0.88, 0.32),
    )


def make_bayer_8x8() -> np.ndarray:
    m = np.array([
        [0,  32,  8, 40,  2, 34, 10, 42],
        [48, 16, 56, 24, 50, 18, 58, 26],
        [12, 44,  4, 36, 14, 46,  6, 38],
        [60, 28, 52, 20, 62, 30, 54, 22],
        [3,  35, 11, 43,  1, 33,  9, 41],
        [51, 19, 59, 27, 49, 17, 57, 25],
        [15, 47,  7, 39, 13, 45,  5, 37],
        [63, 31, 55, 23, 61, 29, 53, 21],
    ], dtype=np.float32) / 64.0 - 0.5
    return m


def bayer_dither_rgb(img_rgb: np.ndarray, bayer: np.ndarray, levels: int = 6) -> np.ndarray:
    """Ordered 8x8 Bayer dithering quantizing RGB into `levels` per channel."""
    h, w, _ = img_rgb.shape
    tiled = np.tile(bayer, (h // 8 + 1, w // 8 + 1))[:h, :w, None]
    step = 255.0 / (levels - 1)
    dithered = img_rgb.astype(np.float32) + tiled * step
    quant = np.round(np.clip(dithered, 0, 255) / step) * step
    return np.clip(quant, 0, 255).astype(np.uint8)


def make_clut_palette() -> np.ndarray:
    """256-color Frutiger / Amiga cycling palette (uint8 [256, 3])."""
    idx = np.arange(256, dtype=np.float32) / 256.0
    r = 127.5 + 127.5 * np.sin(2 * np.pi * idx + 0.0)
    g = 127.5 + 127.5 * np.sin(2 * np.pi * idx + 2.1)
    b = 127.5 + 127.5 * np.sin(2 * np.pi * idx + 4.2)
    return np.stack([r, g, b], axis=1).astype(np.uint8)


def make_fire_palette() -> np.ndarray:
    """Classic 256-color Doom fire palette: black -> deep blue/red -> orange -> yellow -> white."""
    pal = np.zeros((256, 3), dtype=np.uint8)
    for i in range(256):
        if i < 64:
            pal[i] = [i * 2, 0, i // 2]
        elif i < 128:
            pal[i] = [128 + (i - 64) * 2, (i - 64) * 2, 32]
        elif i < 192:
            pal[i] = [255, 128 + (i - 128) * 2, (i - 128)]
        else:
            pal[i] = [255, 255, 64 + (i - 192) * 3]
    return pal


def load_sprite_and_tile(png_path: str, bayer: np.ndarray):
    im = Image.open(png_path).convert("RGBA")
    # Crisp 96x110 sprite for Mode 13h blitting
    spr_im = im.resize((96, 110), Image.NEAREST)
    spr_arr = np.asarray(spr_im)
    spr_rgb = bayer_dither_rgb(spr_arr[:, :, :3], bayer, levels=6)
    spr_alpha = spr_arr[:, :, 3] > 128

    # 256x256 tiled texture for LUT tunnel & rotozoomer
    tile = np.zeros((256, 256, 3), dtype=np.uint8)
    # Retro Frutiger checkerboard + Mr. Teehee face tiled
    yy, xx = np.mgrid[0:256, 0:256]
    chk = (((xx >> 5) ^ (yy >> 5)) & 1)
    tile[chk == 0] = [12, 42, 110]
    tile[chk == 1] = [240, 105, 15]
    # Stamp Mr. Teehee into center of 256x256 tile
    t_im = im.resize((128, 148), Image.NEAREST)
    t_arr = np.asarray(t_im)
    t_rgb = bayer_dither_rgb(t_arr[:, :, :3], bayer, levels=6)
    t_mask = t_arr[:, :, 3] > 128
    y0, x0 = (256 - 148) // 2, (256 - 128) // 2
    tile[y0 : y0 + 148, x0 : x0 + 128][t_mask] = t_rgb[t_mask]

    return spr_rgb, spr_alpha, tile


def main():
    t0 = time.time()
    num_frames, env_low, env_mid, env_high = analyze_audio(WAV_PATH, FPS)
    bayer = make_bayer_8x8()
    clut_base = make_clut_palette()
    fire_pal = make_fire_palette()
    spr_rgb, spr_alpha, tile_tex = load_sprite_and_tile(PNG_PATH, bayer)

    # Precompute pixel coordinates & Polar LUTs for 320x180
    yy, xx = np.mgrid[0:FB_H, 0:FB_W]
    dx = xx.astype(np.float32) - FB_W * 0.5
    dy = yy.astype(np.float32) - FB_H * 0.5
    r = np.sqrt(dx * dx + dy * dy) + 1e-4
    ang = np.arctan2(dy, dx)

    # Chapter 1 static index buffer (radial interference + horizontal copper bars)
    idx_ch1 = ((np.sin(r * 0.18) * 64.0 + np.sin(dx * 0.08) * 48.0 + (yy * 1.4)) % 256).astype(np.uint8)

    # Chapter 2 precomputed Polar Tunnel LUTs
    dist_lut = ((32.0 * 256.0) / (r + 12.0)).astype(np.int32)
    angle_lut = ((ang / np.pi) * 128.0).astype(np.int32)

    # Chapter 3 Water Ripple buffers (int16 heightfields) + background
    water_curr = np.zeros((FB_H, FB_W), dtype=np.int32)
    water_prev = np.zeros((FB_H, FB_W), dtype=np.int32)
    # Tiled water background
    water_bg = tile_tex[yy % 256, xx % 256]

    # Chapter 4 Doom Fire buffer (uint8) + sprite mask centered
    fire_buf = np.zeros((FB_H, FB_W), dtype=np.int32)
    sh, sw = spr_rgb.shape[:2]
    fy0, fx0 = (FB_H - sh) // 2, (FB_W - sw) // 2
    fire_face_mask = np.zeros((FB_H, FB_W), dtype=bool)
    fire_face_mask[fy0 : fy0 + sh, fx0 : fx0 + sw] = spr_alpha

    rng = np.random.default_rng(1993)

    ffmpeg_log = open("/tmp/ffmpeg_stage9.log", "wb")
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{FB_W}x{FB_H}", "-r", str(FPS),
        "-i", "-", "-i", WAV_PATH,
        "-vf", f"scale={OUT_W}:{OUT_H}:flags=neighbor",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", OUT_MP4,
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=ffmpeg_log)

    print(f"Rendering {num_frames} frames ({FB_W}x{FB_H} -> {OUT_W}x{OUT_H} nearest-neighbor)...", flush=True)
    pal_shift = 0

    for i in range(num_frames):
        t = i / FPS
        low, mid, high = float(env_low[i]), float(env_mid[i]), float(env_high[i])

        if t < BAR_DUR * 2:
            # --- CHAPTER 1: PALETTE CYCLING & COPPER BARS ---
            pal_shift = (pal_shift + int(2 + 8 * low + 10 * high)) % 256
            pal = np.roll(clut_base, pal_shift, axis=0)
            frame = pal[idx_ch1].copy()

            # Copper bars pulsing on beat
            bar_y = int(FB_H * 0.5 + np.sin(t * 4.2) * 55)
            for b_off in range(-12, 13):
                by = (bar_y + b_off) % FB_H
                bright = int(255 * (1.0 - abs(b_off) / 13.0))
                frame[by] = np.clip(frame[by].astype(np.int32) + [bright // 2, bright // 3, bright], 0, 255).astype(np.uint8)

            # Blit Bayer-dithered Mr. Teehee sprite bouncing in foreground
            sx = int(FB_W * 0.5 - sw * 0.5 + np.sin(t * 2.8) * 75)
            sy = int(FB_H * 0.5 - sh * 0.5 + np.cos(t * 3.6) * 28 - low * 16)
            sx = max(0, min(FB_W - sw, sx))
            sy = max(0, min(FB_H - sh, sy))
            frame[sy : sy + sh, sx : sx + sw][spr_alpha] = spr_rgb[spr_alpha]

        elif t < BAR_DUR * 4:
            # --- CHAPTER 2: LUT POLAR TUNNEL -> AFFINE ROTOZOOMER ---
            local_t = t - BAR_DUR * 2
            if local_t < BAR_DUR:
                # Polar Tunnel
                u = (dist_lut + int(local_t * 140 + low * 35)) & 255
                v = (angle_lut + int(np.sin(local_t * 2.0) * 60 + high * 40)) & 255
                frame = tile_tex[u, v]
            else:
                # Affine Rotozoomer
                ang_rz = local_t * 1.6 + high * 0.5
                zoom = 1.2 + 0.65 * np.sin(local_t * 2.5) - 0.35 * low
                ca, sa = np.cos(ang_rz) * zoom, np.sin(ang_rz) * zoom
                ru = (dx * ca - dy * sa + local_t * 90).astype(np.int32) & 255
                rv = (dx * sa + dy * ca + local_t * 60).astype(np.int32) & 255
                frame = tile_tex[rv, ru]

        elif t < BAR_DUR * 6:
            # --- CHAPTER 3: 2D INTEGER WATER RIPPLES ---
            # Drop stones on kicks & FM blurbs
            if low > 0.55 or high > 0.55 or i % 8 == 0:
                rx = int(rng.integers(20, FB_W - 20))
                ry = int(rng.integers(20, FB_H - 20))
                amp = int(380 + 500 * max(low, high))
                water_curr[ry - 3 : ry + 4, rx - 3 : rx + 4] = amp

            # Integer wave equation: next = ((up+down+left+right) >> 1) - prev; damped by >> 5
            nxt = (
                (
                    np.roll(water_curr, 1, axis=0)
                    + np.roll(water_curr, -1, axis=0)
                    + np.roll(water_curr, 1, axis=1)
                    + np.roll(water_curr, -1, axis=1)
                ) >> 1
            ) - water_prev
            nxt -= (nxt >> 5)
            water_prev = water_curr
            water_curr = nxt

            # Compute integer refraction offsets
            x_off = (np.roll(water_curr, -1, axis=1) - np.roll(water_curr, 1, axis=1)) >> 4
            y_off = (np.roll(water_curr, -1, axis=0) - np.roll(water_curr, 1, axis=0)) >> 4
            sx_idx = np.clip(xx + x_off, 0, FB_W - 1)
            sy_idx = np.clip(yy + y_off, 0, FB_H - 1)
            frame = water_bg[sy_idx, sx_idx].copy()
            # Specular highlight on wave crests
            crest = np.clip(water_curr >> 3, 0, 90).astype(np.uint8)
            frame = np.clip(frame.astype(np.int32) + crest[:, :, None], 0, 255).astype(np.uint8)

        else:
            # --- CHAPTER 4: DOOM FIRE BUFFER + 8x8 BAYER DITHERING ---
            # Seed fire along bottom row + along Mr. Teehee's face silhouette!
            fire_buf[FB_H - 1, :] = rng.integers(180, 256, size=FB_W)
            if low > 0.45 or high > 0.45:
                fire_buf[fire_face_mask] = rng.integers(150, 256, size=np.sum(fire_face_mask))

            # Cellular upward propagation: average 4 pixels below minus cooling decay
            below_c = np.roll(fire_buf, -1, axis=0)
            below_l = np.roll(below_c, 1, axis=1)
            below_r = np.roll(below_c, -1, axis=1)
            below_2 = np.roll(fire_buf, -2, axis=0)
            cool = rng.integers(0, 4, size=(FB_H, FB_W))
            fire_buf = np.clip(((below_c + below_l + below_r + below_2) >> 2) - cool, 0, 255)
            fire_buf[FB_H - 1, :] = rng.integers(200, 256, size=FB_W)

            frame = fire_pal[fire_buf]
            # Blend crisp dithered Mr. Teehee inside the flames
            fg = frame[fy0 : fy0 + sh, fx0 : fx0 + sw]
            frame[fy0 : fy0 + sh, fx0 : fx0 + sw][spr_alpha] = (
                (fg[spr_alpha].astype(np.int32) + spr_rgb[spr_alpha].astype(np.int32)) >> 1
            ).astype(np.uint8)
            # Final 8x8 Bayer ordered dither pass over the entire frame
            frame = bayer_dither_rgb(frame, bayer, levels=6)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage9.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
