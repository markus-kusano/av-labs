#!/usr/bin/env python3
"""
Stage 13H: Cute & Soft Pastel Quilted Sonic 2 Half-Pipe featuring:
- Clean 4-expression Mr. Teehee Moon sprite (no Xs/stars in eyes) + exploding
  pastel-gold/pink twinkling stars bursting off the moon on the beat!
- Straight-on rear 16-bit Tracksuit Mr. Teehee with dedicated mid-air JUMP sprites
  when leaping over Sonic 2-style spiked bomb barriers!
- Generated 16-bit spinning Mustard Oil Bottle sprites.
- Soft quilted pastel-pink/cream gingham half-pipe texture + mint-candy rails.
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage14_b_stalking_sega_full.wav"
RUN_SHEET_PATH = "/home/antigravity/av-labs/assets/teehee_straight_rear_sheet.jpg"
JUMP_SHEET_PATH = "/home/antigravity/av-labs/assets/teehee_jump_sheet.jpg"
MOON_SHEET_PATH = "/home/antigravity/av-labs/assets/teehee_moon_clean_sheet.jpg"
OIL_SHEET_PATH = "/home/antigravity/av-labs/assets/mustard_oil_sheet.jpg"
OUT_MP4 = "/home/antigravity/av-labs/out/stage13h_cute_halfpipe.mp4"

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


def to_anchored_points(spr_im: Image.Image, anchor_y_bottom: bool = True):
    s_arr = np.asarray(spr_im)
    w, h = spr_im.size
    mask = s_arr[:, :, 3] > 128
    sy, sx = np.where(mask)
    rx = (sx - w * 0.5).astype(np.float32)
    ry = (sy - h).astype(np.float32) if anchor_y_bottom else (sy - h * 0.5).astype(np.float32)
    col = s_arr[sy, sx, :3].copy()
    return rx, ry, col


def load_run_cycle_sprites(sheet_path: str, target_w: int = 44, target_h: int = 58):
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 4
    f0 = chroma_extract(im.crop((0, 0, fw, im.size[1])), target_w, target_h)
    f1 = chroma_extract(im.crop((fw, 0, 2 * fw, im.size[1])), target_w, target_h)
    f2 = f0.transpose(Image.FLIP_LEFT_RIGHT)
    f3 = f1.transpose(Image.FLIP_LEFT_RIGHT)
    return [to_anchored_points(s, True) for s in (f0, f1, f2, f3)]


def load_jump_sprites(sheet_path: str):
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 2
    j0 = chroma_extract(im.crop((0, 0, fw, im.size[1])), 52, 48)
    j1 = chroma_extract(im.crop((fw, 0, 2 * fw, im.size[1])), 60, 56)
    j1_flip = j1.transpose(Image.FLIP_LEFT_RIGHT)
    return {
        "tuck": to_anchored_points(j0, True),
        "leap_r": to_anchored_points(j1, True),
        "leap_l": to_anchored_points(j1_flip, True),
    }


def load_moon_sprites(sheet_path: str, size: int = 46):
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 4
    moons = []
    for idx in range(4):
        spr = chroma_extract(im.crop((idx * fw, 0, (idx + 1) * fw, im.size[1])), size, size, green_thresh=16)
        moons.append(to_anchored_points(spr, anchor_y_bottom=False))
    return moons


def load_mustard_oil_sprites(sheet_path: str, target_w: int = 18, target_h: int = 26):
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 4
    frames = []
    for idx in range(4):
        spr = chroma_extract(im.crop((idx * fw, 0, (idx + 1) * fw, im.size[1])), target_w, target_h, green_thresh=20)
        arr = np.asarray(spr)
        frames.append((arr[:, :, :3].copy(), arr[:, :, 3] > 128))
    # 6-frame smooth 360-degree spin cycle
    f0, f1, f2, f3 = frames
    f2_flip = (f2[0][:, ::-1].copy(), f2[1][:, ::-1].copy())
    f1_flip = (f1[0][:, ::-1].copy(), f1[1][:, ::-1].copy())
    return [f0, f1, f2, f2_flip, f3, f1_flip]


def make_bomb_sprite(size: int = 22, flash: bool = False):
    """Sonic 2-style spiked bomb/mine barrier sprite."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = size // 2
    spike_col = (225, 210, 235, 255)
    # 8 spikes
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)]:
        dist = 9 if (dx == 0 or dy == 0) else 7
        d.line([(c, c), (c + dx * dist, c + dy * dist)], fill=spike_col, width=2)
    # Dark plum metallic body
    d.ellipse([c - 6, c - 6, c + 6, c + 6], fill=(52, 34, 64, 255), outline=(28, 16, 38, 255))
    # Specular highlight
    d.rectangle([c - 4, c - 4, c - 2, c - 2], fill=(165, 135, 185, 255))
    # Pulsing red/orange warning core
    core_col = (255, 210, 90, 255) if flash else (245, 55, 85, 255)
    d.ellipse([c - 2, c - 2, c + 2, c + 2], fill=core_col)
    arr = np.asarray(im)
    return arr[:, :, :3].copy(), (arr[:, :, 3] > 128)


