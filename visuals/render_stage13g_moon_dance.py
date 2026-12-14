#!/usr/bin/env python3
"""
Stage 13G: Pastel-Pink Sonic 2 Half-Pipe featuring:
- Straight-on rear 16-bit Tracksuit Mr. Teehee sprite with dynamic choreography
  (lane holds, wall carves, slaloms, and airborne cross-pipe jumps!)
- Cute Mr. Teehee Moon Sprite in the sky with 4 changing facial expressions
  dancing/bobbing/tilting to the 136 BPM Sega FM remix!
- Spinning Mustard Oil Bottles placed along the walls, center, and jump arcs.
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage14_b_stalking_sega_full.wav"
SHEET_PATH = "/home/antigravity/av-labs/assets/teehee_straight_rear_sheet.jpg"
MOON_SHEET_PATH = "/home/antigravity/av-labs/assets/teehee_moon_sheet.jpg"
OUT_MP4 = "/home/antigravity/av-labs/out/stage13g_moon_dance.mp4"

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


def load_run_cycle_sprites(sheet_path: str, target_w: int = 44, target_h: int = 58):
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 4

    def extract_frame(idx: int) -> Image.Image:
        crop = im.crop((idx * fw, 0, (idx + 1) * fw, im.size[1]))
        arr = np.asarray(crop).copy()
        r = arr[:, :, 0].astype(np.int32)
        g = arr[:, :, 1].astype(np.int32)
        b = arr[:, :, 2].astype(np.int32)

        bg = (g > 105) & (g - r > 28) & (g - b > 28)
        fg = ~bg
        ys, xs = np.where(fg)
        x0, x1 = xs.min(), xs.max() + 1
        y0, y1 = ys.min(), ys.max() + 1

        rgba = np.dstack([arr, (fg * 255).astype(np.uint8)])[y0:y1, x0:x1]
        return Image.fromarray(rgba, "RGBA").resize((target_w, target_h), Image.NEAREST)

    f0 = extract_frame(0)
    f1 = extract_frame(1)
    f2 = f0.transpose(Image.FLIP_LEFT_RIGHT)
    f3 = f1.transpose(Image.FLIP_LEFT_RIGHT)

    cycle = []
    for spr_im in (f0, f1, f2, f3):
        s_arr = np.asarray(spr_im)
        mask = s_arr[:, :, 3] > 128
        sy, sx = np.where(mask)
        rx = (sx - target_w * 0.5).astype(np.float32)
        ry = (sy - target_h).astype(np.float32)
        col = s_arr[sy, sx, :3].copy()
        cycle.append((rx, ry, col))
    return cycle


def load_moon_sprites(sheet_path: str, size: int = 46):
    """
    Loads the 4 Mr. Teehee Moon expressions, removes the #00FF00 green screen
    and outer green glow spill, and returns centered (rx, ry, col) arrays.
    """
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 4
    moons = []
    for idx in range(4):
        crop = im.crop((idx * fw, 0, (idx + 1) * fw, im.size[1]))
        arr = np.asarray(crop).copy()
        r = arr[:, :, 0].astype(np.int32)
        g = arr[:, :, 1].astype(np.int32)
        b = arr[:, :, 2].astype(np.int32)

        # Strict green-screen removal + spill suppression on moon rim
        bg = (g > 90) & (g - np.maximum(r, b) > 15)
        fg = ~bg
        ys, xs = np.where(fg)
        x0, x1 = xs.min(), xs.max() + 1
        y0, y1 = ys.min(), ys.max() + 1

        # Suppress residual green fringe on rim pixels
        spill = fg & (g > np.maximum(r, b) + 4)
        arr[:, :, 1] = np.where(spill, np.maximum(r, b), g).astype(np.uint8)

        rgba = np.dstack([arr, (fg * 255).astype(np.uint8)])[y0:y1, x0:x1]
        spr_im = Image.fromarray(rgba, "RGBA").resize((size, size), Image.NEAREST)
        s_arr = np.asarray(spr_im)
        mask = s_arr[:, :, 3] > 128
        sy, sx = np.where(mask)
        rx = (sx - size * 0.5).astype(np.float32)
        ry = (sy - size * 0.5).astype(np.float32)
        col = s_arr[sy, sx, :3].copy()
        moons.append((rx, ry, col))
    return moons


def make_mustard_oil_bottle(size: int = 24) -> tuple[np.ndarray, np.ndarray]:
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([9, 1, 14, 3], fill=(175, 35, 55, 255))
    d.rectangle([10, 4, 13, 6], fill=(245, 215, 110, 255))
    d.polygon([(10, 6), (13, 6), (17, 10), (17, 21), (6, 21), (6, 10)], fill=(235, 178, 25, 255))
    d.rectangle([15, 10, 17, 21], fill=(195, 135, 12, 255))
    d.line([(8, 10), (8, 19)], fill=(255, 245, 180, 255), width=1)
    d.rectangle([7, 12, 16, 18], fill=(255, 248, 232, 255))
    d.rectangle([7, 14, 16, 16], fill=(230, 165, 18, 255))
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
    """
    Dynamic Sonic 2-style movement: holds lanes, carves up walls,
    performs cross-pipe airborne jumps, and slaloms instead of a constant sine wave.
    Returns (player_ang, player_lift, ang_velocity).
    """
    # Keyframes: (time, angle) with smoothstep easing between points
    kfs = [
        (0.0, 0.00),
        (1.1, 0.00),     # cruise straight down center
        (1.8, -0.42),    # gentle dip left
        (2.4, -0.42),    # hold left-mid
        (3.4, 1.06),     # carve high up right wall!
        (4.1, 1.06),     # ride right rail
        (5.2, -0.98),    # big cross-pipe jump to left wall!
        (6.0, -0.98),    # hold left wall
        (6.9, 0.00),     # drop to center
        (7.7, 0.00),     # hold center + hop
        (8.4, 0.85),     # slalom right
        (9.1, -0.82),    # slalom left
        (9.8, 0.50),     # mid-right
        (10.6, 0.98),    # climb right wall
        (11.8, -0.92),   # second big cross-pipe jump!
        (12.6, 0.00),    # land center
        (13.3, -0.55),   # quick left cut
        (14.0, 0.55),    # quick right cut
        (15.2, 0.00),    # finish center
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

    # Airborne jump arcs: (t_start, t_end, peak_height)
    jumps = [
        (4.15, 5.15, 0.44),   # big jump right -> left
        (7.05, 7.65, 0.28),   # center hop
        (10.65, 11.75, 0.44), # big jump right -> left
        (13.95, 14.65, 0.30), # celebratory end jump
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

    run_cycle = load_run_cycle_sprites(SHEET_PATH, target_w=44, target_h=58)
    moons = load_moon_sprites(MOON_SHEET_PATH, size=46)
    bottle_rgb, bottle_mask = make_mustard_oil_bottle(24)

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

    # Place mustard oil bottles along her dynamic path + walls + mid-air jump arcs
    bottles = []
    for k in range(46):
        t_hit_target = 1.9 + k * 0.28
        t_spawn = t_hit_target - 1.80
        ang_at, lift_at, _ = player_choreography(t_hit_target)
        # Alternate between exact path and slight offsets for fun variety
        offset = [0.0, 0.0, 0.18, -0.18][k % 4]
        bottles.append([t_spawn, float(np.clip(ang_at + offset, -1.12, 1.12)), float(0.14 + lift_at * 0.75)])

    sparkles = []

    ffmpeg_log = open("/tmp/ffmpeg_stage13g.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 13G: Dancing Mr. Teehee Moon + Dynamic Choreography)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        low, high = float(env_low[i]), float(env_high[i])

        curve = np.sin(t * 1.15) * 0.045
        player_ang, player_lift, player_vel = player_choreography(t)

        # 1. Pastel Pink Sky + Stars
        frame = np.zeros((FB_H, FB_W, 3), dtype=np.uint8)
        sky_grad = np.clip(yy / (FB_H * 0.55), 0.0, 1.0)
        frame[:, :, 0] = (55 + 185 * sky_grad).astype(np.uint8)
        frame[:, :, 1] = (28 + 135 * sky_grad).astype(np.uint8)
        frame[:, :, 2] = (68 + 135 * sky_grad).astype(np.uint8)

        for s_idx in range(n_stars):
            sx = int((star_x[s_idx] - curve * 450.0 * star_spd[s_idx]) % FB_W)
            sy = int(star_y[s_idx])
            frame[sy, sx] = [255, 235, 245] if (i + s_idx) % 7 != 0 else [255, 255, 255]

        # 1b. Cute Mr. Teehee Moon Sprite dancing in the sky!
        beat = t * (BPM / 60.0)
        moon_cx = 260.0 - curve * 160.0
        moon_cy = 34.0 - abs(np.sin(beat * np.pi)) * 4.5 - low * 3.0
        moon_tilt = np.sin(beat * np.pi * 0.5) * 0.16
        moon_scale = 1.0 + low * 0.14

        # Expression cycles every 2 beats, snapping to starry 'O' or laugh on bright synth/hat hits
        expr_idx = int(beat * 0.5) % 4
        if high > 0.72:
            expr_idx = 2 if (int(beat) % 2 == 0) else 3

        # Soft pulsing pastel-pink glow behind moon
        pil_sky = Image.fromarray(frame, "RGB")
        draw_sky = ImageDraw.Draw(pil_sky)
        glow_r = int(25 * moon_scale)
        draw_sky.ellipse(
            [moon_cx - glow_r, moon_cy - glow_r, moon_cx + glow_r, moon_cy + glow_r],
            fill=(195, 110, 155),
        )
        frame = np.asarray(pil_sky, dtype=np.uint8).copy()

        m_rx, m_ry, m_col = moons[expr_idx]
        m_ct, m_st = np.cos(moon_tilt), np.sin(moon_tilt)
        mx = np.round(moon_cx + (m_rx * m_ct - m_ry * m_st) * moon_scale).astype(np.int32)
        my = np.round(moon_cy + (m_rx * m_st + m_ry * m_ct) * moon_scale).astype(np.int32)
        mv = (mx >= 0) & (mx < FB_W) & (my >= 0) & (my < FB_H)
        frame[my[mv], mx[mv]] = m_col[mv]

        # 2. Pastel Pink Curved 3D Half-Pipe Checkerboard
        curved_ang = cyl_ang + curve * (hit_z * hit_z) * 0.08
        in_pipe = (t_hit > 0.0) & (hit_z > 0.2) & (hit_z < 18.0) & (np.abs(curved_ang) <= 1.42)

        cu = np.floor(curved_ang * 4.5).astype(np.int32)
        cz = np.floor((hit_z + t * 11.5) * 1.6).astype(np.int32)
        chk = (cu + cz) & 1

        fog = np.clip(1.0 - (hit_z / 18.0), 0.22, 1.0)
        col_a = np.array([225.0, 125.0, 168.0])
        col_b = np.array([252.0, 205.0, 224.0]) if (int(t * 2) % 2 == 0) else np.array([245.0, 170.0, 195.0])

        pipe_col = np.where(chk[:, :, None] == 0, col_a, col_b) * fog[:, :, None]
        rail = in_pipe & (np.abs(curved_ang) > 1.30)
        pipe_col[rail] = [255.0, 235.0, 195.0]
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

        # 3. 3D-Projected Spinning Bottles of Mustard Oil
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

            if dt_b > 1.72 and abs(lane_ang - player_ang) < 0.42 and abs((b_lift - 0.14) - player_lift) < 0.35:
                b_item[0] = -99.0
                for _ in range(10):
                    sparkles.append([
                        float(rx_scr), float(ry_scr),
                        float(rng.uniform(-35, 35)), float(rng.uniform(-45, 5)),
                        0.45
                    ])
                continue

            spin_w = max(3, int((0.45 + 0.55 * abs(np.cos(t * 6.5 + t_spawn * 3.0))) * (38.0 / rz_p)))
            spr_h = max(4, int(38.0 / rz_p))
            blit_sprite(frame, bottle_rgb, bottle_mask, int(rx_scr), int(ry_scr), spin_w, spr_h)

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

        # 5. Blit Straight-On Tracksuit Mr. Teehee (with dynamic lean + jump lift!)
        shadow_proj = project_cyl(player_ang, 1.65, lift=0.0)
        if shadow_proj is not None:
            sh_x, sh_y, _ = shadow_proj
            sh_rx = max(5, int(12 - player_lift * 14))
            sh_ry = max(2, int(4 - player_lift * 4))
            pil_f = Image.fromarray(frame, "RGB")
            draw = ImageDraw.Draw(pil_f)
            draw.ellipse([sh_x - sh_rx, sh_y - sh_ry, sh_x + sh_rx, sh_y + sh_ry], fill=(135, 65, 100))
            frame = np.asarray(pil_f, dtype=np.uint8).copy()

        p_proj = project_cyl(player_ang, 1.65, lift=player_lift)
        if p_proj is not None:
            px_base, py_base, _ = p_proj
            # Lean into wall angle + carving velocity
            tilt = -player_ang * 0.92 - np.clip(player_vel * 0.14, -0.35, 0.35)
            ct, st_t = np.cos(tilt), np.sin(tilt)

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
        err = open("/tmp/ffmpeg_stage13g.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
