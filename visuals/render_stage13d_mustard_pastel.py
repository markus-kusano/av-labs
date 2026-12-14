#!/usr/bin/env python3
"""
Stage 13D: Pastel-Pink Sonic 2 Half-Pipe featuring Pixel-Art Mr. Teehee
with a Cherry Hat collecting Bottles of Mustard Oil!
Synced to stage14_b_stalking_sega_full.wav (136 BPM).
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage14_b_stalking_sega_full.wav"
PNG_PATH = "/home/antigravity/av-labs/assets/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/av-labs/out/stage13d_mustard_pastel.mp4"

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


def make_bayer_4x4() -> np.ndarray:
    return np.array([
        [0,  8,  2, 10],
        [12, 4, 14,  6],
        [3, 11,  1,  9],
        [15, 7, 13,  5],
    ], dtype=np.float32) / 16.0 - 0.5


def pixel_art_quantize(img_rgb: np.ndarray, levels: int = 6) -> np.ndarray:
    h, w, _ = img_rgb.shape
    bayer = make_bayer_4x4()
    tiled = np.tile(bayer, (h // 4 + 1, w // 4 + 1))[:h, :w, None]
    step = 255.0 / (levels - 1)
    dithered = img_rgb.astype(np.float32) + tiled * step * 0.75
    quant = np.round(np.clip(dithered, 0, 255) / step) * step
    return np.clip(quant, 0, 255).astype(np.uint8)


def make_mustard_oil_bottle(size: int = 24) -> tuple[np.ndarray, np.ndarray]:
    """Generates a 24x24 pixel-art bottle of golden mustard oil (RGB + alpha mask)."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # Bottle cap (dark crimson/brown)
    d.rectangle([9, 1, 14, 3], fill=(175, 35, 55, 255))
    # Bottle neck
    d.rectangle([10, 4, 13, 6], fill=(245, 215, 110, 255))
    # Bottle shoulders & body (rich golden mustard oil)
    d.polygon([(10, 6), (13, 6), (17, 10), (17, 21), (6, 21), (6, 10)], fill=(235, 178, 25, 255))
    # Darker golden oil shading on right edge
    d.rectangle([15, 10, 17, 21], fill=(195, 135, 12, 255))
    # Bright specular glass highlight on left
    d.line([(8, 10), (8, 19)], fill=(255, 245, 180, 255), width=1)
    # Cream label with yellow/red mustard band
    d.rectangle([7, 12, 16, 18], fill=(255, 248, 232, 255))
    d.rectangle([7, 14, 16, 16], fill=(230, 165, 18, 255))
    # Outline for crisp pixel-art readability
    arr = np.asarray(im)
    mask = arr[:, :, 3] > 128
    return arr[:, :, :3].copy(), mask


