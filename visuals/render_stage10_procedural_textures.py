#!/usr/bin/env python3
"""
Stage 10: Procedural Texture Lab Seeded by Mr. Teehee (bern-smalllest.png)
Generates 4 seamless 256x256 Bayer-dithered textures derived from bern-smalllest.png
(via SHA-256 PRNG entropy, 2D FFT spectrum, Sobel vector fields, & pixel attractors)
and showcases them in our 320x180 -> 1280x720 Mode-13h framebuffer demo:
  - Bars 0-2: LIC Hair / Fur (Sobel tangent streamlines) in Polar Tunnel
  - Bars 2-4: Toroidal Voronoi Caustic Water in 2D Integer Water Ripples
  - Bars 4-6: Worley Bark + Space-Colonization / L-System Trees in Rotozoomer
  - Bars 6-8: 2D FFT Magnitude + Gray-Scott Coral in Palette-Cycled Tunnel
"""
import hashlib
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/av-labs/assets/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/av-labs/out/stage10c_dense_coral_spots.mp4"
OUT_DIR = "/home/antigravity/av-labs/out"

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
    h, w, _ = img_rgb.shape
    tiled = np.tile(bayer, (h // 8 + 1, w // 8 + 1))[:h, :w, None]
    step = 255.0 / (levels - 1)
    dithered = img_rgb.astype(np.float32) + tiled * step
    quant = np.round(np.clip(dithered, 0, 255) / step) * step
    return np.clip(quant, 0, 255).astype(np.uint8)


# --- PROCEDURAL TEXTURE 1: LINE INTEGRAL CONVOLUTION (LIC) HAIR / FUR ---
def gen_lic_hair(face_rgb: np.ndarray, face_lum: np.ndarray, rng: np.random.Generator, bayer: np.ndarray) -> np.ndarray:
    """
    Uses Sobel tangent field of Mr. Teehee's face + curl perturbation to smear
    SHA-256-seeded noise & face colors into silky directional hair/fur.
    """
    h, w = 256, 256
    # Sobel gradients
    gx = np.roll(face_lum, -1, axis=1) - np.roll(face_lum, 1, axis=1)
    gy = np.roll(face_lum, -1, axis=0) - np.roll(face_lum, 1, axis=0)
    # Tangent vector (-gy, gx) + gentle curl swirl
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / 256.0
    vx = -gy + 0.15 * np.sin(yy * 2.0 * np.pi * 3.0)
    vy = gx + 0.15 * np.cos(xx * 2.0 * np.pi * 3.0)
    mag = np.sqrt(vx * vx + vy * vy) + 1e-6
    vx /= mag
    vy /= mag

    # Base noise + Mr. Teehee RGB
    noise = rng.uniform(0.0, 255.0, size=(h, w, 1)).astype(np.float32)
    src = face_rgb.astype(np.float32) * 0.55 + noise * 0.45

    acc = np.zeros_like(src)
    # Forward & backward streamline integration (18 steps)
    for sign in (-1.0, 1.0):
        px, py = xx * 256.0, yy * 256.0
        for _ in range(9):
            ix = np.mod(np.round(px).astype(np.int32), w)
            iy = np.mod(np.round(py).astype(np.int32), h)
            acc += src[iy, ix]
            px += sign * vx[iy, ix] * 1.4
            py += sign * vy[iy, ix] * 1.4

    lic = np.clip(acc / 18.0, 0, 255).astype(np.uint8)
    return bayer_dither_rgb(lic, bayer, levels=6)


# --- PROCEDURAL TEXTURE 2: TOROIDAL VORONOI CAUSTIC WATER ---
def gen_voronoi_water(face_rgb: np.ndarray, face_lum: np.ndarray, rng: np.random.Generator, bayer: np.ndarray) -> np.ndarray:
    """
    Samples 48 Voronoi feature points weighted by Mr. Teehee's bright pixels,
    computes toroidal F2 - F1 water caustics in Frutiger cyan/blue.
    """
    h, w = 256, 256
    probs = (face_lum.ravel() + 0.05)
    probs /= probs.sum()
    chosen = rng.choice(h * w, size=48, p=probs)
    pts_y = (chosen // w).astype(np.float32)
    pts_x = (chosen % w).astype(np.float32)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    f1 = np.full((h, w), 1e9, dtype=np.float32)
    f2 = np.full((h, w), 1e9, dtype=np.float32)

    for px, py in zip(pts_x, pts_y):
        # Toroidal wrap distance
        dx = np.abs(xx - px)
        dx = np.minimum(dx, w - dx)
        dy = np.abs(yy - py)
        dy = np.minimum(dy, h - dy)
        d = np.sqrt(dx * dx + dy * dy)
        closer1 = d < f1
        f2 = np.where(closer1, f1, np.minimum(f2, d))
        f1 = np.where(closer1, d, f1)

    caustic = np.exp(-((f2 - f1) / 14.0) * 2.2)
    caustic = np.clip(caustic, 0.0, 1.0)[:, :, None]

    # Blend submerged Mr. Teehee + deep ocean blue + bright cyan caustics
    water_col = np.array([10.0, 75.0, 165.0], dtype=np.float32)
    caustic_col = np.array([155.0, 245.0, 255.0], dtype=np.float32)
    img = face_rgb.astype(np.float32) * 0.40 + water_col * 0.60 + caustic * caustic_col * 0.85
    return bayer_dither_rgb(np.clip(img, 0, 255).astype(np.uint8), bayer, levels=6)


# --- PROCEDURAL TEXTURE 3: WORLEY BARK + L-SYSTEM / SPACE-COLONIZATION TREES ---
def gen_lsystem_trees(face_lum: np.ndarray, rng: np.random.Generator, bayer: np.ndarray) -> np.ndarray:
    """
    Stretched Worley noise bark background + recursive L-system fractal trees
    whose branch angles & colors are seeded from Mr. Teehee's luminance.
    """
    h, w = 256, 256
    # Stretched Worley bark (4x horizontal frequency)
    n_pts = 40
    bx = rng.uniform(0, w, n_pts)
    by = rng.uniform(0, h, n_pts)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    f1 = np.full((h, w), 1e9, dtype=np.float32)
    for px, py in zip(bx, by):
        dx = np.minimum(np.abs(xx - px), w - np.abs(xx - px)) * 3.5
        dy = np.minimum(np.abs(yy - py), h - np.abs(yy - py)) * 0.7
        f1 = np.minimum(f1, np.sqrt(dx * dx + dy * dy))

    bark_v = np.clip(f1 / 60.0, 0.0, 1.0)[:, :, None]
    bg = bark_v * np.array([45.0, 26.0, 18.0], dtype=np.float32) + np.array([12.0, 22.0, 38.0], dtype=np.float32)
    canvas = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(canvas)

    def draw_branch(x, y, angle, length, depth):
        if depth <= 0 or length < 2.5:
            return
        nx = x + np.cos(angle) * length
        ny = y + np.sin(angle) * length
        # Sample Mr. Teehee luminance at branch tip to perturb color & split!
        lum = face_lum[int(ny) % h, int(nx) % w]
        if depth > 3:
            col = (220, 105, 20) # Frutiger orange trunk/branches
        else:
            col = (30, int(170 + 80 * lum), int(210 + 45 * lum)) # Electric cyan/emerald leaves
        draw.line([(x, y), (nx, ny)], fill=col, width=max(1, depth // 2))
        spread = 0.38 + 0.35 * lum
        draw_branch(nx, ny, angle - spread, length * 0.74, depth - 1)
        draw_branch(nx, ny, angle + spread, length * 0.74, depth - 1)

    # Grow 3 tiled fractal trees
    for root_x in (50, 128, 206):
        draw_branch(root_x, 250, -np.pi / 2.0 + rng.uniform(-0.1, 0.1), 46.0, 7)

    return bayer_dither_rgb(np.asarray(canvas), bayer, levels=6)


# --- PROCEDURAL TEXTURE 4: 2D FFT SPECTRUM + GRAY-SCOTT REACTION-DIFFUSION CORAL ---
def gen_fft_coral(face_lum: np.ndarray, rng: np.random.Generator, bayer: np.ndarray) -> np.ndarray:
    """
    Preserves Mr. Teehee's 2D Fourier magnitude while scrambling phase,
    then evolves 220 steps of Gray-Scott Reaction-Diffusion into a coral/marble tile.
    """
    f2 = np.fft.fft2(face_lum)
    mag = np.abs(f2)
    rand_phase = rng.uniform(-np.pi, np.pi, size=face_lum.shape)
    # Keep 25% original phase so subtle facial structure ghosts through
    orig_phase = np.angle(f2)
    mixed_phase = orig_phase * 0.25 + rand_phase * 0.75
    scrambled = np.real(np.fft.ifft2(mag * np.exp(1j * mixed_phase)))
    scrambled = (scrambled - scrambled.min()) / (scrambled.max() - scrambled.min() + 1e-6)

    U = np.ones((256, 256), dtype=np.float32)
    V = np.zeros((256, 256), dtype=np.float32)

    # Seed ~140 small 3x3 cell nuclei across the tile, biased by the FFT-scrambled Mr. Teehee field
    probs = (scrambled.ravel() ** 2) + 0.05
    probs /= probs.sum()
    seed_idx = rng.choice(256 * 256, size=140, p=probs)
    for idx_s in seed_idx:
        sy, sx = idx_s // 256, idx_s % 256
        for dy in (-1, 0, 1):
            for dx_s in (-1, 0, 1):
                V[(sy + dy) % 256, (sx + dx_s) % 256] = 0.75
    U -= V * 0.5

    # Classic Pearson mitosis-spots regime (f=0.035, k=0.062) over 360 steps
    feed, kill = 0.035, 0.062
    for _ in range(360):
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
        U = np.clip(U + (0.20 * lap_u - uvv + feed * (1.0 - U)), 0.0, 1.0)
        V = np.clip(V + (0.10 * lap_v + uvv - (feed + kill) * V), 0.0, 1.0)

    # Map (U, V) to Frutiger orange & electric cyan coral spots
    v_norm = np.clip(V * 2.8, 0.0, 1.0)[:, :, None]
    col_bg = np.array([8.0, 24.0, 72.0], dtype=np.float32)
    col_coral = np.array([255.0, 110.0, 15.0], dtype=np.float32)
    col_rim = np.array([20.0, 220.0, 255.0], dtype=np.float32)
    img = col_bg * (1.0 - v_norm) + col_coral * v_norm + (U[:, :, None] * v_norm) * col_rim * 0.7
    return bayer_dither_rgb(np.clip(img, 0, 255).astype(np.uint8), bayer, levels=6)


def main():
    t0 = time.time()
    num_frames, env_low, env_mid, env_high = analyze_audio(WAV_PATH, FPS)
    bayer = make_bayer_8x8()

    # Derive deterministic PRNG entropy directly from bern-smalllest.png bytes!
    with open(PNG_PATH, "rb") as f:
        digest = hashlib.sha256(f.read()).digest()
    seed_int = int.from_bytes(digest[:8], "little")
    rng = np.random.default_rng(seed_int)
    print(f"Seeded PRNG from bern-smalllest.png SHA-256: {digest.hex()[:16]}...", flush=True)

    # Prepare 256x256 base face arrays
    im = Image.open(PNG_PATH).convert("RGBA").resize((256, 256), Image.BILINEAR)
    bg = Image.new("RGBA", (256, 256), (10, 28, 70, 255))
    comp = Image.alpha_composite(bg, im).convert("RGB")
    face_rgb = np.asarray(comp, dtype=np.uint8)
    face_lum = (0.299 * face_rgb[:, :, 0] + 0.587 * face_rgb[:, :, 1] + 0.114 * face_rgb[:, :, 2]) / 255.0

    print("Generating 4 procedural 256x256 textures...", flush=True)
    tex1_hair = gen_lic_hair(face_rgb, face_lum, rng, bayer)
    tex2_water = gen_voronoi_water(face_rgb, face_lum, rng, bayer)
    tex3_trees = gen_lsystem_trees(face_lum, rng, bayer)
    tex4_coral = gen_fft_coral(face_lum, rng, bayer)

    # Save individual PNGs for inspection
    Image.fromarray(tex1_hair).save(f"{OUT_DIR}/tex1_lic_hair.png")
    Image.fromarray(tex2_water).save(f"{OUT_DIR}/tex2_voronoi_water.png")
    Image.fromarray(tex3_trees).save(f"{OUT_DIR}/tex3_lsystem_trees.png")
    Image.fromarray(tex4_coral).save(f"{OUT_DIR}/tex4_fft_coral.png")

    # Precompute 2x-sized Polar LUTs (360x640) so tunnel center can wobble spatially!
    ly, lx = np.mgrid[0 : FB_H * 2, 0 : FB_W * 2]
    ldx = lx.astype(np.float32) - FB_W
    ldy = ly.astype(np.float32) - FB_H
    lr = np.sqrt(ldx * ldx + ldy * ldy) + 1e-4
    lang = np.arctan2(ldy, ldx)
    dist_lut_2x = ((32.0 * 256.0) / (lr + 12.0)).astype(np.int32)
    angle_lut_2x = ((lang / np.pi) * 128.0).astype(np.int32)

    yy, xx = np.mgrid[0:FB_H, 0:FB_W]
    dx = xx.astype(np.float32) - FB_W * 0.5
    dy = yy.astype(np.float32) - FB_H * 0.5
    dist_lut = dist_lut_2x[FB_H // 2 : FB_H // 2 + FB_H, FB_W // 2 : FB_W // 2 + FB_W]
    angle_lut = angle_lut_2x[FB_H // 2 : FB_H // 2 + FB_H, FB_W // 2 : FB_W // 2 + FB_W]

    water_curr = np.zeros((FB_H, FB_W), dtype=np.int32)
    water_prev = np.zeros((FB_H, FB_W), dtype=np.int32)
    water_bg = tex2_water[yy % 256, xx % 256]

    ffmpeg_log = open("/tmp/ffmpeg_stage10b.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 10B: Dramatic Bars 0-2 Strobe + Wobble)...", flush=True)
    ch1_shift = 0
    for i in range(num_frames):
        t = i / FPS
        low, mid, high = float(env_low[i]), float(env_mid[i]), float(env_high[i])

        if t < BAR_DUR * 2:
            # Chapter 1: LIC Hair / Fur in Wobbly Polar Tunnel + Dramatic Palette Strobe
            ox = int(FB_W * 0.5 + np.sin(t * 2.8) * 55)
            oy = int(FB_H * 0.5 + np.cos(t * 2.1) * 32)
            dl = dist_lut_2x[oy : oy + FB_H, ox : ox + FB_W]
            al = angle_lut_2x[oy : oy + FB_H, ox : ox + FB_W]

            u = (dl + int(t * 150 + low * 45)) & 255
            v = (al + int(np.sin(t * 2.4) * 65 + high * 45)) & 255
            frame = tex1_hair[u, v].copy()

            # Dramatic RGB channel rotation + beat-triggered solarization/invert strobe
            if low > 0.45 or high > 0.35 or (i % 4 == 0):
                ch1_shift = (ch1_shift + 1) % 3
            frame = np.roll(frame, ch1_shift, axis=2)
            if low > 0.65 or high > 0.52:
                frame = (255 - frame) # High-contrast invert strobe on kicks/blurbs!

        elif t < BAR_DUR * 4:
            # Chapter 2: Voronoi Caustic Water in 2D Integer Water Ripples
            if low > 0.55 or high > 0.55 or i % 7 == 0:
                rx = int(rng.integers(20, FB_W - 20))
                ry = int(rng.integers(20, FB_H - 20))
                water_curr[ry - 3 : ry + 4, rx - 3 : rx + 4] = int(380 + 500 * max(low, high))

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

            x_off = (np.roll(water_curr, -1, axis=1) - np.roll(water_curr, 1, axis=1)) >> 4
            y_off = (np.roll(water_curr, -1, axis=0) - np.roll(water_curr, 1, axis=0)) >> 4
            sx_idx = np.clip(xx + x_off, 0, FB_W - 1)
            sy_idx = np.clip(yy + y_off, 0, FB_H - 1)
            frame = water_bg[sy_idx, sx_idx].copy()
            crest = np.clip(water_curr >> 3, 0, 85).astype(np.uint8)
            frame = np.clip(frame.astype(np.int32) + crest[:, :, None], 0, 255).astype(np.uint8)

        elif t < BAR_DUR * 6:
            # Chapter 3: L-System Trees + Worley Bark in Affine Rotozoomer
            lt = t - BAR_DUR * 4
            ang_rz = lt * 1.4 + high * 0.45
            zoom = 1.15 + 0.55 * np.sin(lt * 2.2) - 0.30 * low
            ca, sa = np.cos(ang_rz) * zoom, np.sin(ang_rz) * zoom
            ru = (dx * ca - dy * sa + lt * 80).astype(np.int32) & 255
            rv = (dx * sa + dy * ca + lt * 55).astype(np.int32) & 255
            frame = tex3_trees[rv, ru]

        else:
            # Chapter 4: 2D FFT + Gray-Scott Coral in Palette-Cycled Tunnel
            lt = t - BAR_DUR * 6
            u = (dist_lut + int(lt * 150 + low * 40)) & 255
            v = (angle_lut + int(np.cos(lt * 2.4) * 70 + high * 45)) & 255
            frame = tex4_coral[u, v].copy()
            # Beat-synced RGB channel rotation / palette shift
            if high > 0.55:
                frame = np.roll(frame, 1, axis=2)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage10.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
