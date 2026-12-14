#!/usr/bin/env python3
"""
Stage 13 (Minimal v1): Sonic 2 "Ring Attack" Special Stage featuring Mr. Teehee!
Mode-13h / Genesis-inspired 320x180 -> 1280x720 nearest-neighbor:
- Curved 3D half-pipe trough with scrolling cobalt/cyan/orange checkerboard stripes
  that wind left/right along a sinusoidal track curve
- Starfield sky above the horizon
- 3D-projected spinning gold rings rushing down left/center/right lanes,
  bursting into gold sparkles when collected
- Animated running Mr. Teehee (pumping arms/legs + bobbing head) at the bottom of the half-pipe
Synced to stage3_b_full_cut.wav (128 BPM).
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/av-labs/assets/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/av-labs/out/stage13_sonic2_halfpipe.mp4"

FB_W, FB_H = 320, 180
OUT_W, OUT_H = 1280, 720
FPS = 30
BPM = 128.0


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


def make_ring_sprite(size: int = 24) -> tuple[np.ndarray, np.ndarray]:
    """Generates a crisp Genesis-style gold ring sprite (RGB + alpha mask)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = (xx - size * 0.5 + 0.5) / (size * 0.45)
    cy = (yy - size * 0.5 + 0.5) / (size * 0.45)
    r = np.sqrt(cx * cx + cy * cy)
    mask = (r >= 0.48) & (r <= 0.96)
    rgb = np.zeros((size, size, 3), dtype=np.uint8)
    # Gold shading + top-left specular highlight
    shade = np.clip(1.0 - (cx + cy) * 0.25, 0.45, 1.15)
    rgb[mask, 0] = np.clip(255 * shade[mask], 0, 255).astype(np.uint8)
    rgb[mask, 1] = np.clip(205 * shade[mask], 0, 255).astype(np.uint8)
    rgb[mask, 2] = np.clip(35 * shade[mask], 0, 255).astype(np.uint8)
    # Inner rim highlight
    rim = (r >= 0.52) & (r <= 0.62) & ((cx + cy) < 0.0)
    rgb[rim] = [255, 250, 180]
    return rgb, mask


def blit_sprite(frame: np.ndarray, spr_rgb: np.ndarray, spr_mask: np.ndarray, cx: int, cy: int, w: int, h: int):
    if w < 2 or h < 2:
        return
    sh, sw = spr_rgb.shape[:2]
    ys = np.linspace(0, sh - 1, h).astype(np.int32)
    xs = np.linspace(0, sw - 1, w).astype(np.int32)
    scaled_rgb = spr_rgb[ys[:, None], xs[None, :]]
    scaled_mask = spr_mask[ys[:, None], xs[None, :]]

    x0 = cx - w // 2
    y0 = cy - h // 2
    x1, y1 = x0 + w, y0 + h

    fx0, fy0 = max(0, x0), max(0, y0)
    fx1, fy1 = min(FB_W, x1), min(FB_H, y1)
    if fx0 >= fx1 or fy0 >= fy1:
        return

    sx0, sy0 = fx0 - x0, fy0 - y0
    sx1, sy1 = sx0 + (fx1 - fx0), sy0 + (fy1 - fy0)
    m = scaled_mask[sy0:sy1, sx0:sx1]
    frame[fy0:fy1, fx0:fx1][m] = scaled_rgb[sy0:sy1, sx0:sx1][m]


