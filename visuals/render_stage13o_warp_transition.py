#!/usr/bin/env python3
"""
Stage 13O: Half-Pipe Finale + Warp Portal Transition!
- Keeps all of Stage 13N's mustard oil spirals, bomb-ring gates, cherry-hat moon,
  and trance saw stabs audio.
- Starting at t=11.8s, the end of the half-pipe rushes into view, opening onto
  starry pastel space where a giant spinning Warp Ring / Portal awaits.
- At t=13.95s, Mr. Teehee leaps off the end of the half-pipe into the portal,
  shrinking into a burst of starlight and a warp flash ready for the next lab!
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage14_c_trance_saw_stabs.wav"
RUN_SHEET_PATH = "/home/antigravity/av-labs/assets/teehee_straight_rear_sheet.jpg"
JUMP_SHEET_PATH = "/home/antigravity/av-labs/assets/teehee_jump_sheet.jpg"
MOON_SHEET_PATH = "/home/antigravity/av-labs/assets/teehee_moon_hat_sheet.jpg"
OIL_SHEET_PATH = "/home/antigravity/av-labs/assets/mustard_oil_sheet.jpg"
OUT_MP4 = "/home/antigravity/av-labs/out/stage13o_warp_transition.mp4"

FB_W, FB_H = 320, 180
OUT_W, OUT_H = 1280, 720
FPS = 30
BPM = 136.0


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
    high_raw = np.zeros(num_frames)
    low_mask = (freqs >= 25) & (freqs <= 125)
    high_mask = (freqs >= 1400) & (freqs <= 5500)

    for i in range(num_frames):
        center = int((i / fps) * sr)
        start = max(0, center - win_size // 2)
        chunk = mono[start : start + win_size]
        if len(chunk) < win_size:
            chunk = np.pad(chunk, (0, win_size - len(chunk)))
        spec = np.abs(np.fft.rfft(chunk * window))
        low_raw[i] = np.sqrt(np.mean(spec[low_mask] ** 2))
        high_raw[i] = np.sqrt(np.mean(spec[high_mask] ** 2))

    def smooth_norm(arr, attack=0.75, release=0.25):
        arr = arr / (np.percentile(arr, 98) + 1e-9)
        arr = np.clip(arr, 0.0, 1.2)
        out = np.zeros_like(arr)
        val = 0.0
        for idx, x in enumerate(arr):
            coeff = attack if x > val else release
            val = val + coeff * (x - val)
            out[idx] = val
        return np.clip(out, 0.0, 1.0)

    return num_frames, smooth_norm(low_raw, 0.80, 0.28), smooth_norm(high_raw, 0.88, 0.32)


def chroma_extract(crop: Image.Image, target_w: int, target_h: int, green_thresh: int = 24) -> Image.Image:
    arr = np.asarray(crop.convert("RGB")).copy()
    r = arr[:, :, 0].astype(np.int32)
    g = arr[:, :, 1].astype(np.int32)
    b = arr[:, :, 2].astype(np.int32)

    bg = (g > 95) & (g - np.maximum(r, b) > green_thresh)
    fg = ~bg
    ys, xs = np.where(fg)
    x0, x1 = xs.min(), xs.max() + 1
    y0, y1 = ys.min(), ys.max() + 1

    spill = fg & (g > np.maximum(r, b) + 4)
    arr[:, :, 1] = np.where(spill, np.maximum(r, b), g).astype(np.uint8)

    rgba = np.dstack([arr, (fg * 255).astype(np.uint8)])[y0:y1, x0:x1]
    return Image.fromarray(rgba, "RGBA").resize((target_w, target_h), Image.NEAREST)


def blit_rgba_transformed(
    frame: np.ndarray,
    spr_im: Image.Image,
    cx: float,
    cy: float,
    angle_rad: float,
    scale: float = 1.0,
    anchor_bottom: bool = False,
):
    w, h = spr_im.size
    sw = max(2, int(round(w * scale)))
    sh = max(2, int(round(h * scale)))
    scaled = spr_im.resize((sw, sh), Image.NEAREST) if (sw != w or sh != h) else spr_im

    if anchor_bottom:
        canvas = Image.new("RGBA", (sw, sh * 2), (0, 0, 0, 0))
        canvas.paste(scaled, (0, 0))
        rot_im = canvas.rotate(-np.degrees(angle_rad), resample=Image.NEAREST, expand=True)
    else:
        rot_im = scaled.rotate(-np.degrees(angle_rad), resample=Image.NEAREST, expand=True)

    arr = np.asarray(rot_im)
    rh, rw = arr.shape[:2]
    x0 = int(round(cx - rw * 0.5))
    y0 = int(round(cy - rh * 0.5))
    x1, y1 = x0 + rw, y0 + rh

    fx0, fy0 = max(0, x0), max(0, y0)
    fx1, fy1 = min(FB_W, x1), min(FB_H, y1)
    if fx0 >= fx1 or fy0 >= fy1:
        return

    sx0, sy0 = fx0 - x0, fy0 - y0
    sx1, sy1 = sx0 + (fx1 - fx0), sy0 + (fy1 - fy0)
    mask = arr[sy0:sy1, sx0:sx1, 3] > 128
    frame[fy0:fy1, fx0:fx1][mask] = arr[sy0:sy1, sx0:sx1, :3][mask]


def load_run_cycle_sprites(sheet_path: str, target_w: int = 44, target_h: int = 58):
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 4
    f0 = chroma_extract(im.crop((0, 0, fw, im.size[1])), target_w, target_h)
    f1 = chroma_extract(im.crop((fw, 0, 2 * fw, im.size[1])), target_w, target_h)
    f2 = f0.transpose(Image.FLIP_LEFT_RIGHT)
    f3 = f1.transpose(Image.FLIP_LEFT_RIGHT)
    return [f0, f1, f2, f3]


def load_jump_sprites(sheet_path: str):
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 2
    j0 = chroma_extract(im.crop((0, 0, fw, im.size[1])), 52, 48)
    j1 = chroma_extract(im.crop((fw, 0, 2 * fw, im.size[1])), 60, 56)
    j1_flip = j1.transpose(Image.FLIP_LEFT_RIGHT)
    return {"tuck": j0, "leap_r": j1, "leap_l": j1_flip}


def load_moon_sprites(sheet_path: str, target_w: int = 48, target_h: int = 53):
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 4
    return [
        chroma_extract(im.crop((idx * fw, 0, (idx + 1) * fw, im.size[1])), target_w, target_h, green_thresh=16)
        for idx in range(4)
    ]


def load_mustard_oil_sprites(sheet_path: str, target_w: int = 18, target_h: int = 26):
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 4
    frames = []
    for idx in range(4):
        spr = chroma_extract(im.crop((idx * fw, 0, (idx + 1) * fw, im.size[1])), target_w, target_h, green_thresh=20)
        arr = np.asarray(spr)
        frames.append((arr[:, :, :3].copy(), arr[:, :, 3] > 128))
    f0, f1, f2, f3 = frames
    f2_flip = (f2[0][:, ::-1].copy(), f2[1][:, ::-1].copy())
    f1_flip = (f1[0][:, ::-1].copy(), f1[1][:, ::-1].copy())
    return [f0, f1, f2, f2_flip, f3, f1_flip]


def make_bomb_sprite(size: int = 22, flash: bool = False):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = size // 2
    spike_col = (225, 210, 235, 255)
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)]:
        dist = 9 if (dx == 0 or dy == 0) else 7
        d.line([(c, c), (c + dx * dist, c + dy * dist)], fill=spike_col, width=2)
    d.ellipse([c - 6, c - 6, c + 6, c + 6], fill=(52, 34, 64, 255), outline=(28, 16, 38, 255))
    d.rectangle([c - 4, c - 4, c - 2, c - 2], fill=(165, 135, 185, 255))
    core_col = (255, 210, 90, 255) if flash else (245, 55, 85, 255)
    d.ellipse([c - 2, c - 2, c + 2, c + 2], fill=core_col)
    arr = np.asarray(im)
    return arr[:, :, :3].copy(), (arr[:, :, 3] > 128)


def make_pipe_sphere_sprite(size: int = 24, variant: int = 0):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if variant == 0:
        outer, mid, hi = (195, 115, 55, 255), (255, 205, 95, 255), (255, 250, 215, 255)
    else:
        outer, mid, hi = (175, 65, 125, 255), (255, 135, 190, 255), (255, 230, 245, 255)
    d.ellipse([1, 1, size - 2, size - 2], fill=outer)
    d.ellipse([2, 2, size - 4, size - 4], fill=mid)
    d.ellipse([5, 5, size // 2 + 1, size // 2 + 1], fill=hi)
    arr = np.asarray(im)
    return arr[:, :, :3].copy(), (arr[:, :, 3] > 128)


def blit_sprite(
    frame: np.ndarray,
    spr_rgb: np.ndarray,
    spr_mask: np.ndarray,
    cx: int,
    cy: int,
    w: int,
    h: int,
    z_buf: np.ndarray = None,
    obj_z: float = None,
):
    if w < 2 or h < 2:
        return
    sh, sw = spr_rgb.shape[:2]
    ys = np.linspace(0, sh - 1, h).astype(np.int32)
    xs = np.linspace(0, sw - 1, w).astype(np.int32)
    scaled_rgb = spr_rgb[ys[:, None], xs[None, :]]
    scaled_mask = spr_mask[ys[:, None], xs[None, :]]

    x0, y0 = cx - w // 2, cy - h // 2
    x1, y1 = x0 + w, y0 + h
    fx0, fy0 = max(0, x0), max(0, y0)
    fx1, fy1 = min(FB_W, x1), min(FB_H, y1)
    if fx0 >= fx1 or fy0 >= fy1:
        return
    sx0, sy0 = fx0 - x0, fy0 - y0
    sx1, sy1 = sx0 + (fx1 - fx0), sy0 + (fy1 - fy0)
    m = scaled_mask[sy0:sy1, sx0:sx1]
    if z_buf is not None and obj_z is not None:
        m = m & (obj_z <= z_buf[fy0:fy1, fx0:fx1] + 0.18)
    frame[fy0:fy1, fx0:fx1][m] = scaled_rgb[sy0:sy1, sx0:sx1][m]


def max_lip_ang(z_val, t_val: float):
    cz_val = np.floor((z_val + t_val * 12.5) * 1.55).astype(np.int32)
    seg = cz_val % 4
    return np.where(seg == 0, 1.44, np.where(seg == 1, 1.35, np.where(seg == 2, 1.25, 1.40)))


def course_curve(t: float) -> float:
    kfs = [
        (0.0, 0.00),
        (1.4, 0.00),
        (2.8, 0.24),
        (4.2, 0.22),
        (5.8, -0.27),
        (7.4, -0.24),
        (9.0, 0.25),
        (10.8, 0.04),
        (12.4, -0.24),
        (13.6, 0.00),   # straighten out for the warp portal!
        (15.2, 0.00),
    ]
    for idx in range(len(kfs) - 1):
        t0, c0 = kfs[idx]
        t1, c1 = kfs[idx + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(t1 - t0, 1e-6)
            s = u * u * (3.0 - 2.0 * u)
            return c0 + (c1 - c0) * s
    return kfs[-1][1]


def player_choreography(t: float) -> tuple[float, float, float]:
    kfs = [
        (0.0, 0.00),
        (1.1, 0.00),
        (2.1, -1.06),
        (3.4, 1.08),
        (4.1, 1.05),
        (5.2, -1.02),
        (6.4, 0.98),
        (7.4, -1.02),
        (8.2, 0.00),
        (8.9, 0.00),
        (10.1, -1.04),
        (10.8, -1.04),
        (12.0, 1.02),
        (13.0, -0.75),
        (13.7, 0.00),    # line up dead center for the Warp Portal!
        (15.2, 0.00),
    ]

    def eval_ang(tt: float) -> float:
        for idx in range(len(kfs) - 1):
            t0, a0 = kfs[idx]
            t1, a1 = kfs[idx + 1]
            if t0 <= tt <= t1:
                u = (tt - t0) / max(t1 - t0, 1e-6)
                s = u * u * (3.0 - 2.0 * u)
                return a0 + (a1 - a0) * s
        return kfs[-1][1]

    ang = eval_ang(t)
    vel = (eval_ang(t + 0.05) - eval_ang(t - 0.05)) / 0.10

    jumps = [
        (4.15, 5.15, 0.45),
        (10.90, 11.95, 0.45),
        (13.95, 14.95, 0.36),  # Final launch off the end of the half-pipe into the Warp Portal!
    ]
    lift = 0.0
    for j0, j1, pk in jumps:
        if j0 <= t <= j1:
            u = (t - j0) / (j1 - j0)
            lift = max(lift, 4.0 * u * (1.0 - u) * pk)

    return ang, lift, vel


def draw_warp_portal(frame: np.ndarray, cx: float, cy: float, radius: float, t: float):
    """Draws a glowing, spinning 16-bit Chaos/Warp Portal Ring floating in space."""
    if radius < 3:
        return
    pil_f = Image.fromarray(frame, "RGB")
    d = ImageDraw.Draw(pil_f)

    r_out = int(radius)
    r_mid = int(radius * 0.78)
    r_core = int(radius * 0.56)

    # Outer cyan-mint & gold pulsing ring
    d.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], fill=(120, 235, 245))
    d.ellipse([cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid], fill=(255, 225, 125))
    # Swirling pastel-pink/white-hot portal vortex core
    pulse = 0.85 + 0.15 * np.sin(t * 14.0)
    rc2 = int(r_core * pulse)
    d.ellipse([cx - r_core, cy - r_core, cx + r_core, cy + r_core], fill=(245, 145, 215))
    d.ellipse([cx - rc2 // 2, cy - rc2 // 2, cx + rc2 // 2, cy + rc2 // 2], fill=(255, 245, 255))

    # Orbiting energy beads around the ring
    for b_idx in range(8):
        ang = t * 5.5 + b_idx * (2.0 * np.pi / 8.0)
        bx = int(cx + np.cos(ang) * radius * 0.90)
        by = int(cy + np.sin(ang) * radius * 0.90)
        b_col = (255, 255, 255) if (b_idx % 2 == 0) else (255, 240, 140)
        d.rectangle([bx - 1, by - 1, bx + 1, by + 1], fill=b_col)

    frame[:] = np.asarray(pil_f, dtype=np.uint8)


def main():
    t0 = time.time()
    num_frames, env_low, env_high = analyze_audio(WAV_PATH, FPS)

    run_cycle = load_run_cycle_sprites(RUN_SHEET_PATH, target_w=44, target_h=58)
    jump_sprites = load_jump_sprites(JUMP_SHEET_PATH)
    moons = load_moon_sprites(MOON_SHEET_PATH, target_w=48, target_h=53)
    oil_frames = load_mustard_oil_sprites(OIL_SHEET_PATH, target_w=18, target_h=26)
    bomb_norm = make_bomb_sprite(22, flash=False)
    bomb_flash = make_bomb_sprite(22, flash=True)
    sphere_gold = make_pipe_sphere_sprite(24, variant=0)
    sphere_pink = make_pipe_sphere_sprite(24, variant=1)

    rng = np.random.default_rng(1992)
    n_stars = 95
    star_x = rng.uniform(0, FB_W, n_stars).astype(np.float32)
    star_y = rng.uniform(2, FB_H - 10, n_stars).astype(np.float32)
    star_spd = rng.uniform(0.3, 1.2, n_stars).astype(np.float32)

    yy, xx = np.mgrid[0:FB_H, 0:FB_W].astype(np.float32)
    focal = 155.0
    pitch = -0.14
    cp, sp = np.cos(pitch), np.sin(pitch)

    rx = (xx - FB_W * 0.5) / focal
    ry_cam = (FB_H * 0.5 - yy) / focal
    rz_cam = np.ones_like(rx)
    ry = ry_cam * cp + rz_cam * sp
    rz = -ry_cam * sp + rz_cam * cp
    norm = np.sqrt(rx * rx + ry * ry + rz * rz)
    rx /= norm; ry /= norm; rz /= norm

    valid_ray = rz > 0.05
    slope_x = np.where(valid_ray, rx / np.maximum(rz, 1e-4), 0.0)
    slope_y = np.where(valid_ray, ry / np.maximum(rz, 1e-4), 0.0)
    R = 1.0
    z_steps = 0.35 + (np.linspace(0.0, 1.0, 64, dtype=np.float32) ** 1.45) * 17.65

    bottles = []
    spiral_windows = [
        (1.15, 3.55, 16),
        (5.40, 8.10, 18),
        (9.20, 10.40, 8),
        (11.10, 11.85, 5),
        (12.30, 13.55, 9),
    ]
    for t_start, t_end, count in spiral_windows:
        for idx in range(count):
            t_hit_target = t_start + (t_end - t_start) * (idx / max(count - 1, 1))
            ang_at, lift_at, _ = player_choreography(t_hit_target)
            bottles.append([t_hit_target - 1.80, float(ang_at), float(0.14 + lift_at * 0.80)])

    bombs = []
    full_arc = np.linspace(-1.16, 1.16, 11)
    gate_specs = [
        (3.85, +1.05, 0.36),
        (8.60, 0.00, 0.34),
        (10.50, -1.04, 0.36),
    ]
    for t_pass, g_center, g_hw in gate_specs:
        for la in full_arc:
            if abs(la - g_center) > g_hw:
                bombs.append([t_pass - 1.80, float(la)])

    jump_barriers = [
        (4.65, [-0.38, -0.12, 0.14, 0.40]),
        (11.45, [-0.42, -0.14, 0.14, 0.42]),
    ]
    for t_pass, lanes in jump_barriers:
        for la in lanes:
            bombs.append([t_pass - 1.80, float(la)])

    arch_angles = np.linspace(1.42, 2.0 * np.pi - 1.42, 13)
    sphere_rings = []
    for r_idx in range(21):
        t_pass = 0.8 + r_idx * 0.62
        sphere_rings.append((t_pass - 1.80, r_idx % 2))

    sparkles = []
    moon_stars = []
    last_star_beat = -1
    portal_burst_done = False

    ffmpeg_log = open("/tmp/ffmpeg_stage13o.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 13O: Half-Pipe End + Warp Portal Transition)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        low, high = float(env_low[i]), float(env_high[i])

        curve = course_curve(t)
        player_ang, player_lift, player_vel = player_choreography(t)

        # Finite end of the half-pipe rushes in starting at t = 11.8s!
        z_pipe_end = 18.0 if t < 11.8 else max(0.0, 18.0 - (t - 11.8) * 6.2)

        # 1. Pastel Pink Sky + Parallax Stars (full height so space shows past pipe end!)
        frame = np.zeros((FB_H, FB_W, 3), dtype=np.uint8)
        sky_grad = np.clip(yy / FB_H, 0.0, 1.0)
        frame[:, :, 0] = (55 + 165 * sky_grad).astype(np.uint8)
        frame[:, :, 1] = (28 + 115 * sky_grad).astype(np.uint8)
        frame[:, :, 2] = (72 + 125 * sky_grad).astype(np.uint8)

        for s_idx in range(n_stars):
            sx = int((star_x[s_idx] - curve * 190.0 * star_spd[s_idx]) % FB_W)
            sy = int(star_y[s_idx])
            frame[sy, sx] = [255, 235, 245] if (i + s_idx) % 7 != 0 else [255, 255, 255]

        # 1b. Mr. Teehee Moon wearing Crocheted Cherry Hat + Exploding Stars
        beat = t * (BPM / 60.0)
        moon_cx = 260.0 - curve * 75.0
        moon_cy = 36.0 - abs(np.sin(beat * np.pi)) * 4.5 - low * 3.0
        moon_tilt = np.sin(beat * np.pi * 0.5) * 0.16
        moon_scale = 1.0 + low * 0.14

        cur_beat_int = int(beat)
        if cur_beat_int != last_star_beat:
            last_star_beat = cur_beat_int
            for k_s in range(7):
                ang_s = rng.uniform(0, 2.0 * np.pi)
                spd_s = rng.uniform(26.0, 58.0)
                col_choice = [
                    (255, 242, 165),
                    (255, 205, 232),
                    (255, 252, 245),
                ][k_s % 3]
                moon_stars.append([
                    float(moon_cx + np.cos(ang_s) * 20.0),
                    float(moon_cy + np.sin(ang_s) * 20.0),
                    float(np.cos(ang_s) * spd_s),
                    float(np.sin(ang_s) * spd_s),
                    float(rng.uniform(0.55, 0.90)),
                    col_choice,
                ])

        new_moon_stars = []
        for ms in moon_stars:
            ms[0] += ms[2] / FPS
            ms[1] += ms[3] / FPS
            ms[3] += 14.0 / FPS
            ms[4] -= 1.0 / FPS
            if ms[4] > 0:
                sx, sy = int(ms[0]), int(ms[1])
                sc = ms[5]
                if 2 <= sx < FB_W - 2 and 2 <= sy < FB_H - 2:
                    frame[sy, sx] = [255, 255, 255]
                    if ms[4] > 0.25:
                        frame[sy - 1, sx] = sc
                        frame[sy + 1, sx] = sc
                        frame[sy, sx - 1] = sc
                        frame[sy, sx + 1] = sc
                    if ms[4] > 0.55:
                        frame[sy - 2, sx] = sc
                        frame[sy + 2, sx] = sc
                        frame[sy, sx - 2] = sc
                        frame[sy, sx + 2] = sc
                new_moon_stars.append(ms)
        moon_stars = new_moon_stars

        expr_idx = int(beat * 0.5) % 4
        if high > 0.72:
            expr_idx = 2 if (int(beat) % 2 == 0) else 3

        pil_sky = Image.fromarray(frame, "RGB")
        draw_sky = ImageDraw.Draw(pil_sky)
        glow_r = int(26 * moon_scale)
        draw_sky.ellipse(
            [moon_cx - glow_r, moon_cy - glow_r + 3, moon_cx + glow_r, moon_cy + glow_r + 3],
            fill=(205, 120, 165),
        )
        frame = np.asarray(pil_sky, dtype=np.uint8).copy()
        blit_rgba_transformed(frame, moons[expr_idx], moon_cx, moon_cy, moon_tilt, scale=moon_scale, anchor_bottom=False)

        # 2. Front-to-Back Z Raymarching (stops cleanly at z_pipe_end!)
        hit_found = np.zeros((FB_H, FB_W), dtype=bool)
        z_lo = np.zeros((FB_H, FB_W), dtype=np.float32)
        z_hi = np.zeros((FB_H, FB_W), dtype=np.float32)
        was_inside = np.ones((FB_H, FB_W), dtype=bool)
        prev_z = np.full((FB_H, FB_W), z_steps[0], dtype=np.float32)

        for zk in z_steps[1:]:
            if zk > z_pipe_end:
                break
            xk = zk * slope_x + curve * (zk * zk) * 0.085
            yk = 0.68 + zk * slope_y
            dist_sq = xk * xk + (R - yk) * (R - yk)
            is_inside = dist_sq < (R * R)

            crossed_out = (~hit_found) & was_inside & (~is_inside)
            if np.any(crossed_out):
                ang_k = np.arctan2(xk, R - yk)
                valid_hit = crossed_out & (np.abs(ang_k) <= max_lip_ang(zk, t))
                hit_found |= valid_hit
                z_lo = np.where(valid_hit, prev_z, z_lo)
                z_hi = np.where(valid_hit, zk, z_hi)

            was_inside = is_inside
            prev_z = zk

        for _ in range(3):
            zm = 0.5 * (z_lo + z_hi)
            xm = zm * slope_x + curve * (zm * zm) * 0.085
            ym = 0.68 + zm * slope_y
            in_m = (xm * xm + (R - ym) * (R - ym)) < (R * R)
            z_lo = np.where(hit_found & in_m, zm, z_lo)
            z_hi = np.where(hit_found & (~in_m), zm, z_hi)

        hit_z = 0.5 * (z_lo + z_hi)
        hit_x = hit_z * slope_x + curve * (hit_z * hit_z) * 0.085
        hit_y = 0.68 + hit_z * slope_y
        curved_ang = np.arctan2(hit_x, R - hit_y)
        in_pipe = hit_found & valid_ray & (hit_z <= z_pipe_end) & (np.abs(curved_ang) <= max_lip_ang(hit_z, t))

        z_buf = np.where(in_pipe, hit_z, 999.0).astype(np.float32)

        u_tile = curved_ang * 4.2
        z_tile = (hit_z + t * 12.5) * 1.55
        cu = np.floor(u_tile).astype(np.int32)
        cz = np.floor(z_tile).astype(np.int32)
        fu = u_tile - cu
        fz = z_tile - cz

        quilt = 0.88 + 0.12 * np.sin(fu * np.pi) * np.sin(fz * np.pi)
        weave = (cu & 1) + (cz & 1)

        fog = np.clip(1.0 - (hit_z / 18.0), 0.28, 1.0)
        c_dark = np.array([232.0, 148.0, 188.0])
        c_mid = np.array([248.0, 188.0, 216.0])
        c_light = np.array([255.0, 234.0, 242.0])

        pipe_col = np.where(
            weave[:, :, None] == 0,
            c_dark,
            np.where(weave[:, :, None] == 1, c_mid, c_light),
        ) * quilt[:, :, None]

        abs_a = np.abs(curved_ang)
        gold_stripe = (abs_a > 0.24) & (abs_a < 0.34)
        thin_zoom_lines = (
            ((abs_a > 0.60) & (abs_a < 0.64))
            | ((abs_a > 0.94) & (abs_a < 0.98))
            | (abs_a < 0.025)
        )
        pipe_col[gold_stripe] = [255.0, 238.0, 155.0]
        pipe_col[thin_zoom_lines] = [255.0, 250.0, 252.0]

        lip_outer = in_pipe & (abs_a > 1.25)
        lip_inner_trim = in_pipe & (abs_a > 1.20) & (abs_a <= 1.25)
        pipe_col[lip_inner_trim] = [255.0, 250.0, 245.0]

        lip_seg = cz % 4
        pipe_col[lip_outer & (lip_seg == 0)] = [185.0, 248.0, 222.0]
        pipe_col[lip_outer & (lip_seg == 1)] = [255.0, 232.0, 130.0]
        pipe_col[lip_outer & (lip_seg == 3)] = [255.0, 155.0, 200.0]

        pipe_col = pipe_col * fog[:, :, None]
        frame[in_pipe] = np.clip(pipe_col[in_pipe], 0, 255).astype(np.uint8)

        def project_cyl(ang_val: float, z_val: float, lift: float = 0.0):
            rr = R - lift
            wx = rr * np.sin(ang_val) - curve * (z_val * z_val) * 0.085
            wy = R - rr * np.cos(ang_val)
            cy_c = wy - 0.68
            cz_c = z_val
            ry_p = cy_c * cp - cz_c * sp
            rz_p = cy_c * sp + cz_c * cp
            if rz_p <= 0.1:
                return None
            sx = FB_W * 0.5 + (wx / rz_p) * focal
            sy = FB_H * 0.5 - (ry_p / rz_p) * focal
            return sx, sy, rz_p

        # 2b. Giant Spinning Warp Portal hovering just beyond the end of the half-pipe!
        z_portal = z_pipe_end + 1.35
        portal_proj = None
        if t >= 11.8 and z_portal > 0.35:
            portal_proj = project_cyl(0.0, z_portal, lift=0.34)
            if portal_proj is not None and z_portal > 1.65:
                px_p, py_p, rz_portal = portal_proj
                p_rad = max(4.0, min(95.0, 105.0 / rz_portal))
                draw_warp_portal(frame, px_p, py_p, p_rad, t)

        # 3. Collect Sphere Rings, Bomb-Ring Gates, & Mustard Oil Spirals
        draw_front = []
        draw_back = []

        for t_spawn, var_idx in sphere_rings:
            dt_r = t - t_spawn
            if 0.0 <= dt_r <= 2.30:
                z_cur = 17.0 * (1.0 - dt_r / 1.9) ** 1.6 + 1.55 if dt_r <= 1.9 else 1.55 - (dt_r - 1.9) * 3.1
                if z_cur < 0.35 or z_cur > z_pipe_end:
                    continue
                s_rgb, s_mask = sphere_gold if var_idx == 0 else sphere_pink
                for a_sph in arch_angles:
                    proj_pt = project_cyl(float(a_sph), z_cur, lift=0.0)
                    if proj_pt is None:
                        continue
                    rx_scr, ry_scr, rz_p = proj_pt
                    sz = max(4, min(80, int(44.0 / rz_p)))
                    item = (rz_p, z_cur, s_rgb, s_mask, int(rx_scr), int(ry_scr), sz, sz)
                    (draw_front if z_cur > 1.65 else draw_back).append(item)

        for bm in bombs:
            t_spawn, lane_ang = bm
            dt_b = t - t_spawn
            if 0.0 <= dt_b <= 2.35:
                z_cur = 17.0 * (1.0 - dt_b / 1.9) ** 1.6 + 1.55 if dt_b <= 1.9 else 1.55 - (dt_b - 1.9) * 3.1
                if z_cur < 0.22 or z_cur > z_pipe_end:
                    continue
                proj_pt = project_cyl(lane_ang, z_cur, lift=0.11)
                if proj_pt is not None:
                    rx_scr, ry_scr, rz_p = proj_pt
                    is_flash = ((i // 3) % 2 == 0)
                    b_rgb, b_mask = bomb_flash if is_flash else bomb_norm
                    sz = max(4, min(90, int(34.0 / rz_p)))
                    item = (rz_p, z_cur, b_rgb, b_mask, int(rx_scr), int(ry_scr), sz, sz)
                    (draw_front if z_cur > 1.65 else draw_back).append(item)

        for b_item in bottles:
            t_spawn, lane_ang, b_lift = b_item
            dt_b = t - t_spawn
            if dt_b < 0.0 or dt_b > 1.9:
                continue
            z_cur = 17.0 * (1.0 - dt_b / 1.9) ** 1.6 + 1.55
            if z_cur > z_pipe_end:
                continue
            proj_pt = project_cyl(lane_ang, z_cur, lift=b_lift)
            if proj_pt is None:
                continue
            rx_scr, ry_scr, rz_p = proj_pt

            if dt_b > 1.72 and abs(lane_ang - player_ang) < 0.44 and abs((b_lift - 0.14) - player_lift) < 0.36:
                b_item[0] = -99.0
                for _ in range(10):
                    sparkles.append([
                        float(rx_scr), float(ry_scr),
                        float(rng.uniform(-35, 35)), float(rng.uniform(-45, 5)),
                        0.45
                    ])
                continue

            oil_idx = int(t * 10.0 + t_spawn * 5.0) % len(oil_frames)
            o_rgb, o_mask = oil_frames[oil_idx]
            spr_w = max(3, int(24.0 / rz_p))
            spr_h = max(4, int(36.0 / rz_p))
            item = (rz_p, z_cur, o_rgb, o_mask, int(rx_scr), int(ry_scr), spr_w, spr_h)
            (draw_front if z_cur > 1.65 else draw_back).append(item)

        draw_front.sort(key=lambda item: -item[0])
        for _, obj_z, s_rgb, s_mask, cx_s, cy_s, sw_s, sh_s in draw_front:
            blit_sprite(frame, s_rgb, s_mask, cx_s, cy_s, sw_s, sh_s, z_buf=z_buf, obj_z=obj_z)

        # 4. Golden Collect & Warp Sparkles
        new_sparkles = []
        for sp_item in sparkles:
            sp_item[0] += sp_item[2] / FPS
            sp_item[1] += sp_item[3] / FPS
            sp_item[4] -= 1.0 / FPS
            if sp_item[4] > 0:
                sx, sy = int(sp_item[0]), int(sp_item[1])
                if 0 <= sx < FB_W - 1 and 0 <= sy < FB_H - 1:
                    frame[sy : sy + 2, sx : sx + 2] = [255, 225, 95]
                new_sparkles.append(sp_item)
        sparkles = new_sparkles

        # 5. Blit Tracksuit Mr. Teehee (with Warp Portal entry shrink at t >= 14.35s!)
        if z_pipe_end >= 1.65:
            shadow_proj = project_cyl(player_ang, 1.65, lift=0.0)
            if shadow_proj is not None:
                sh_x, sh_y, _ = shadow_proj
                sh_rx = max(5, int(12 - player_lift * 14))
                sh_ry = max(2, int(4 - player_lift * 4))
                pil_f = Image.fromarray(frame, "RGB")
                draw = ImageDraw.Draw(pil_f)
                draw.ellipse([sh_x - sh_rx, sh_y - sh_ry, sh_x + sh_rx, sh_y + sh_ry], fill=(145, 75, 112))
                frame = np.asarray(pil_f, dtype=np.uint8).copy()

        warp_scale = 1.0
        if t >= 14.35:
            warp_u = np.clip((t - 14.35) / 0.45, 0.0, 1.0)
            warp_scale = max(0.05, 1.0 - warp_u * 0.95)
            if not portal_burst_done:
                portal_burst_done = True
                p_c = project_cyl(0.0, 1.65, lift=player_lift)
                if p_c is not None:
                    for _ in range(32):
                        ang_b = rng.uniform(0, 2.0 * np.pi)
                        spd_b = rng.uniform(30, 95)
                        sparkles.append([
                            float(p_c[0]), float(p_c[1] - 20),
                            float(np.cos(ang_b) * spd_b), float(np.sin(ang_b) * spd_b),
                            0.65,
                        ])

        if warp_scale > 0.08:
            p_proj = project_cyl(player_ang, 1.65, lift=player_lift)
            if p_proj is not None:
                px_base, py_base, _ = p_proj
                tilt = -player_ang * 0.92 - np.clip(player_vel * 0.14, -0.35, 0.35)
                if t >= 14.35:
                    tilt += (t - 14.35) * 6.0  # joyful spin into the portal!

                if player_lift > 0.14:
                    spr_im = jump_sprites["tuck"]
                    bob = 0.0
                elif player_lift > 0.03:
                    key = "leap_l" if player_vel < 0 else "leap_r"
                    spr_im = jump_sprites[key]
                    bob = 0.0
                else:
                    beat_pos = t * (BPM / 60.0) * 4.0
                    spr_im = run_cycle[int(beat_pos) % 4]
                    bob = -abs(np.sin(beat_pos * np.pi * 0.5)) * 2.5 - low * 1.5

                bx = px_base - bob * np.sin(tilt)
                by = py_base + bob * np.cos(tilt)
                blit_rgba_transformed(frame, spr_im, bx, by, tilt, scale=warp_scale, anchor_bottom=True)

        # Draw Warp Portal in front if it's closer than Mr. Teehee (z_portal <= 1.65)
        if portal_proj is not None and z_portal <= 1.65:
            px_p, py_p, rz_portal = portal_proj
            p_rad = max(4.0, min(110.0, 105.0 / rz_portal))
            draw_warp_portal(frame, px_p, py_p, p_rad, t)

        # 6. Draw Bombs / Spheres that passed behind Mr. Teehee
        draw_back.sort(key=lambda item: -item[0])
        for _, obj_z, s_rgb, s_mask, cx_s, cy_s, sw_s, sh_s in draw_back:
            blit_sprite(frame, s_rgb, s_mask, cx_s, cy_s, sw_s, sh_s, z_buf=z_buf, obj_z=obj_z)

        # 7. Final Pastel-White/Pink Warp Flash as she enters the next lab!
        if t >= 14.48:
            flash_alpha = np.clip((t - 14.48) / 0.40, 0.0, 1.0) ** 1.5
            flash_col = np.array([255.0, 238.0, 250.0])
            frame = np.clip(frame * (1.0 - flash_alpha) + flash_col * flash_alpha, 0, 255).astype(np.uint8)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage13o.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
