#!/usr/bin/env python3
"""
Stage 13B: True 3D Cylindrical Half-Pipe Sonic 2 Special Stage featuring Mr. Teehee!
- Raycasted 3D U-shaped cylindrical half-pipe (walls curve steeply up the sides)
- Winding track curves + scrolling cobalt/cyan/orange checkerboard
- Mr. Teehee climbs up the curved walls & tilts sideways perpendicular to the pipe!
- 3D-projected spinning gold rings along left (-0.95 rad), center (0), right (+0.95 rad) walls
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage14_b_stalking_sega_full.wav"
PNG_PATH = "/home/antigravity/av-labs/assets/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/av-labs/out/stage13c_sonic2_sega_remix.mp4"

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


def make_ring_sprite(size: int = 24) -> tuple[np.ndarray, np.ndarray]:
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = (xx - size * 0.5 + 0.5) / (size * 0.45)
    cy = (yy - size * 0.5 + 0.5) / (size * 0.45)
    r = np.sqrt(cx * cx + cy * cy)
    mask = (r >= 0.48) & (r <= 0.96)
    rgb = np.zeros((size, size, 3), dtype=np.uint8)
    shade = np.clip(1.0 - (cx + cy) * 0.25, 0.45, 1.15)
    rgb[mask, 0] = np.clip(255 * shade[mask], 0, 255).astype(np.uint8)
    rgb[mask, 1] = np.clip(205 * shade[mask], 0, 255).astype(np.uint8)
    rgb[mask, 2] = np.clip(35 * shade[mask], 0, 255).astype(np.uint8)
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


def main():
    t0 = time.time()
    num_frames, env_low, env_high = analyze_audio(WAV_PATH, FPS)

    head_w, head_h = 32, 38
    im_head = Image.open(PNG_PATH).convert("RGBA").resize((head_w, head_h), Image.BILINEAR)
    h_arr = np.asarray(im_head)
    head_rgb = h_arr[:, :, :3]
    head_mask = h_arr[:, :, 3] > 96
    hy_i, hx_i = np.where(head_mask)
    h_rx = (hx_i - head_w * 0.5).astype(np.float32)
    h_ry = (hy_i - head_h * 0.5).astype(np.float32)
    h_col = head_rgb[hy_i, hx_i]

    ring_rgb, ring_mask = make_ring_sprite(24)

    rng = np.random.default_rng(1992)
    n_stars = 90
    star_x = rng.uniform(0, FB_W, n_stars).astype(np.float32)
    star_y = rng.uniform(2, 75, n_stars).astype(np.float32)
    star_spd = rng.uniform(0.3, 1.2, n_stars).astype(np.float32)

    # --- Precompute 3D Raycasted Cylinder Half-Pipe LUT ---
    # Camera at (0, cam_y, 0) looking along +Z with slight downward pitch
    yy, xx = np.mgrid[0:FB_H, 0:FB_W].astype(np.float32)
    focal = 155.0
    pitch = -0.14
    cp, sp = np.cos(pitch), np.sin(pitch)

    # Ray directions in camera space (x right, y up, z forward)
    rx = (xx - FB_W * 0.5) / focal
    ry_cam = (FB_H * 0.5 - yy) / focal
    rz_cam = np.ones_like(rx)
    # Rotate by camera pitch
    ry = ry_cam * cp + rz_cam * sp
    rz = -ry_cam * sp + rz_cam * cp
    norm = np.sqrt(rx * rx + ry * ry + rz * rz)
    rx /= norm; ry /= norm; rz /= norm

    # Cylinder of radius R=1.0 centered at (0, 1.0, z), camera at y_cam=0.68
    # (x)^2 + (y_cam + t*ry - 1.0)^2 = 1.0
    R = 1.0
    y0_c = 0.68 - R  # = -0.32
    A = rx * rx + ry * ry
    B = 2.0 * (y0_c * ry)
    C = y0_c * y0_c - R * R
    disc = B * B - 4.0 * A * C

    # Farther intersection (t > 0) hits the inner trough of the cylinder
    t_hit = np.where((disc > 0) & (A > 1e-6), (-B + np.sqrt(np.maximum(disc, 0.0))) / (2.0 * A + 1e-9), -1.0)
    hit_x = t_hit * rx
    hit_y = 0.68 + t_hit * ry
    hit_z = t_hit * rz

    # Angle around cylinder trough (-pi/2 = left wall, 0 = bottom, +pi/2 = right wall)
    cyl_ang = np.arctan2(hit_x, R - hit_y)
    # Keep lower/side half-pipe up to +-1.42 radians (~81 degrees up the walls!)
    in_pipe_base = (t_hit > 0.0) & (hit_z > 0.2) & (hit_z < 18.0) & (np.abs(cyl_ang) <= 1.42)

    # Spawn rings along left (-0.95 rad), center (0.0), and right (+0.95 rad) curved walls
    rings = []
    for k in range(44):
        lane_group = (k // 4) % 3
        lane_ang = [-0.95, 0.0, 0.95][lane_group]
        rings.append([k * 0.36 + 0.3, lane_ang])

    sparkles = []

    ffmpeg_log = open("/tmp/ffmpeg_stage13b.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 13B: True 3D Curved Half-Pipe)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        low, high = float(env_low[i]), float(env_high[i])

        # Track banking curve + Mr. Teehee climbing high up both walls!
        curve = np.sin(t * 1.15) * 0.045
        player_ang = np.sin(t * 1.55) * 0.98 # swings up to +-56 degrees on the curved walls!

        # 1. Sky + Stars
        frame = np.zeros((FB_H, FB_W, 3), dtype=np.uint8)
        sky_grad = np.clip(yy / (FB_H * 0.55), 0.0, 1.0)
        frame[:, :, 0] = (8 + 24 * sky_grad).astype(np.uint8)
        frame[:, :, 1] = (6 + 18 * sky_grad).astype(np.uint8)
        frame[:, :, 2] = (34 + 70 * sky_grad).astype(np.uint8)

        for s_idx in range(n_stars):
            sx = int((star_x[s_idx] - curve * 450.0 * star_spd[s_idx]) % FB_W)
            sy = int(star_y[s_idx])
            bright = 180 if (i + s_idx) % 7 != 0 else 255
            frame[sy, sx] = [bright, bright, 255]

        # 2. Curved 3D Half-Pipe Checkerboard
        # Apply subtle winding curve to hit_z / angle
        curved_ang = cyl_ang + curve * (hit_z * hit_z) * 0.08
        in_pipe = (t_hit > 0.0) & (hit_z > 0.2) & (hit_z < 18.0) & (np.abs(curved_ang) <= 1.42)

        cu = np.floor(curved_ang * 4.5).astype(np.int32)
        cz = np.floor((hit_z + t * 11.5) * 1.6).astype(np.int32)
        chk = (cu + cz) & 1

        fog = np.clip(1.0 - (hit_z / 18.0), 0.12, 1.0)
        col_a = np.array([18.0, 62.0, 185.0])
        col_b = np.array([25.0, 175.0, 245.0]) if (int(t * 2) % 2 == 0) else np.array([245.0, 115.0, 20.0])

        pipe_col = np.where(chk[:, :, None] == 0, col_a, col_b) * fog[:, :, None]
        rail = in_pipe & (np.abs(curved_ang) > 1.30)
        pipe_col[rail] = [255.0, 210.0, 65.0]
        frame[in_pipe] = np.clip(pipe_col[in_pipe], 0, 255).astype(np.uint8)

        # Helper to project 3D cylinder point (ang, z) -> screen (sx, sy)
        def project_cyl(ang_val: float, z_val: float, lift: float = 0.0):
            # Position on cylinder (radius R - lift)
            rr = R - lift
            wx = rr * np.sin(ang_val) - curve * (z_val * z_val) * 0.08
            wy = R - rr * np.cos(ang_val)
            # Transform to camera space (subtract cam_y=0.68, un-rotate pitch)
            cy_c = wy - 0.68
            cz_c = z_val
            ry_p = cy_c * cp - cz_c * sp
            rz_p = cy_c * sp + cz_c * cp
            if rz_p <= 0.1:
                return None
            sx = FB_W * 0.5 + (wx / rz_p) * focal
            sy = FB_H * 0.5 - (ry_p / rz_p) * focal
            return sx, sy, rz_p

        # 3. 3D-Projected Spinning Gold Rings along the curved walls
        for r_item in rings:
            t_spawn, lane_ang = r_item
            dt_r = t - t_spawn
            if dt_r < 0.0 or dt_r > 1.9:
                continue
            z_cur = 17.0 * (1.0 - dt_r / 1.9) ** 1.6 + 1.55
            proj_pt = project_cyl(lane_ang, z_cur, lift=0.14)
            if proj_pt is None:
                continue
            rx_scr, ry_scr, rz_p = proj_pt

            if dt_r > 1.72 and abs(lane_ang - player_ang) < 0.38:
                r_item[0] = -99.0
                for _ in range(10):
                    sparkles.append([
                        float(rx_scr), float(ry_scr),
                        float(rng.uniform(-35, 35)), float(rng.uniform(-45, 5)),
                        0.45
                    ])
                continue

            spin_w = max(2, int(abs(np.cos(t * 7.5 + t_spawn * 3.0)) * (36.0 / rz_p)))
            spr_h = max(3, int(36.0 / rz_p))
            blit_sprite(frame, ring_rgb, ring_mask, int(rx_scr), int(ry_scr), spin_w, spr_h)

        # 4. Sparkles
        new_sparkles = []
        for sp_item in sparkles:
            sp_item[0] += sp_item[2] / FPS
            sp_item[1] += sp_item[3] / FPS
            sp_item[4] -= 1.0 / FPS
            if sp_item[4] > 0:
                sx, sy = int(sp_item[0]), int(sp_item[1])
                if 0 <= sx < FB_W - 1 and 0 <= sy < FB_H - 1:
                    frame[sy : sy + 2, sx : sx + 2] = [255, 240, 120]
                new_sparkles.append(sp_item)
        sparkles = new_sparkles

        # 5. Running Mr. Teehee climbing & tilting sideways along the curved half-pipe!
        p_proj = project_cyl(player_ang, 1.65, lift=0.0)
        if p_proj is not None:
            px_base, py_base, _ = p_proj
            # Tilt perpendicular to the curved half-pipe wall!
            tilt = -player_ang * 0.92
            ct, st_t = np.cos(tilt), np.sin(tilt)

            def rot_pt(lx, ly):
                return (px_base + lx * ct - ly * st_t, py_base + lx * st_t + ly * ct)

            run_phase = t * (BPM / 60.0) * np.pi * 2.0
            bob = abs(np.sin(run_phase)) * -3.5 - low * 2.5

            pil_f = Image.fromarray(frame, "RGB")
            draw = ImageDraw.Draw(pil_f)

            # Shadow on wall
            sh_c = rot_pt(0, 0)
            draw.ellipse([sh_c[0] - 11, sh_c[1] - 4, sh_c[0] + 11, sh_c[1] + 4], fill=(8, 18, 52))

            stride_l = np.sin(run_phase) * 8.0
            stride_r = np.sin(run_phase + np.pi) * 8.0
            lift_l = max(0.0, np.cos(run_phase)) * 5.0
            lift_r = max(0.0, np.cos(run_phase + np.pi)) * 5.0

            hip_y = -13.0 + bob
            # Legs
            draw.line([rot_pt(-4, hip_y), rot_pt(-4 + stride_l * 0.4, -2 - lift_l)], fill=(20, 185, 255), width=4)
            draw.line([rot_pt( 4, hip_y), rot_pt( 4 + stride_r * 0.4, -2 - lift_r)], fill=(15, 130, 235), width=4)
            # Shoes
            f_l = rot_pt(-4 + stride_l * 0.4, -2 - lift_l)
            f_r = rot_pt( 4 + stride_r * 0.4, -2 - lift_r)
            draw.ellipse([f_l[0] - 3, f_l[1] - 3, f_l[0] + 3, f_l[1] + 3], fill=(255, 110, 20))
            draw.ellipse([f_r[0] - 3, f_r[1] - 3, f_r[0] + 3, f_r[1] + 3], fill=(255, 110, 20))

            # Torso + pumping arms
            draw.line([rot_pt(0, hip_y), rot_pt(0, hip_y - 12)], fill=(255, 115, 20), width=11)
            arm_l = np.sin(run_phase + np.pi) * 6.0
            arm_r = np.sin(run_phase) * 6.0
            draw.line([rot_pt(-6, hip_y - 9), rot_pt(-12, hip_y - 2 + arm_l)], fill=(20, 200, 255), width=3)
            draw.line([rot_pt( 6, hip_y - 9), rot_pt( 12, hip_y - 2 + arm_r)], fill=(20, 200, 255), width=3)

            frame = np.asarray(pil_f, dtype=np.uint8).copy()

            # Rotated Mr. Teehee head tilted sideways with her body!
            hc = rot_pt(0, hip_y - 25)
            head_px = np.round(hc[0] + (h_rx * ct - h_ry * st_t)).astype(np.int32)
            head_py = np.round(hc[1] + (h_rx * st_t + h_ry * ct)).astype(np.int32)
            hv = (head_px >= 0) & (head_px < FB_W) & (head_py >= 0) & (head_py < FB_H)
            frame[head_py[hv], head_px[hv]] = h_col[hv]

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage13b.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
