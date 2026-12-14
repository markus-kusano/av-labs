#!/usr/bin/env python3
"""
Stage 13F (Straight-On Rear Run): Pastel-Pink Sonic 2 Half-Pipe featuring the Generated 16-Bit
Tracksuit Mr. Teehee Sprite (with Crocheted Cherry Hat!) + Mustard Oil Bottles.
Uses Frame 0 & Frame 1 + horizontally mirrored copies for a true 4-frame
alternating left/right run cycle, rotated sideways on the curved 3D walls.
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage14_b_stalking_sega_full.wav"
SHEET_PATH = "/home/antigravity/av-labs/assets/teehee_straight_rear_sheet.jpg"
OUT_MP4 = "/home/antigravity/av-labs/out/stage13f_straight_run.mp4"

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
    """
    Slices Frame 0 & Frame 1 from the 4-frame tracksuit sheet, chroma-keys #00FF00,
    and mirrors them horizontally to create a true 4-frame alternating run cycle:
    [F0 (L back), F1 (passing), Flip(F0) (R back), Flip(F1) (passing)].
    Returns list of (rx, ry, rgb) tuples anchored at bottom-center (feet).
    """
    im = Image.open(sheet_path).convert("RGB")
    fw = im.size[0] // 4

    def extract_frame(idx: int) -> Image.Image:
        crop = im.crop((idx * fw, 0, (idx + 1) * fw, im.size[1]))
        arr = np.asarray(crop).copy()
        r = arr[:, :, 0].astype(np.int32)
        g = arr[:, :, 1].astype(np.int32)
        b = arr[:, :, 2].astype(np.int32)

        # Chroma-key bright green background + suppress green spill on outer fringe
        bg = (g > 105) & (g - r > 28) & (g - b > 28)
        fg = ~bg
        ys, xs = np.where(fg)
        x0, x1 = xs.min(), xs.max() + 1
        y0, y1 = ys.min(), ys.max() + 1

        rgba = np.dstack([arr, (fg * 255).astype(np.uint8)])[y0:y1, x0:x1]
        # Downsample cleanly to crisp Genesis sprite size
        spr_im = Image.fromarray(rgba, "RGBA").resize((target_w, target_h), Image.NEAREST)
        return spr_im

    f0 = extract_frame(0)
    f1 = extract_frame(1)
    f2 = f0.transpose(Image.FLIP_LEFT_RIGHT)
    f3 = f1.transpose(Image.FLIP_LEFT_RIGHT)

    cycle = []
    for spr_im in (f0, f1, f2, f3):
        s_arr = np.asarray(spr_im)
        mask = s_arr[:, :, 3] > 128
        sy, sx = np.where(mask)
        # Anchor at bottom-center (feet at y=0, body extends upward to -target_h)
        rx = (sx - target_w * 0.5).astype(np.float32)
        ry = (sy - target_h).astype(np.float32)
        col = s_arr[sy, sx, :3].copy()
        cycle.append((rx, ry, col))
    return cycle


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


def main():
    t0 = time.time()
    num_frames, env_low, env_high = analyze_audio(WAV_PATH, FPS)

    run_cycle = load_run_cycle_sprites(SHEET_PATH, target_w=44, target_h=58)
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

    bottles = []
    for k in range(44):
        lane_group = (k // 4) % 3
        lane_ang = [-0.95, 0.0, 0.95][lane_group]
        bottles.append([k * 0.36 + 0.3, lane_ang])

    sparkles = []

    ffmpeg_log = open("/tmp/ffmpeg_stage13f.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 13F (Straight-On Rear Run): Tracksuit Sprite + Crocheted Cherry Hat)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        low, high = float(env_low[i]), float(env_high[i])

        curve = np.sin(t * 1.15) * 0.045
        player_ang = np.sin(t * 1.55) * 0.98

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

            spin_w = max(3, int((0.45 + 0.55 * abs(np.cos(t * 6.5 + t_spawn * 3.0))) * (38.0 / rz_p)))
            spr_h = max(4, int(38.0 / rz_p))
            blit_sprite(frame, bottle_rgb, bottle_mask, int(rx_scr), int(ry_scr), spin_w, spr_h)

        # 4. Golden Sparkles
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

        # 5. Blit Generated 16-Bit Tracksuit Mr. Teehee (4-frame mirrored run cycle!)
        p_proj = project_cyl(player_ang, 1.65, lift=0.0)
        if p_proj is not None:
            px_base, py_base, _ = p_proj
            tilt = -player_ang * 0.92
            ct, st_t = np.cos(tilt), np.sin(tilt)

            # Ground shadow on half-pipe wall
            pil_f = Image.fromarray(frame, "RGB")
            draw = ImageDraw.Draw(pil_f)
            draw.ellipse([px_base - 12, py_base - 4, px_base + 12, py_base + 4], fill=(135, 65, 100))
            frame = np.asarray(pil_f, dtype=np.uint8).copy()

            # 136 BPM 4-frame alternating run cycle
            beat_pos = t * (BPM / 60.0) * 4.0 # 2 half-beats per stride
            frame_idx = int(beat_pos) % 4
            s_rx, s_ry, s_col = run_cycle[frame_idx]

            # Subtle vertical bounce on stride
            bob = -abs(np.sin(beat_pos * np.pi * 0.5)) * 3.0 - low * 2.0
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
        err = open("/tmp/ffmpeg_stage13f.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
