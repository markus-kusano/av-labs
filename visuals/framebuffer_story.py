#!/usr/bin/env python3
"""
Stage 12: Dynamic Moving/Tiled Mr. Teehee + "Pon de Floor" Pixel-Swirl Morph
Mode-13h 320x180 -> 1280x720 nearest-neighbor:
  - Bars 0-2: Moving/orbiting tiled Mr. Teehee + scanline wave + LIC hair + RGB strobe
  - Bars 2-4: Scrolling/zooming tiled mosaic + live orbiting Voronoi caustics + water ripples
  - Bars 4-6: "Pon de Floor" Pixel-Swirl Morph: pixels dissolve into a slithering snake,
              coil & assemble into a gliding Mr. Teehee photo, then swirl-dissolve again!
  - Bars 6-8: Live Gray-Scott coral + pixel-swirl reassembly + RGB ghost echo
"""
import hashlib
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/av-labs/assets/bern-smalllest.png"
HAIR_TEX_PATH = "/home/antigravity/av-labs/out/tex1_lic_hair.png"
OUT_MP4 = "/home/antigravity/av-labs/out/stage12f_coral_tunnel.mp4"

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


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = np.clip((x - edge0) / (edge1 - edge0 + 1e-9), 0.0, 1.0)
    return float(t * t * (3.0 - 2.0 * t))