def main():
    t0 = time.time()
    num_frames, env_low, env_high = analyze_audio(WAV_PATH, FPS)

    # Load Mr. Teehee head sprite (34x40)
    head_w, head_h = 34, 40
    im_head = Image.open(PNG_PATH).convert("RGBA").resize((head_w, head_h), Image.BILINEAR)
    h_arr = np.asarray(im_head)
    head_rgb = h_arr[:, :, :3]
    head_mask = h_arr[:, :, 3] > 96

    ring_rgb, ring_mask = make_ring_sprite(24)

    # Starfield in sky (above horizon)
    rng = np.random.default_rng(1992)
    n_stars = 90
    star_x = rng.uniform(0, FB_W, n_stars).astype(np.float32)
    star_y = rng.uniform(2, 62, n_stars).astype(np.float32)
    star_spd = rng.uniform(0.3, 1.2, n_stars).astype(np.float32)

    # Precompute screen grid
    yy, xx = np.mgrid[0:FB_H, 0:FB_W].astype(np.float32)
    horizon_y = 58.0

    # Spawn deterministic ring arcs in 3 lanes (-0.65, 0.0, +0.65 radians on half-pipe)
    # Each ring: [z_spawn_time, lane_angle]
    rings = []
    for k in range(42):
        lane_group = (k // 4) % 3
        lane_ang = [-0.62, 0.0, 0.62][lane_group]
        rings.append([k * 0.38 + 0.3, lane_ang])

    sparkles = [] # [x, y, vx, vy, life]

    ffmpeg_log = open("/tmp/ffmpeg_stage13.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 13: Sonic 2 Half-Pipe + Mr. Teehee)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        low, high = float(env_low[i]), float(env_high[i])

        # Winding half-pipe curve (Sonic 2 style banking)
        curve_offset = np.sin(t * 1.15) * 38.0
        # Player runs toward the active ring lane smoothly
        player_ang = np.sin(t * 1.6) * 0.55

        # 1. Sky + Twinkling Parallax Stars
        frame = np.zeros((FB_H, FB_W, 3), dtype=np.uint8)
        # Deep Genesis indigo sky gradient
        sky_mask = yy < horizon_y
        sky_grad = np.clip(yy / horizon_y, 0.0, 1.0)
        frame[sky_mask, 0] = (10 + 28 * sky_grad[sky_mask]).astype(np.uint8)
        frame[sky_mask, 1] = (8 + 20 * sky_grad[sky_mask]).astype(np.uint8)
        frame[sky_mask, 2] = (38 + 75 * sky_grad[sky_mask]).astype(np.uint8)

        for s_idx in range(n_stars):
            sx = int((star_x[s_idx] - curve_offset * 0.4 * star_spd[s_idx]) % FB_W)
            sy = int(star_y[s_idx])
            bright = 180 if (i + s_idx) % 7 != 0 else 255
            frame[sy, sx] = [bright, bright, 255]

        # 2. Curved 3D Half-Pipe Checkerboard Track
        # Map pixels below horizon onto cylindrical trough coordinates
        dy = yy - horizon_y
        ground = dy > 0.5
        depth = np.zeros_like(yy)
        depth[ground] = 115.0 / (dy[ground] + 2.0)

        # Curve center shifts with depth (farther = more curved)
        track_cx = FB_W * 0.5 + curve_offset * np.clip(depth * 0.14, 0.0, 1.5)
        nx = (xx - track_cx) / (dy * 1.35 + 16.0) # normalized across pipe width (-1..1)

        # Cylindrical half-pipe wall mask (|nx| <= 1.18)
        in_pipe = ground & (np.abs(nx) <= 1.18)
        pipe_u = np.arcsin(np.clip(nx / 1.18, -1.0, 1.0)) # angle across trough (-pi/2 .. pi/2)
        pipe_z = depth + t * 14.0 # scrolling forward!

        # Checkerboard pattern in (pipe_u, pipe_z)
        cu = np.floor(pipe_u * 4.5).astype(np.int32)
        cz = np.floor(pipe_z * 1.2).astype(np.int32)
        chk = (cu + cz) & 1

        # Distant fog fade near horizon
        fog = np.clip((dy - 1.0) / 36.0, 0.15, 1.0)
        # Sonic 2 Special Stage vibrant blue/cyan & warm orange/amber checkerboard!
        col_a = np.array([18.0, 62.0, 185.0])
        col_b = np.array([25.0, 175.0, 245.0]) if (int(t * 2) % 2 == 0) else np.array([245.0, 115.0, 20.0])

        pipe_col = np.where(chk[:, :, None] == 0, col_a, col_b) * fog[:, :, None]
        # Bright neon side rails on edges of half-pipe
        rail = in_pipe & (np.abs(nx) > 1.06)
        pipe_col[rail] = [255.0, 210.0, 65.0]

        frame[in_pipe] = np.clip(pipe_col[in_pipe], 0, 255).astype(np.uint8)

        # 3. 3D-Projected Spinning Gold Rings rushing down the half-pipe
        for r_item in rings:
            t_spawn, lane_ang = r_item
            dt_r = t - t_spawn
            if dt_r < 0.0 or dt_r > 1.9:
                continue
            # z goes from far (depth ~ 18) to near player (depth ~ 1.1)
            z_cur = 18.0 * (1.0 - dt_r / 1.9) ** 1.7 + 1.05
            ry_scr = horizon_y + 115.0 / z_cur - 2.0
            if ry_scr < horizon_y or ry_scr > FB_H + 10:
                continue

            rcx = FB_W * 0.5 + curve_offset * np.clip(z_cur * 0.14, 0.0, 1.5)
            # Project lane_ang onto curved pipe trough
            rx_scr = rcx + np.sin(lane_ang) * 1.05 * ((ry_scr - horizon_y) * 1.35 + 16.0)
            ry_lift = ry_scr - np.cos(lane_ang) * 4.0 - (14.0 / z_cur)

            # Collection check when ring reaches player depth!
            if dt_r > 1.72 and abs(lane_ang - player_ang) < 0.35:
                r_item[0] = -99.0 # collected!
                for _ in range(10):
                    sparkles.append([
                        float(rx_scr), float(ry_lift),
                        float(rng.uniform(-35, 35)), float(rng.uniform(-45, 5)),
                        0.45
                    ])
                continue

            # 3D spin width modulation
            spin_w = max(2, int(abs(np.cos(t * 7.5 + t_spawn * 3.0)) * (28.0 / z_cur)))
            spr_h = max(3, int(28.0 / z_cur))
            blit_sprite(frame, ring_rgb, ring_mask, int(rx_scr), int(ry_lift), spin_w, spr_h)

        # 4. Update & draw ring-collection sparkles
        new_sparkles = []
        for sp in sparkles:
            sp[0] += sp[2] / FPS
            sp[1] += sp[3] / FPS
            sp[4] -= 1.0 / FPS
            if sp[4] > 0:
                sx, sy = int(sp[0]), int(sp[1])
                if 0 <= sx < FB_W - 1 and 0 <= sy < FB_H - 1:
                    frame[sy : sy + 2, sx : sx + 2] = [255, 240, 120]
                new_sparkles.append(sp)
        sparkles = new_sparkles

        # 5. Draw Running Mr. Teehee at the bottom of the half-pipe!
        px_base = int(FB_W * 0.5 + np.sin(player_ang) * 95.0)
        py_base = 148
        run_phase = t * (BPM / 60.0) * np.pi * 2.0 # locked to 128 BPM!
        bob = int(abs(np.sin(run_phase)) * -4.0 - low * 3.0)

        # Draw ground shadow + running legs & pumping arms with PIL
        pil_f = Image.fromarray(frame, "RGB")
        draw = ImageDraw.Draw(pil_f)

        # Shadow on pipe floor
        draw.ellipse([px_base - 14, py_base + 14, px_base + 14, py_base + 21], fill=(8, 18, 52))

        # Running legs (alternating stride)
        stride_l = np.sin(run_phase) * 10.0
        stride_r = np.sin(run_phase + np.pi) * 10.0
        lift_l = max(0.0, np.cos(run_phase)) * 6.0
        lift_r = max(0.0, np.cos(run_phase + np.pi)) * 6.0

        hip_y = py_base + 2 + bob
        # Left leg (Frutiger cyan/blue) + orange shoe
        draw.line([(px_base - 4, hip_y), (px_base - 5 + stride_l * 0.4, py_base + 14 - lift_l)], fill=(20, 185, 255), width=4)
        draw.rectangle([px_base - 8 + stride_l * 0.4, py_base + 12 - lift_l, px_base - 1 + stride_l * 0.4, py_base + 17 - lift_l], fill=(255, 110, 20))

        # Right leg
        draw.line([(px_base + 4, hip_y), (px_base + 5 + stride_r * 0.4, py_base + 14 - lift_r)], fill=(15, 130, 235), width=4)
        draw.rectangle([px_base + 2 + stride_r * 0.4, py_base + 12 - lift_r, px_base + 9 + stride_r * 0.4, py_base + 17 - lift_r], fill=(255, 110, 20))

        # Torso + pumping arms
        draw.rectangle([px_base - 7, hip_y - 12, px_base + 7, hip_y + 2], fill=(255, 115, 20))
        arm_l = np.sin(run_phase + np.pi) * 7.0
        arm_r = np.sin(run_phase) * 7.0
        draw.line([(px_base - 7, hip_y - 9), (px_base - 13, hip_y - 2 + arm_l)], fill=(20, 200, 255), width=3)
        draw.line([(px_base + 7, hip_y - 9), (px_base + 13, hip_y - 2 + arm_r)], fill=(20, 200, 255), width=3)

        frame = np.asarray(pil_f, dtype=np.uint8).copy()

        # Blit Mr. Teehee's bobbing head on top!
        blit_sprite(frame, head_rgb, head_mask, px_base, hip_y - 26, head_w, head_h)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage13.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
