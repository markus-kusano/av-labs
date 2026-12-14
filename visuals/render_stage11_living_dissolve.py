#!/usr/bin/env python3
"""
Stage 11: Living Procedural Textures -> Mr. Teehee Dissolve (320x180 -> 1280x720)
Every chapter generates/steps its procedural texture LIVE per frame and
dissolves into a crisp, full-height Bayer-dithered Mr. Teehee portrait:
  - Bars 0-2: Live rotating-field LIC Hair + 8x8 Bayer threshold dissolve
  - Bars 2-4: Live orbiting Voronoi Caustics + 2D Integer Water Ripples over her face
  - Bars 4-6: Live beat-swaying L-System Fractal Trees framing & dissolving into her
  - Bars 6-8: Live per-frame Gray-Scott Coral (feed modulated by face_lum) morphing into her
"""
import hashlib
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/av-labs/assets/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/av-labs/out/stage11_living_dissolve.mp4"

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
    ], dtype=np.float32) / 64.0
    return m


def bayer_dither_rgb(img_rgb: np.ndarray, bayer_01: np.ndarray, levels: int = 6) -> np.ndarray:
    h, w, _ = img_rgb.shape
    tiled = np.tile(bayer_01 - 0.5, (h // 8 + 1, w // 8 + 1))[:h, :w, None]
    step = 255.0 / (levels - 1)
    dithered = img_rgb.astype(np.float32) + tiled * step
    quant = np.round(np.clip(dithered, 0, 255) / step) * step
    return np.clip(quant, 0, 255).astype(np.uint8)


def bayer_dissolve(tex_rgb: np.ndarray, hero_rgb: np.ndarray, hero_mask: np.ndarray, bayer_tiled: np.ndarray, progress: float, pulse: float) -> np.ndarray:
    """
    8x8 Bayer ordered threshold dissolve from live procedural texture into crisp Mr. Teehee.
    """
    thresh = np.clip(progress * 1.15 + pulse * 0.14 - 0.08, 0.0, 1.05)
    show_hero = hero_mask & (thresh > bayer_tiled)
    out = tex_rgb.copy()
    out[show_hero] = hero_rgb[show_hero]
    return out


def main():
    t0 = time.time()
    num_frames, env_low, env_mid, env_high = analyze_audio(WAV_PATH, FPS)
    bayer_01 = make_bayer_8x8()
    bayer_tiled = np.tile(bayer_01, (FB_H // 8 + 1, FB_W // 8 + 1))[:FB_H, :FB_W]

    with open(PNG_PATH, "rb") as f:
        digest = hashlib.sha256(f.read()).digest()
    rng = np.random.default_rng(int.from_bytes(digest[:8], "little"))

    # --- Build Crisp Centered Hero Mr. Teehee (144x166 on 320x180) ---
    im = Image.open(PNG_PATH).convert("RGBA").resize((144, 166), Image.BILINEAR)
    im_arr = np.asarray(im)
    hero_rgb_full = np.full((FB_H, FB_W, 3), [10, 28, 72], dtype=np.uint8)
    hero_mask = np.zeros((FB_H, FB_W), dtype=bool)

    y0, x0 = (FB_H - 166) // 2, (FB_W - 144) // 2
    alpha_mask = im_arr[:, :, 3] > 96
    hero_mask[y0 : y0 + 166, x0 : x0 + 144] = alpha_mask
    hero_rgb_full[y0 : y0 + 166, x0 : x0 + 144][alpha_mask] = im_arr[:, :, :3][alpha_mask]
    hero_dithered = bayer_dither_rgb(hero_rgb_full, bayer_01, levels=7)

    hero_lum = (0.299 * hero_rgb_full[:, :, 0] + 0.587 * hero_rgb_full[:, :, 1] + 0.114 * hero_rgb_full[:, :, 2]) / 255.0

    yy, xx = np.mgrid[0:FB_H, 0:FB_W].astype(np.float32)
    yy_i, xx_i = yy.astype(np.int32), xx.astype(np.int32)

    # --- Precompute Ch1 LIC Sobel Tangents & Base Noise ---
    gx = np.roll(hero_lum, -1, axis=1) - np.roll(hero_lum, 1, axis=1)
    gy = np.roll(hero_lum, -1, axis=0) - np.roll(hero_lum, 1, axis=0)
    lic_src = hero_rgb_full.astype(np.float32) * 0.55 + rng.uniform(0, 255, (FB_H, FB_W, 1)).astype(np.float32) * 0.45

    # --- Precompute Ch2 Voronoi Orbiting Feature Points (36 points) ---
    n_vor = 36
    probs_face = (hero_lum * hero_mask).ravel() + 0.001
    probs_face /= probs_face.sum()
    chosen_v = rng.choice(FB_H * FB_W, size=n_vor, p=probs_face)
    vor_anchor_y = (chosen_v // FB_W).astype(np.float32)
    vor_anchor_x = (chosen_v % FB_W).astype(np.float32)
    vor_phase = rng.uniform(0, 2 * np.pi, n_vor).astype(np.float32)
    vor_rad = rng.uniform(10.0, 34.0, n_vor).astype(np.float32)

    water_curr = np.zeros((FB_H, FB_W), dtype=np.int32)
    water_prev = np.zeros((FB_H, FB_W), dtype=np.int32)

    # --- Precompute Ch4 Live Gray-Scott Reaction-Diffusion Buffers ---
    U = np.ones((FB_H, FB_W), dtype=np.float32)
    V = np.zeros((FB_H, FB_W), dtype=np.float32)
    seed_pts = rng.choice(FB_H * FB_W, size=140)
    for sp in seed_pts:
        sy, sx = sp // FB_W, sp % FB_W
        V[max(0, sy - 1) : min(FB_H, sy + 2), max(0, sx - 1) : min(FB_W, sx + 2)] = 0.75
    U -= V * 0.5

    ffmpeg_log = open("/tmp/ffmpeg_stage11.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 11: Living Textures -> Mr. Teehee Dissolve)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        low, mid, high = float(env_low[i]), float(env_mid[i]), float(env_high[i])

        if t < BAR_DUR * 2:
            # --- CHAPTER 1: LIVE ROTATING-FIELD LIC HAIR -> DISSOLVE INTO FACE ---
            prog = t / (BAR_DUR * 2)
            rot_ang = t * 1.3 + high * 1.4
            ca, sa = np.cos(rot_ang), np.sin(rot_ang)
            vx = (-gy * ca - gx * sa) + 0.25 * np.sin(yy * 0.06 + t * 2.0)
            vy = (gx * ca - gy * sa) + 0.25 * np.cos(xx * 0.06 - t * 2.0)
            mag = np.sqrt(vx * vx + vy * vy) + 1e-6
            vx /= mag
            vy /= mag

            acc = np.zeros_like(lic_src)
            for sign in (-1.0, 1.0):
                px, py = xx.copy(), yy.copy()
                for _ in range(7):
                    ix = np.mod(np.round(px).astype(np.int32), FB_W)
                    iy = np.mod(np.round(py).astype(np.int32), FB_H)
                    acc += lic_src[iy, ix]
                    px += sign * vx[iy, ix] * 1.6
                    py += sign * vy[iy, ix] * 1.6

            tex = bayer_dither_rgb(np.clip(acc / 14.0, 0, 255).astype(np.uint8), bayer_01, levels=6)
            frame = bayer_dissolve(tex, hero_dithered, hero_mask, bayer_tiled, prog, low)

        elif t < BAR_DUR * 4:
            # --- CHAPTER 2: LIVE ORBITING VORONOI CAUSTICS + WATER RIPPLES OVER FACE ---
            lt = t - BAR_DUR * 2
            prog = lt / (BAR_DUR * 2)

            # Orbit Voronoi feature points around Mr. Teehee's bright features
            rad_cur = vor_rad * (1.0 - 0.45 * low)
            px_v = vor_anchor_x + np.cos(lt * 2.2 + vor_phase) * rad_cur
            py_v = vor_anchor_y + np.sin(lt * 2.6 + vor_phase) * rad_cur

            f1 = np.full((FB_H, FB_W), 1e9, dtype=np.float32)
            f2 = np.full((FB_H, FB_W), 1e9, dtype=np.float32)
            for k in range(n_vor):
                d = np.sqrt((xx - px_v[k]) ** 2 + (yy - py_v[k]) ** 2)
                closer = d < f1
                f2 = np.where(closer, f1, np.minimum(f2, d))
                f1 = np.where(closer, d, f1)

            caustic = np.clip(np.exp(-((f2 - f1) / 10.0) * 2.0), 0.0, 1.0)[:, :, None]

            # Step 2D Integer Water Ripples
            if low > 0.55 or high > 0.55 or i % 7 == 0:
                rx, ry = int(rng.integers(20, FB_W - 20)), int(rng.integers(20, FB_H - 20))
                water_curr[ry - 3 : ry + 4, rx - 3 : rx + 4] = int(350 + 450 * max(low, high))

            nxt = ((np.roll(water_curr, 1, 0) + np.roll(water_curr, -1, 0) + np.roll(water_curr, 1, 1) + np.roll(water_curr, -1, 1)) >> 1) - water_prev
            nxt -= (nxt >> 5)
            water_prev, water_curr = water_curr, nxt

            x_off = (np.roll(water_curr, -1, 1) - np.roll(water_curr, 1, 1)) >> 4
            y_off = (np.roll(water_curr, -1, 0) - np.roll(water_curr, 1, 0)) >> 4
            sx_i = np.clip(xx_i + x_off, 0, FB_W - 1)
            sy_i = np.clip(yy_i + y_off, 0, FB_H - 1)

            refracted = hero_dithered[sy_i, sx_i].astype(np.float32)
            water_img = refracted * 0.72 + np.array([10.0, 65.0, 145.0]) * 0.28 + caustic * np.array([140.0, 240.0, 255.0]) * 0.65
            tex = bayer_dither_rgb(np.clip(water_img, 0, 255).astype(np.uint8), bayer_01, levels=6)
            frame = bayer_dissolve(tex, hero_dithered, hero_mask, bayer_tiled, prog, low)

        elif t < BAR_DUR * 6:
            # --- CHAPTER 3: LIVE BEAT-SWAYING L-SYSTEM TREES FRAMING & DISSOLVING INTO FACE ---
            lt = t - BAR_DUR * 4
            prog = lt / (BAR_DUR * 2)

            canvas = Image.new("RGB", (FB_W, FB_H), (10, 26, 68))
            draw = ImageDraw.Draw(canvas)
            sway = np.sin(lt * 2.5) * 0.14 + high * 0.22
            spread = 0.36 + 0.32 * low

            def draw_tree(x, y, ang, length, depth):
                if depth <= 0 or length < 2.2:
                    return
                nx = x + np.cos(ang) * length
                ny = y + np.sin(ang) * length
                lum = hero_lum[int(ny) % FB_H, int(nx) % FB_W]
                col = (235, 110, 20) if depth > 3 else (25, int(175 + 75 * lum), int(210 + 45 * lum))
                draw.line([(x, y), (nx, ny)], fill=col, width=max(1, depth // 2))
                draw_tree(nx, ny, ang - spread + sway * 0.3, length * 0.73, depth - 1)
                draw_tree(nx, ny, ang + spread + sway * 0.3, length * 0.73, depth - 1)

            for rx in (44, 115, 205, 276):
                draw_tree(rx, FB_H - 4, -np.pi / 2.0 + sway * 0.2, 34.0, 6)

            tex = bayer_dither_rgb(np.asarray(canvas), bayer_01, levels=6)
            frame = bayer_dissolve(tex, hero_dithered, hero_mask, bayer_tiled, prog, low)

        else:
            # --- CHAPTER 4: LIVE PER-FRAME GRAY-SCOTT CORAL MORPHING INTO MR. TEEHEE ---
            lt = t - BAR_DUR * 6
            prog = min(1.0, lt / (BAR_DUR * 2.2))

            # Spatially modulate feed rate with hero_lum so cells coalesce along her features!
            feed_map = 0.035 + 0.022 * hero_lum * prog
            kill = 0.062 - 0.008 * prog

            for _ in range(5):
                lap_u = (
                    (np.roll(U, 1, 0) + np.roll(U, -1, 0) + np.roll(U, 1, 1) + np.roll(U, -1, 1)) * 0.2
                    + (np.roll(np.roll(U, 1, 0), 1, 1) + np.roll(np.roll(U, 1, 0), -1, 1)
                       + np.roll(np.roll(U, -1, 0), 1, 1) + np.roll(np.roll(U, -1, 0), -1, 1)) * 0.05
                    - U
                )
                lap_v = (
                    (np.roll(V, 1, 0) + np.roll(V, -1, 0) + np.roll(V, 1, 1) + np.roll(V, -1, 1)) * 0.2
                    + (np.roll(np.roll(V, 1, 0), 1, 1) + np.roll(np.roll(V, 1, 0), -1, 1)
                       + np.roll(np.roll(V, -1, 0), 1, 1) + np.roll(np.roll(V, -1, 0), -1, 1)) * 0.05
                    - V
                )
                uvv = U * V * V
                U = np.clip(U + (0.20 * lap_u - uvv + feed_map * (1.0 - U)), 0.0, 1.0)
                V = np.clip(V + (0.10 * lap_v + uvv - (feed_map + kill) * V), 0.0, 1.0)

            v_norm = np.clip(V * 2.8, 0.0, 1.0)[:, :, None]
            coral_img = (
                np.array([8.0, 24.0, 72.0]) * (1.0 - v_norm)
                + np.array([255.0, 110.0, 15.0]) * v_norm
                + (U[:, :, None] * v_norm) * np.array([20.0, 220.0, 255.0]) * 0.7
            )
            tex = bayer_dither_rgb(np.clip(coral_img, 0, 255).astype(np.uint8), bayer_01, levels=6)
            frame = bayer_dissolve(tex, hero_dithered, hero_mask, bayer_tiled, prog, low)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage11.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