def make_pixel_head_with_cherry_hat(png_path: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Converts Mr. Teehee's face into chunky 16-bit pixel art (22x26 -> 32x38 NEAREST + Bayer)
    and adds a pastel pink/cream hat with a bright red cherry on top!
    Returns (h_rx, h_ry, h_col) relative to face center.
    """
    # Downsample to 22x26 then upscale NEAREST to 32x38 for authentic chunky pixel art
    im_raw = Image.open(png_path).convert("RGBA")
    im_small = im_raw.resize((22, 26), Image.BILINEAR)
    im_pix = im_small.resize((32, 38), Image.NEAREST)
    p_arr = np.asarray(im_pix)
    p_rgb = pixel_art_quantize(p_arr[:, :, :3], levels=6)
    p_mask = p_arr[:, :, 3] > 96

    # Create a taller canvas (36 x 54) so the hat + cherry sit cleanly on top of her head
    cw, ch = 36, 54
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    # Paste pixel-art face at bottom of canvas (y = 16..54)
    face_rgba = np.dstack([p_rgb, (p_mask * 255).astype(np.uint8)])
    canvas.paste(Image.fromarray(face_rgba, "RGBA"), (2, 16))

    d = ImageDraw.Draw(canvas)
    # Cute pastel cream/pink hat brim & crown sitting on top of her head (y = 7..18)
    d.ellipse([4, 14, 31, 19], fill=(255, 225, 235, 255), outline=(195, 110, 145, 255)) # brim
    d.rectangle([9, 8, 26, 15], fill=(250, 170, 200, 255))                              # crown
    d.rectangle([9, 13, 26, 15], fill=(255, 240, 245, 255))                             # ribbon band
    d.line([(9, 8), (26, 8)], fill=(255, 220, 235, 255), width=1)                       # crown highlight

    # Cherry on top! (stem + leaf + bright red cherry + specular dot)
    d.line([(18, 8), (21, 2)], fill=(75, 185, 85, 255), width=1)                        # green stem
    d.rectangle([21, 2, 23, 3], fill=(95, 210, 105, 255))                               # tiny leaf
    d.ellipse([14, 3, 20, 9], fill=(230, 28, 60, 255))                                  # red cherry
    d.point((16, 5), fill=(255, 220, 225, 255))                                         # specular shine

    full_arr = np.asarray(canvas)
    hy_i, hx_i = np.where(full_arr[:, :, 3] > 96)
    # Anchor origin around face center (y = 35)
    h_rx = (hx_i - cw * 0.5).astype(np.float32)
    h_ry = (hy_i - 35.0).astype(np.float32)
    h_col = full_arr[hy_i, hx_i, :3].copy()
    return h_rx, h_ry, h_col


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

    h_rx, h_ry, h_col = make_pixel_head_with_cherry_hat(PNG_PATH)
    bottle_rgb, bottle_mask = make_mustard_oil_bottle(24)

    rng = np.random.default_rng(1992)
    n_stars = 90
    star_x = rng.uniform(0, FB_W, n_stars).astype(np.float32)
    star_y = rng.uniform(2, 75, n_stars).astype(np.float32)
    star_spd = rng.uniform(0.3, 1.2, n_stars).astype(np.float32)

    # 3D Raycasted Cylinder Half-Pipe LUT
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

    # Spawn mustard oil bottles along left (-0.95 rad), center (0.0), right (+0.95 rad) curved walls
    bottles = []
    for k in range(44):
        lane_group = (k // 4) % 3
        lane_ang = [-0.95, 0.0, 0.95][lane_group]
        bottles.append([k * 0.36 + 0.3, lane_ang])

    sparkles = []

    ffmpeg_log = open("/tmp/ffmpeg_stage13d.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 13D: Pastel Pink + Mustard Oil + Cherry Hat)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        low, high = float(env_low[i]), float(env_high[i])

        curve = np.sin(t * 1.15) * 0.045
        player_ang = np.sin(t * 1.55) * 0.98

        # 1. Pastel Pink Sky + Twinkling Stars
        frame = np.zeros((FB_H, FB_W, 3), dtype=np.uint8)
        sky_grad = np.clip(yy / (FB_H * 0.55), 0.0, 1.0)
        frame[:, :, 0] = (55 + 185 * sky_grad).astype(np.uint8)
        frame[:, :, 1] = (28 + 135 * sky_grad).astype(np.uint8)
        frame[:, :, 2] = (68 + 135 * sky_grad).astype(np.uint8)

        for s_idx in range(n_stars):
            sx = int((star_x[s_idx] - curve * 450.0 * star_spd[s_idx]) % FB_W)
            sy = int(star_y[s_idx])
            frame[sy, sx] = [255, 235, 245] if (i + s_idx) % 7 != 0 else [255, 255, 255]

        # 2. Pastel Pink Curved 3D Half-Pipe Checkerboard
        curved_ang = cyl_ang + curve * (hit_z * hit_z) * 0.08
        in_pipe = (t_hit > 0.0) & (hit_z > 0.2) & (hit_z < 18.0) & (np.abs(curved_ang) <= 1.42)

        cu = np.floor(curved_ang * 4.5).astype(np.int32)
        cz = np.floor((hit_z + t * 11.5) * 1.6).astype(np.int32)
        chk = (cu + cz) & 1

        fog = np.clip(1.0 - (hit_z / 18.0), 0.22, 1.0)
        # Pastel Pink Palette matching Mr. Teehee's photo!
        col_a = np.array([225.0, 125.0, 168.0]) # warm rose-pink
        col_b = np.array([252.0, 205.0, 224.0]) if (int(t * 2) % 2 == 0) else np.array([245.0, 170.0, 195.0])

        pipe_col = np.where(chk[:, :, None] == 0, col_a, col_b) * fog[:, :, None]
        rail = in_pipe & (np.abs(curved_ang) > 1.30)
        pipe_col[rail] = [255.0, 235.0, 195.0] # warm cream-gold side rails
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

        # 3. 3D-Projected Spinning Bottles of Mustard Oil!
        for b_item in bottles:
            t_spawn, lane_ang = b_item
            dt_b = t - t_spawn
            if dt_b < 0.0 or dt_b > 1.9:
                continue
            z_cur = 17.0 * (1.0 - dt_b / 1.9) ** 1.6 + 1.55
            proj_pt = project_cyl(lane_ang, z_cur, lift=0.14)
            if proj_pt is None:
                continue
            rx_scr, ry_scr, rz_p = proj_pt

            if dt_b > 1.72 and abs(lane_ang - player_ang) < 0.38:
                b_item[0] = -99.0
                for _ in range(10):
                    sparkles.append([
                        float(rx_scr), float(ry_scr),
                        float(rng.uniform(-35, 35)), float(rng.uniform(-45, 5)),
                        0.45
                    ])
                continue

            # Subtle 3D spin width modulation on the bottle
            spin_w = max(3, int((0.45 + 0.55 * abs(np.cos(t * 6.5 + t_spawn * 3.0))) * (38.0 / rz_p)))
            spr_h = max(4, int(38.0 / rz_p))
            blit_sprite(frame, bottle_rgb, bottle_mask, int(rx_scr), int(ry_scr), spin_w, spr_h)

        # 4. Golden Mustard Oil Sparkles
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

        # 5. Running Pixel-Art Mr. Teehee with Cherry Hat climbing & tilting sideways!
        p_proj = project_cyl(player_ang, 1.65, lift=0.0)
        if p_proj is not None:
            px_base, py_base, _ = p_proj
            tilt = -player_ang * 0.92
            ct, st_t = np.cos(tilt), np.sin(tilt)

            def rot_pt(lx, ly):
                return (px_base + lx * ct - ly * st_t, py_base + lx * st_t + ly * ct)

            run_phase = t * (BPM / 60.0) * np.pi * 2.0
            bob = abs(np.sin(run_phase)) * -3.5 - low * 2.5

            pil_f = Image.fromarray(frame, "RGB")
            draw = ImageDraw.Draw(pil_f)

            sh_c = rot_pt(0, 0)
            draw.ellipse([sh_c[0] - 11, sh_c[1] - 4, sh_c[0] + 11, sh_c[1] + 4], fill=(135, 65, 100))

            stride_l = np.sin(run_phase) * 8.0
            stride_r = np.sin(run_phase + np.pi) * 8.0
            lift_l = max(0.0, np.cos(run_phase)) * 5.0
            lift_r = max(0.0, np.cos(run_phase + np.pi)) * 5.0

            hip_y = -13.0 + bob
            # Pastel pink/mint outfit & crimson-berry shoes
            draw.line([rot_pt(-4, hip_y), rot_pt(-4 + stride_l * 0.4, -2 - lift_l)], fill=(255, 230, 240), width=4)
            draw.line([rot_pt( 4, hip_y), rot_pt( 4 + stride_r * 0.4, -2 - lift_r)], fill=(235, 185, 205), width=4)
            f_l = rot_pt(-4 + stride_l * 0.4, -2 - lift_l)
            f_r = rot_pt( 4 + stride_r * 0.4, -2 - lift_r)
            draw.ellipse([f_l[0] - 3, f_l[1] - 3, f_l[0] + 3, f_l[1] + 3], fill=(225, 45, 85))
            draw.ellipse([f_r[0] - 3, f_r[1] - 3, f_r[0] + 3, f_r[1] + 3], fill=(225, 45, 85))

            draw.line([rot_pt(0, hip_y), rot_pt(0, hip_y - 12)], fill=(245, 130, 175), width=11)
            arm_l = np.sin(run_phase + np.pi) * 6.0
            arm_r = np.sin(run_phase) * 6.0
            draw.line([rot_pt(-6, hip_y - 9), rot_pt(-12, hip_y - 2 + arm_l)], fill=(255, 225, 235), width=3)
            draw.line([rot_pt( 6, hip_y - 9), rot_pt( 12, hip_y - 2 + arm_r)], fill=(255, 225, 235), width=3)

            frame = np.asarray(pil_f, dtype=np.uint8).copy()

            # Rotated Pixel-Art Mr. Teehee Head + Cherry Hat!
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
        err = open("/tmp/ffmpeg_stage13d.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