def blit_sprite(frame: np.ndarray, spr_rgb: np.ndarray, spr_mask: np.ndarray, cx: int, cy: int, w: int, h: int):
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
    frame[fy0:fy1, fx0:fx1][m] = scaled_rgb[sy0:sy1, sx0:sx1][m]


def player_choreography(t: float) -> tuple[float, float, float]:
    kfs = [
        (0.0, 0.00),
        (1.1, 0.00),
        (1.8, -0.45),
        (2.4, -0.45),
        (3.4, 1.06),
        (4.1, 1.06),
        (5.2, -0.98),
        (6.0, -0.98),
        (6.9, 0.00),
        (7.7, 0.00),
        (8.4, 0.85),
        (9.1, -0.82),
        (9.8, 0.50),
        (10.6, 0.98),
        (11.8, -0.92),
        (12.6, 0.00),
        (13.3, -0.55),
        (14.0, 0.55),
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
        (4.15, 5.15, 0.45),   # big jump over bomb barrier #1
        (7.05, 7.65, 0.30),   # hop over bomb barrier #2
        (10.65, 11.75, 0.45), # big jump over bomb barrier #3
        (13.95, 14.65, 0.32), # celebratory jump over bomb barrier #4
    ]
    lift = 0.0
    for j0, j1, pk in jumps:
        if j0 <= t <= j1:
            u = (t - j0) / (j1 - j0)
            lift = max(lift, 4.0 * u * (1.0 - u) * pk)

    return ang, lift, vel