def main():
    t0 = time.time()
    num_frames, env_low, env_mid, env_high = analyze_audio(WAV_PATH, FPS)
    bayer_01 = make_bayer_8x8()
    bayer_tiled = np.tile(bayer_01, (FB_H // 8 + 1, FB_W // 8 + 1))[:FB_H, :FB_W]

    with open(PNG_PATH, "rb") as f:
        digest = hashlib.sha256(f.read()).digest()
    rng = np.random.default_rng(int.from_bytes(digest[:8], "little"))

    # --- Load Crisp Mr. Teehee Sprite (116x134) & Pixel Cloud for Swirl Morph ---
    spr_w, spr_h = 116, 134
    im_spr = Image.open(PNG_PATH).convert("RGBA").resize((spr_w, spr_h), Image.BILINEAR)
    spr_arr = np.asarray(im_spr)
    spr_rgb = bayer_dither_rgb(spr_arr[:, :, :3], bayer_01, levels=7)
    spr_mask = spr_arr[:, :, 3] > 96

    # Extract relative pixel cloud (rx, ry, rgb) for Pon de Floor pixel-swirl snake!
    py_idx, px_idx = np.where(spr_mask)
    p_rx = (px_idx - spr_w * 0.5).astype(np.float32)
    p_ry = (py_idx - spr_h * 0.5).astype(np.float32)
    p_rgb = spr_rgb[py_idx, px_idx]
    n_pix = len(p_rx)
    # Assign each pixel a normalized index along the snake (0..1) + radial swirl angle
    p_order = np.argsort(p_ry * 0.7 + p_rx * 0.3)
    p_rx, p_ry, p_rgb = p_rx[p_order], p_ry[p_order], p_rgb[p_order]
    p_lag = np.linspace(0.0, 1.35, n_pix, dtype=np.float32)
    p_jitter = rng.normal(0.0, 6.0, size=(n_pix, 2)).astype(np.float32)

    # Compact 54x62 Mr. Teehee head sprite for the front of the Pon de Floor snake
    head_w, head_h = 54, 62
    im_head = Image.open(PNG_PATH).convert("RGBA").resize((head_w, head_h), Image.BILINEAR)
    h_arr = np.asarray(im_head)
    h_rgb_full = bayer_dither_rgb(h_arr[:, :, :3], bayer_01, levels=7)
    h_mask = h_arr[:, :, 3] > 96
    hy_i, hx_i = np.where(h_mask)
    h_rx = (hx_i - head_w * 0.5).astype(np.float32)
    h_ry = (hy_i - head_h * 0.5).astype(np.float32)
    h_rgb = h_rgb_full[hy_i, hx_i]

    # 32x32 Tileable Mr. Teehee pattern for a massively repeating wall (~10x6 faces on 320x180!)
    tile_w, tile_h = 32, 32
    im_tile = Image.open(PNG_PATH).convert("RGBA").resize((26, 30), Image.BILINEAR)
    t_arr = np.asarray(im_tile)
    tile_bg = np.full((tile_h, tile_w, 3), [10, 28, 72], dtype=np.uint8)
    ty0, tx0 = (tile_h - 30) // 2, (tile_w - 26) // 2
    t_mask = t_arr[:, :, 3] > 96
    tile_bg[ty0 : ty0 + 30, tx0 : tx0 + 26][t_mask] = t_arr[:, :, :3][t_mask]
    tile_dither = bayer_dither_rgb(tile_bg, bayer_01, levels=6)

    # Full-screen centered luminance for LIC & Gray-Scott feed modulation
    hero_rgb_full = np.full((FB_H, FB_W, 3), [10, 28, 72], dtype=np.uint8)
    hy0, hx0 = (FB_H - spr_h) // 2, (FB_W - spr_w) // 2
    hero_rgb_full[hy0 : hy0 + spr_h, hx0 : hx0 + spr_w][spr_mask] = spr_rgb[spr_mask]
    hero_lum = (0.299 * hero_rgb_full[:, :, 0] + 0.587 * hero_rgb_full[:, :, 1] + 0.114 * hero_rgb_full[:, :, 2]) / 255.0

    yy, xx = np.mgrid[0:FB_H, 0:FB_W].astype(np.float32)
    yy_i, xx_i = yy.astype(np.int32), xx.astype(np.int32)

    # Ch1 LIC setup
    gx = np.roll(hero_lum, -1, axis=1) - np.roll(hero_lum, 1, axis=1)
    gy = np.roll(hero_lum, -1, axis=0) - np.roll(hero_lum, 1, axis=0)
    lic_src = hero_rgb_full.astype(np.float32) * 0.55 + rng.uniform(0, 255, (FB_H, FB_W, 1)).astype(np.float32) * 0.45

    # Ch2 Voronoi setup
    n_vor = 32
    vor_ax = rng.uniform(30, FB_W - 30, n_vor).astype(np.float32)
    vor_ay = rng.uniform(20, FB_H - 20, n_vor).astype(np.float32)
    vor_phase = rng.uniform(0, 2 * np.pi, n_vor).astype(np.float32)
    water_curr = np.zeros((FB_H, FB_W), dtype=np.int32)
    water_prev = np.zeros((FB_H, FB_W), dtype=np.int32)

    # Load 256x256 LIC hair texture for Chapter 3 trees
    hair_tex = np.asarray(Image.open(HAIR_TEX_PATH).convert("RGB"), dtype=np.uint8)

    # Ch3 Randomized L-System Tree Specs (6 varied trees)
    tree_specs = []
    for tx_base in (26, 78, 134, 192, 248, 296):
        tree_specs.append({
            "x": float(tx_base + rng.uniform(-8, 8)),
            "len": float(rng.uniform(26.0, 39.0)),
            "lean": float(rng.uniform(-0.22, 0.22)),
            "asym": float(rng.uniform(-0.14, 0.14)),
            "phase": float(rng.uniform(0.0, 2.0 * np.pi)),
            "depth": int(rng.choice([6, 7])),
        })

    # Ch4 Live 256x256 Gray-Scott + Polar Tunnel LUTs
    dx_c = xx - FB_W * 0.5
    dy_c = yy - FB_H * 0.5
    r_c = np.sqrt(dx_c * dx_c + dy_c * dy_c) + 1e-4
    ang_c = np.arctan2(dy_c, dx_c)
    dist_lut = ((32.0 * 256.0) / (r_c + 12.0)).astype(np.int32)
    angle_lut = ((ang_c / np.pi) * 128.0).astype(np.int32)

    im_256 = Image.open(PNG_PATH).convert("RGBA").resize((256, 256), Image.BILINEAR)
    bg_256 = Image.new("RGBA", (256, 256), (10, 28, 72, 255))
    arr_256 = np.asarray(Image.alpha_composite(bg_256, im_256).convert("RGB"), dtype=np.float32)
    hero_lum_256 = (0.299 * arr_256[:, :, 0] + 0.587 * arr_256[:, :, 1] + 0.114 * arr_256[:, :, 2]) / 255.0

    U = np.ones((256, 256), dtype=np.float32)
    V = np.zeros((256, 256), dtype=np.float32)
    for sp in rng.choice(256 * 256, size=140):
        sy, sx = sp // 256, sp % 256
        for d_y in (-1, 0, 1):
            for d_x in (-1, 0, 1):
                V[(sy + d_y) % 256, (sx + d_x) % 256] = 0.75
    U -= V * 0.5

    ffmpeg_log = open("/tmp/ffmpeg_stage12.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 12: Dynamic Tiled & Pixel-Swirl Morph)...", flush=True)
    trail_buf = np.zeros((FB_H, FB_W, 3), dtype=np.uint8)
    ch1_shift = 0

    for i in range(num_frames):
        t = i / FPS
        low, mid, high = float(env_low[i]), float(env_mid[i]), float(env_high[i])

        if t < BAR_DUR * 2:
            # --- CHAPTER 1: MOVING/TILED MR. TEEHEE + SCANLINE WOBBLE + LIC HAIR ---
            prog = t / (BAR_DUR * 2)
            # Live LIC background
            rot_ang = t * 1.4 + high * 1.4
            ca, sa = np.cos(rot_ang), np.sin(rot_ang)
            vx = (-gy * ca - gx * sa) + 0.25 * np.sin(yy * 0.06 + t * 2.0)
            vy = (gx * ca - gy * sa) + 0.25 * np.cos(xx * 0.06 - t * 2.0)
            mag = np.sqrt(vx * vx + vy * vy) + 1e-6
            vx /= mag
            vy /= mag
            acc = np.zeros_like(lic_src)
            for sign in (-1.0, 1.0):
                px, py = xx.copy(), yy.copy()
                for _ in range(6):
                    ix = np.mod(np.round(px).astype(np.int32), FB_W)
                    iy = np.mod(np.round(py).astype(np.int32), FB_H)
                    acc += lic_src[iy, ix]
                    px += sign * vx[iy, ix] * 1.6
                    py += sign * vy[iy, ix] * 1.6
            bg_tex = bayer_dither_rgb(np.clip(acc / 12.0, 0, 255).astype(np.uint8), bayer_01, levels=6)

            # Orbiting + scanline-wobbling tiled Mr. Teehee foreground
            scroll_x = int(t * 75)
            scroll_y = int(np.sin(t * 2.4) * 45)
            wobble_x = (np.sin(yy * 0.14 + t * 10.0) * (3.0 + 14.0 * high)).astype(np.int32)
            tx_idx = (xx_i + scroll_x + wobble_x) & 31
            ty_idx = (yy_i + scroll_y) & 31
            tiled_face = tile_dither[ty_idx, tx_idx]

            # Dissolve from LIC hair into moving dense wall of faces
            show_tile = (prog * 1.1 + low * 0.2) > bayer_tiled
            frame = bg_tex.copy()
            frame[show_tile] = tiled_face[show_tile]

            # Plus a hero bouncing Mr. Teehee orbiting around the frame
            ox = int(FB_W * 0.5 - spr_w * 0.5 + np.sin(t * 2.5) * 90)
            oy = int(FB_H * 0.5 - spr_h * 0.5 + np.cos(t * 3.1) * 20)
            ox = max(0, min(FB_W - spr_w, ox))
            oy = max(0, min(FB_H - spr_h, oy))
            frame[oy : oy + spr_h, ox : ox + spr_w][spr_mask] = spr_rgb[spr_mask]

            if low > 0.52 or high > 0.45:
                ch1_shift = (ch1_shift + 1) % 3
                frame = np.roll(frame, ch1_shift, axis=2)

        elif t < BAR_DUR * 4:
            # --- CHAPTER 2: ZOOMING/SHEARING DENSE TILED WALL + VORONOI CAUSTICS + WATER RIPPLES ---
            lt = t - BAR_DUR * 2
            zoom = 1.0 + 0.35 * np.sin(lt * 2.2) - 0.20 * low
            shear = np.sin(lt * 1.8) * 0.35
            mx = ((xx - FB_W * 0.5) * zoom + (yy - FB_H * 0.5) * shear + lt * 65).astype(np.int32) & 31
            my = ((yy - FB_H * 0.5) * zoom + lt * 40).astype(np.int32) & 31
            mosaic = tile_dither[my, mx]

            # Orbiting Voronoi caustics
            px_v = vor_ax + np.cos(lt * 2.5 + vor_phase) * (20.0 + 12.0 * low)
            py_v = vor_ay + np.sin(lt * 2.9 + vor_phase) * (16.0 + 10.0 * high)
            f1 = np.full((FB_H, FB_W), 1e9, dtype=np.float32)
            f2 = np.full((FB_H, FB_W), 1e9, dtype=np.float32)
            for k in range(n_vor):
                d = np.sqrt((xx - px_v[k]) ** 2 + (yy - py_v[k]) ** 2)
                closer = d < f1
                f2 = np.where(closer, f1, np.minimum(f2, d))
                f1 = np.where(closer, d, f1)
            caustic = np.clip(np.exp(-((f2 - f1) / 10.0) * 2.0), 0.0, 1.0)[:, :, None]

            # 2D Water Ripples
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

            water_img = mosaic[sy_i, sx_i].astype(np.float32) * 0.80 + caustic * np.array([140.0, 240.0, 255.0]) * 0.70
            frame = bayer_dither_rgb(np.clip(water_img, 0, 255).astype(np.uint8), bayer_01, levels=6)

        elif t < BAR_DUR * 6:
            # --- CHAPTER 3: "PON DE FLOOR" PIXEL-SWIRL SNAKE MORPH OVER L-SYSTEM TREES ---
            lt = t - BAR_DUR * 4
            prog = lt / (BAR_DUR * 2) # 0..1 over 2 bars (3.75s)

            # Live beat-swaying L-system trees textured with tex1_lic_hair.png + hanging hair tendrils
            mask_trunk = Image.new("L", (FB_W, FB_H), 0)
            mask_leaves = Image.new("L", (FB_W, FB_H), 0)
            draw_t = ImageDraw.Draw(mask_trunk)
            draw_l = ImageDraw.Draw(mask_leaves)

            sway = np.sin(lt * 2.5) * 0.14 + high * 0.22
            spread = 0.36 + 0.32 * low

            def draw_tree(x, y, ang, length, depth, asym, sway_local):
                if depth <= 0 or length < 2.0:
                    return
                nx = x + np.cos(ang) * length
                ny = y + np.sin(ang) * length
                if depth > 2:
                    draw_t.line([(x, y), (nx, ny)], fill=255, width=max(2, depth))
                else:
                    draw_l.line([(x, y), (nx, ny)], fill=255, width=2)

                # Dense leaf canopy + hanging hair tendrils on outer branches
                if depth <= 2:
                    for lx_off, ly_off in ((-2, -1), (2, -1), (0, 2), (-1, 1)):
                        draw_l.rectangle([nx + lx_off - 2, ny + ly_off - 2, nx + lx_off + 2, ny + ly_off + 2], fill=255)
                    # Hanging willow-like hair strand swaying downward
                    hx_end = nx + np.sin(lt * 4.2 + nx * 0.1) * (3.0 + 4.0 * high)
                    hy_end = ny + 7.0 + 3.0 * low
                    draw_l.line([(nx, ny), (hx_end, hy_end)], fill=255, width=1)

                draw_tree(nx, ny, ang - spread + asym + sway_local * 0.3, length * 0.74, depth - 1, asym, sway_local)
                draw_tree(nx, ny, ang + spread + asym + sway_local * 0.3, length * 0.74, depth - 1, asym, sway_local)
                if depth == 3:
                    draw_tree(nx, ny, ang + sway_local * 0.2, length * 0.68, depth - 1, asym, sway_local)

            for ts in tree_specs:
                sway_local = np.sin(lt * 2.5 + ts["phase"]) * 0.14 + high * 0.22
                draw_tree(ts["x"], FB_H - 4, -np.pi / 2.0 + ts["lean"] + sway_local * 0.2, ts["len"], ts["depth"], ts["asym"], sway_local)

            # Map scrolling/swaying hair_tex onto both trunks and leafy tendrils!
            h_scroll_x = int(np.sin(lt * 1.8) * 18)
            h_scroll_y = int(lt * 22)
            sampled_hair = hair_tex[(yy_i + h_scroll_y) & 255, (xx_i + h_scroll_x) & 255]

            t_mask_arr = np.asarray(mask_trunk) > 128
            l_mask_arr = np.asarray(mask_leaves) > 128

            canvas_arr = np.full((FB_H, FB_W, 3), [10, 26, 68], dtype=np.uint8)
            # Trunks/branches get rich warm-tinted LIC hair
            canvas_arr[t_mask_arr] = np.clip(
                sampled_hair[t_mask_arr].astype(np.float32) * 0.75 + np.array([210.0, 105.0, 25.0]) * 0.30,
                0, 255
            ).astype(np.uint8)
            # Leaves & hanging tendrils get crisp cyan/bright LIC hair
            canvas_arr[l_mask_arr] = np.clip(
                sampled_hair[l_mask_arr].astype(np.float32) * 0.78 + np.array([30.0, 210.0, 255.0]) * 0.28,
                0, 255
            ).astype(np.uint8)

            bg_trees = bayer_dither_rgb(canvas_arr, bayer_01, levels=6)
            # Blend phosphor trail from previous frame's swirling pixels
            frame = np.clip(bg_trees.astype(np.int32) + (trail_buf.astype(np.int32) >> 1), 0, 255).astype(np.uint8)

            # Continuous Pon de Floor Pixel-Swirl Snake + Distorted Mr. Teehee Head at the Front!
            st = lt * 2.6 - p_lag
            sn_x = FB_W * 0.5 + np.sin(st * 1.9) * 120.0 + np.cos(st * 4.3) * 26.0 + p_jitter[:, 0]
            sn_y = FB_H * 0.5 + np.cos(st * 1.5) * 58.0 + np.sin(st * 3.7) * 16.0 + p_jitter[:, 1]

            cur_x = np.round(sn_x).astype(np.int32)
            cur_y = np.round(sn_y).astype(np.int32)
            valid = (cur_x >= 0) & (cur_x < FB_W) & (cur_y >= 0) & (cur_y < FB_H)

            # Distorted Mr. Teehee head anchored at the leading tip of the snake (p_lag == 0)
            st0 = lt * 2.6
            hx0 = FB_W * 0.5 + np.sin(st0 * 1.9) * 120.0 + np.cos(st0 * 4.3) * 26.0
            hy0 = FB_H * 0.5 + np.cos(st0 * 1.5) * 58.0 + np.sin(st0 * 3.7) * 16.0

            # Dynamic squash-and-stretch + tilt + horizontal sine-wave wobble
            sx_h = 1.0 + 0.24 * low
            sy_h = 1.0 - 0.14 * low + 0.18 * high
            ang_h = np.sin(lt * 3.8) * 0.35 + 0.25 * high
            ca_h, sa_h = np.cos(ang_h), np.sin(ang_h)

            w_rx = h_rx * sx_h + np.sin(h_ry * 0.24 + lt * 14.0) * (2.2 + 4.5 * high)
            w_ry = h_ry * sy_h
            head_px = np.round(hx0 + (w_rx * ca_h - w_ry * sa_h)).astype(np.int32)
            head_py = np.round(hy0 + (w_rx * sa_h + w_ry * ca_h)).astype(np.int32)
            h_valid = (head_px >= 0) & (head_px < FB_W) & (head_py >= 0) & (head_py < FB_H)

            trail_buf.fill(0)
            trail_buf[cur_y[valid], cur_x[valid]] = p_rgb[valid]
            frame[cur_y[valid], cur_x[valid]] = p_rgb[valid]
            frame[head_py[h_valid], head_px[h_valid]] = h_rgb[h_valid]

        else:
            # --- CHAPTER 4: LIVE ADVECTED GRAY-SCOTT CORAL IN POLAR TUNNEL + SWIRL REASSEMBLY ---
            lt = t - BAR_DUR * 6
            prog = min(1.0, lt / (BAR_DUR * 2.2))

            # Undulating / swirling fluid advection on 256x256 tile
            sx_wave = np.round(np.sin(np.arange(256) * 0.06 + lt * 3.2) * (1.0 + 2.0 * low)).astype(np.int32)
            for row_i in range(256):
                if sx_wave[row_i] != 0:
                    U[row_i] = np.roll(U[row_i], sx_wave[row_i])
                    V[row_i] = np.roll(V[row_i], sx_wave[row_i])
            dy_shift = int(round(np.cos(lt * 2.1) * (1.0 + 1.5 * high)))
            if dy_shift != 0:
                U = np.roll(U, dy_shift, axis=0)
                V = np.roll(V, dy_shift, axis=0)

            feed_map = 0.035 + 0.020 * hero_lum_256 * prog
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
            coral_tile = bayer_dither_rgb(np.clip(coral_img, 0, 255).astype(np.uint8), bayer_01, levels=6)

            # Map live coral tile through the Polar Tunnel LUT!
            tu = (dist_lut + int(lt * 150 + low * 40)) & 255
            tv = (angle_lut + int(np.cos(lt * 2.4) * 70 + high * 45)) & 255
            frame = coral_tile[tu, tv].copy()
            if high > 0.55:
                frame = np.roll(frame, 1, axis=2)

            # Swirl pixels from coral edges into gliding Mr. Teehee + RGB ghost echo
            assemble = smoothstep(0.15, 0.65, prog) * (1.0 - smoothstep(0.80, 1.0, prog) * 0.7)
            cx = FB_W * 0.5 + np.cos(lt * 1.9) * 70.0
            cy = FB_H * 0.5 + np.sin(lt * 2.3) * 18.0
            st = lt * 2.4 - p_lag
            sn_x = FB_W * 0.5 + np.cos(st * 2.2) * 130.0
            sn_y = FB_H * 0.5 + np.sin(st * 1.8) * 68.0
            cur_x = np.round(sn_x * (1.0 - assemble) + (cx + p_rx) * assemble).astype(np.int32)
            cur_y = np.round(sn_y * (1.0 - assemble) + (cy + p_ry) * assemble).astype(np.int32)
            valid = (cur_x >= 0) & (cur_x < FB_W) & (cur_y >= 0) & (cur_y < FB_H)
            frame[cur_y[valid], cur_x[valid]] = p_rgb[valid]

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage12.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