def main():
    t0 = time.time()
    num_frames, env_low, env_high = analyze_audio(WAV_PATH, FPS)

    run_cycle = load_run_cycle_sprites(RUN_SHEET_PATH, target_w=44, target_h=58)
    jump_sprites = load_jump_sprites(JUMP_SHEET_PATH)
    moons = load_moon_sprites(MOON_SHEET_PATH, size=46)
    oil_frames = load_mustard_oil_sprites(OIL_SHEET_PATH, target_w=18, target_h=26)
    bomb_norm = make_bomb_sprite(22, flash=False)
    bomb_flash = make_bomb_sprite(22, flash=True)

    rng = np.random.default_rng(1992)
    n_stars = 90
    star_x = rng.uniform(0, FB_W, n_stars).astype(np.float32)
    star_y = rng.uniform(2, 75, n_stars).astype(np.float32)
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

    R = 1.0
    y0_c = 0.68 - R
    A = rx * rx + ry * ry
    B = 2.0 * (y0_c * ry)
    C = y0_c * y0_c - R * R
    disc = B * B - 4.0 * A * C

    t_hit = np.where((disc > 0) & (A > 1e-6), (-B + np.sqrt(np.maximum(disc, 0.0))) / (2.0 * A + 1e-9), -1.0)
    hit_x = t_hit * rx
    hit_y = 0.68 + t_hit * ry
    hit_z = t_hit * rz
    cyl_ang = np.arctan2(hit_x, R - hit_y)

    # Mustard oil bottles along dynamic path & jump arcs
    bottles = []
    for k in range(44):
        t_hit_target = 1.85 + k * 0.29
        t_spawn = t_hit_target - 1.80
        ang_at, lift_at, _ = player_choreography(t_hit_target)
        offset = [0.0, 0.0, 0.16, -0.16][k % 4]
        bottles.append([t_spawn, float(np.clip(ang_at + offset, -1.12, 1.12)), float(0.14 + lift_at * 0.78)])

    # Sonic 2-style Bomb Barriers placed under her jumps & on alternate lanes she dodges!
    bombs = []
    barrier_specs = [
        # (t_pass, [lane_angles])
        (2.15, [0.15, 0.55]),                  # dodge left around these
        (3.25, [-0.30, 0.10]),                 # dodge up right wall
        (4.65, [-0.35, 0.00, 0.35]),           # BIG JUMP #1 right over this 3-bomb row!
        (6.40, [0.40, 0.80]),                  # she's on left wall
        (7.35, [-0.28, 0.00, 0.28]),           # HOP #2 right over this row!
        (8.75, [-0.15, 0.25]),                 # slalom dodge
        (11.20, [-0.45, -0.15, 0.15, 0.45]),   # BIG JUMP #3 right over 4-bomb wall!
        (13.00, [0.35, 0.75]),                 # dodge left
        (14.30, [-0.25, 0.05, 0.35]),          # FINAL JUMP #4 over bomb row!
    ]
    for t_pass, lanes in barrier_specs:
        for la in lanes:
            bombs.append([t_pass - 1.80, la])

    sparkles = []
    moon_stars = []
    last_star_beat = -1

    ffmpeg_log = open("/tmp/ffmpeg_stage13h.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 13H: Cute Quilted Pipe + Jump Sprites + Bomb Barriers + Clean Moon Stars)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        low, high = float(env_low[i]), float(env_high[i])

        curve = np.sin(t * 1.15) * 0.045
        player_ang, player_lift, player_vel = player_choreography(t)

        # 1. Pastel Pink Sky + Twinkling Stars
        frame = np.zeros((FB_H, FB_W, 3), dtype=np.uint8)
        sky_grad = np.clip(yy / (FB_H * 0.55), 0.0, 1.0)
        frame[:, :, 0] = (62 + 182 * sky_grad).astype(np.uint8)
        frame[:, :, 1] = (32 + 138 * sky_grad).astype(np.uint8)
        frame[:, :, 2] = (76 + 132 * sky_grad).astype(np.uint8)

        for s_idx in range(n_stars):
            sx = int((star_x[s_idx] - curve * 450.0 * star_spd[s_idx]) % FB_W)
            sy = int(star_y[s_idx])
            frame[sy, sx] = [255, 235, 245] if (i + s_idx) % 7 != 0 else [255, 255, 255]

        # 1b. Clean Mr. Teehee Moon + Exploding Stars off the Moon!
        beat = t * (BPM / 60.0)
        moon_cx = 260.0 - curve * 160.0
        moon_cy = 34.0 - abs(np.sin(beat * np.pi)) * 4.5 - low * 3.0
        moon_tilt = np.sin(beat * np.pi * 0.5) * 0.16
        moon_scale = 1.0 + low * 0.14

        cur_beat_int = int(beat)
        if cur_beat_int != last_star_beat:
            last_star_beat = cur_beat_int
            # Emit 7 cute twinkling stars bursting radially off the moon!
            for k_s in range(7):
                ang_s = rng.uniform(0, 2.0 * np.pi)
                spd_s = rng.uniform(26.0, 58.0)
                col_choice = [
                    (255, 242, 165),  # pastel gold
                    (255, 205, 232),  # pastel pink
                    (255, 252, 245),  # cream white
                ][k_s % 3]
                moon_stars.append([
                    float(moon_cx + np.cos(ang_s) * 20.0),
                    float(moon_cy + np.sin(ang_s) * 20.0),
                    float(np.cos(ang_s) * spd_s),
                    float(np.sin(ang_s) * spd_s),
                    float(rng.uniform(0.55, 0.90)),
                    col_choice,
                ])

        # Update & draw exploding moon stars behind moon
        new_moon_stars = []
        for ms in moon_stars:
            ms[0] += ms[2] / FPS
            ms[1] += ms[3] / FPS
            ms[3] += 14.0 / FPS  # gentle float/gravity
            ms[4] -= 1.0 / FPS
            if ms[4] > 0:
                sx, sy = int(ms[0]), int(ms[1])
                sc = ms[5]
                if 2 <= sx < FB_W - 2 and 2 <= sy < FB_H - 2:
                    # 4-point pixel star (+)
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
        glow_r = int(25 * moon_scale)
        draw_sky.ellipse(
            [moon_cx - glow_r, moon_cy - glow_r, moon_cx + glow_r, moon_cy + glow_r],
            fill=(205, 120, 165),
        )
        frame = np.asarray(pil_sky, dtype=np.uint8).copy()

        m_rx, m_ry, m_col = moons[expr_idx]
        m_ct, m_st = np.cos(moon_tilt), np.sin(moon_tilt)
        mx = np.round(moon_cx + (m_rx * m_ct - m_ry * m_st) * moon_scale).astype(np.int32)
        my = np.round(moon_cy + (m_rx * m_st + m_ry * m_ct) * moon_scale).astype(np.int32)
        mv = (mx >= 0) & (mx < FB_W) & (my >= 0) & (my < FB_H)
        frame[my[mv], mx[mv]] = m_col[mv]

        # 2. Cute & Soft Quilted Pastel Gingham Half-Pipe + Mint-Candy Rails
        curved_ang = cyl_ang + curve * (hit_z * hit_z) * 0.08
        in_pipe = (t_hit > 0.0) & (hit_z > 0.2) & (hit_z < 18.0) & (np.abs(curved_ang) <= 1.42)

        u_tile = curved_ang * 4.2
        z_tile = (hit_z + t * 11.5) * 1.45
        cu = np.floor(u_tile).astype(np.int32)
        cz = np.floor(z_tile).astype(np.int32)
        fu = u_tile - cu
        fz = z_tile - cz

        # Soft pillow/quilt shading inside each cell
        quilt = 0.87 + 0.13 * np.sin(fu * np.pi) * np.sin(fz * np.pi)
        # Gingham pattern: 2x2 weave (pink, blush-lavender, buttercream)
        weave = (cu & 1) + (cz & 1)

        fog = np.clip(1.0 - (hit_z / 18.0), 0.28, 1.0)
        c_dark = np.array([232.0, 148.0, 188.0])   # soft rose
        c_mid = np.array([248.0, 188.0, 216.0])    # cotton-candy pink
        c_light = np.array([255.0, 234.0, 242.0])  # whipped cream pink

        pipe_col = np.where(
            weave[:, :, None] == 0,
            c_dark,
            np.where(weave[:, :, None] == 1, c_mid, c_light),
        )
        pipe_col = pipe_col * quilt[:, :, None] * fog[:, :, None]

        # Mint-cream candy-striped side rails
        rail = in_pipe & (np.abs(curved_ang) > 1.30)
        rail_stripe = (cz & 1) == 0
        pipe_col[rail & rail_stripe] = [195.0, 245.0, 225.0]
        pipe_col[rail & (~rail_stripe)] = [255.0, 240.0, 246.0]
        frame[in_pipe] = np.clip(pipe_col[in_pipe], 0, 255).astype(np.uint8)

        def project_cyl(ang_val: float, z_val: float, lift: float = 0.0):
            rr = R - lift
            wx = rr * np.sin(ang_val) - curve * (z_val * z_val) * 0.08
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

        # 3. Draw Sonic 2 Bomb Barriers & Generated Mustard Oil Bottles (sorted far -> near)
        draw_queue = []

        for bm in bombs:
            t_spawn, lane_ang = bm
            dt_b = t - t_spawn
            if 0.0 <= dt_b <= 1.9:
                z_cur = 17.0 * (1.0 - dt_b / 1.9) ** 1.6 + 1.55
                proj_pt = project_cyl(lane_ang, z_cur, lift=0.11)
                if proj_pt is not None:
                    rx_scr, ry_scr, rz_p = proj_pt
                    is_flash = ((i // 3) % 2 == 0)
                    b_rgb, b_mask = bomb_flash if is_flash else bomb_norm
                    sz = max(4, int(34.0 / rz_p))
                    draw_queue.append((rz_p, "bomb", b_rgb, b_mask, int(rx_scr), int(ry_scr), sz, sz))

        for b_item in bottles:
            t_spawn, lane_ang, b_lift = b_item
            dt_b = t - t_spawn
            if dt_b < 0.0 or dt_b > 1.9:
                continue
            z_cur = 17.0 * (1.0 - dt_b / 1.9) ** 1.6 + 1.55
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
            draw_queue.append((rz_p, "oil", o_rgb, o_mask, int(rx_scr), int(ry_scr), spr_w, spr_h))

        # Sort far-to-near so nearer objects overlap farther ones cleanly
        draw_queue.sort(key=lambda item: -item[0])
        for _, _, s_rgb, s_mask, cx_s, cy_s, sw_s, sh_s in draw_queue:
            blit_sprite(frame, s_rgb, s_mask, cx_s, cy_s, sw_s, sh_s)

        # 4. Golden Collect Sparkles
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

        # 5. Blit Straight-On Tracksuit Mr. Teehee (Run Cycle on Ground / Jump Poses in Air!)
        shadow_proj = project_cyl(player_ang, 1.65, lift=0.0)
        if shadow_proj is not None:
            sh_x, sh_y, _ = shadow_proj
            sh_rx = max(5, int(12 - player_lift * 14))
            sh_ry = max(2, int(4 - player_lift * 4))
            pil_f = Image.fromarray(frame, "RGB")
            draw = ImageDraw.Draw(pil_f)
            draw.ellipse([sh_x - sh_rx, sh_y - sh_ry, sh_x + sh_rx, sh_y + sh_ry], fill=(145, 75, 112))
            frame = np.asarray(pil_f, dtype=np.uint8).copy()

        p_proj = project_cyl(player_ang, 1.65, lift=player_lift)
        if p_proj is not None:
            px_base, py_base, _ = p_proj
            tilt = -player_ang * 0.92 - np.clip(player_vel * 0.14, -0.35, 0.35)
            ct, st_t = np.cos(tilt), np.sin(tilt)

            if player_lift > 0.14:
                # Apex of jump: tucked excited jump pose!
                s_rx, s_ry, s_col = jump_sprites["tuck"]
                bob = 0.0
            elif player_lift > 0.03:
                # Takeoff / landing: soaring leap pose mirrored by carve direction
                key = "leap_l" if player_vel < 0 else "leap_r"
                s_rx, s_ry, s_col = jump_sprites[key]
                bob = 0.0
            else:
                beat_pos = t * (BPM / 60.0) * 4.0
                frame_idx = int(beat_pos) % 4
                s_rx, s_ry, s_col = run_cycle[frame_idx]
                bob = -abs(np.sin(beat_pos * np.pi * 0.5)) * 2.5 - low * 1.5

            rx_b = s_rx
            ry_b = s_ry + bob

            spx = np.round(px_base + (rx_b * ct - ry_b * st_t)).astype(np.int32)
            spy = np.round(py_base + (rx_b * st_t + ry_b * ct)).astype(np.int32)
            sv = (spx >= 0) & (spx < FB_W) & (spy >= 0) & (spy < FB_H)
            frame[spy[sv], spx[sv]] = s_col[sv]

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage13h.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
