#!/usr/bin/env python3
"""
Stage 16: Mega Man X Pastel Pink Cake Stage!
- Synced to Stage 15A LTJ Bukem-style Atmospheric DnB (168 BPM).
- Opens with a Mega Man X warp-in beam from the Sonic 2 Warp Portal flash.
- Features:
  * Mega Man X Mr. Teehee (pastel-pink/mint armor + crocheted cherry hat + X-Buster shots)
  * Rolling Donuts with Sprinkle Spikes
  * Helicopter Layer Cakes with Claw Arms dropping Cherry-Frosting Bombs
  * Beard Papa Enemies throwing Golden Cream Puff Bombs
  * Full pastel-pink sponge & dripping-frosting cake level with parallax cake castles & whipped-cream clouds.
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage15_a_bukem_dnb.wav"
MEGAMAN_SHEET = "/home/antigravity/av-labs/assets/teehee_megaman_sheet.jpg"
DONUT_SHEET = "/home/antigravity/av-labs/assets/donut_spike_sheet.jpg"
HELI_SHEET = "/home/antigravity/av-labs/assets/heli_cake_sheet.jpg"
BEARD_SHEET = "/home/antigravity/av-labs/assets/beard_papa_sheet.jpg"
OUT_MP4 = "/home/antigravity/av-labs/out/stage16_megaman_cake.mp4"

FB_W, FB_H = 320, 180
OUT_W, OUT_H = 1280, 720
FPS = 30
BPM = 168.0
GROUND_Y = 146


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


def chroma_extract(crop: Image.Image, target_w: int, target_h: int, green_thresh: int = 22) -> Image.Image:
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


def blit_rgba(frame: np.ndarray, spr_im: Image.Image, cx: float, cy: float, anchor_bottom: bool = True):
    arr = np.asarray(spr_im)
    sh, sw = arr.shape[:2]
    x0 = int(round(cx - sw * 0.5))
    y0 = int(round(cy - sh)) if anchor_bottom else int(round(cy - sh * 0.5))
    x1, y1 = x0 + sw, y0 + sh

    fx0, fy0 = max(0, x0), max(0, y0)
    fx1, fy1 = min(FB_W, x1), min(FB_H, y1)
    if fx0 >= fx1 or fy0 >= fy1:
        return
    sx0, sy0 = fx0 - x0, fy0 - y0
    sx1, sy1 = sx0 + (fx1 - fx0), sy0 + (fy1 - fy0)
    m = arr[sy0:sy1, sx0:sx1, 3] > 128
    frame[fy0:fy1, fx0:fx1][m] = arr[sy0:sy1, sx0:sx1, :3][m]


def make_cherry_bomb_sprite(size: int = 16) -> Image.Image:
    """Striped pink-and-cream frosting bomb with a cherry fuse (matching Heli Cake!)."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 4, 13, 15], fill=(248, 150, 190, 255), outline=(145, 45, 95, 255))
    d.arc([3, 5, 12, 14], 200, 340, fill=(255, 240, 245, 255), width=2)
    d.line([(8, 4), (10, 1)], fill=(95, 165, 85, 255), width=1)
    d.ellipse([9, 0, 12, 3], fill=(235, 35, 65, 255))
    return im


def make_creampuff_sprite(size: int = 14) -> Image.Image:
    """Golden glowing Beard Papa cream puff bomb."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([1, 2, 12, 12], fill=(255, 230, 130, 255))
    d.ellipse([2, 3, 11, 11], fill=(235, 175, 65, 255), outline=(155, 95, 25, 255))
    d.rectangle([3, 6, 10, 8], fill=(255, 248, 215, 255))  # whipped cream filling!
    return im


def make_cake_tile_strip(w: int = 32, h: int = 34) -> np.ndarray:
    """Repeatable 16-bit pastel-pink strawberry cake tile (dripping icing + sponge + jam)."""
    im = Image.new("RGB", (w, h), (255, 224, 188))
    d = ImageDraw.Draw(im)
    # Strawberry jam middle layer
    d.rectangle([0, 16, w, 20], fill=(235, 92, 138))
    d.rectangle([0, 21, w, h], fill=(248, 208, 170))
    # Subtle sponge crumb speckles
    for sx, sy in [(4, 12), (14, 13), (24, 11), (8, 26), (20, 28), (29, 24)]:
        d.point((sx, sy), fill=(228, 178, 135))
    # Top pastel-pink frosting with cute scalloped drips
    d.rectangle([0, 0, w, 8], fill=(252, 165, 204))
    d.rectangle([0, 0, w, 2], fill=(255, 225, 238))
    for dx in range(0, w, 8):
        d.ellipse([dx, 5, dx + 7, 11], fill=(252, 165, 204))
        d.ellipse([dx + 2, 6, dx + 5, 10], fill=(245, 135, 185))
    # Sprinkles & tiny cherry on top
    for spx, spy, col in [(5, 3, (175, 245, 225)), (13, 4, (255, 235, 130)), (22, 3, (255, 255, 255))]:
        d.rectangle([spx, spy, spx + 2, spy + 1], fill=col)
    d.ellipse([26, 0, 30, 4], fill=(235, 42, 75))
    return np.asarray(im, dtype=np.uint8)


def draw_cake_platform(frame: np.ndarray, x: int, y: int, w: int, h: int = 16):
    """Floating pastel-pink cake platform with dripping icing."""
    if x + w < 0 or x >= FB_W:
        return
    pil_f = Image.fromarray(frame, "RGB")
    d = ImageDraw.Draw(pil_f)
    d.rectangle([x, y + 4, x + w, y + h], fill=(255, 222, 185), outline=(185, 115, 145))
    d.rectangle([x, y + 9, x + w, y + 12], fill=(235, 92, 138))
    d.rectangle([x, y, x + w, y + 6], fill=(252, 165, 204))
    d.rectangle([x + 1, y + 1, x + w - 1, y + 2], fill=(255, 230, 242))
    for dx in range(x, x + w - 4, 8):
        d.ellipse([dx, y + 4, dx + 6, y + 9], fill=(252, 165, 204))
    frame[:] = np.asarray(pil_f, dtype=np.uint8)


def main():
    t0 = time.time()
    num_frames, env_low, env_high = analyze_audio(WAV_PATH, FPS)

    # Load generated sprites
    mm_im = Image.open(MEGAMAN_SHEET).convert("RGB")
    fw_mm = mm_im.size[0] // 4
    mm_idle = chroma_extract(mm_im.crop((0, 0, fw_mm, mm_im.size[1])), 36, 44)
    mm_run1 = chroma_extract(mm_im.crop((fw_mm, 0, 2 * fw_mm, mm_im.size[1])), 36, 44)
    mm_run2 = chroma_extract(mm_im.crop((2 * fw_mm, 0, 3 * fw_mm, mm_im.size[1])), 36, 44)
    mm_jump = chroma_extract(mm_im.crop((3 * fw_mm, 0, 4 * fw_mm, mm_im.size[1])), 36, 46)

    dn_im = Image.open(DONUT_SHEET).convert("RGB")
    fw_dn = dn_im.size[0] // 2
    dn_0 = chroma_extract(dn_im.crop((0, 0, fw_dn, dn_im.size[1])), 30, 30)
    dn_1 = chroma_extract(dn_im.crop((fw_dn, 0, 2 * fw_dn, dn_im.size[1])), 30, 30)
    dn_frames = [dn_0, dn_1, dn_0.transpose(Image.FLIP_LEFT_RIGHT), dn_1.transpose(Image.FLIP_LEFT_RIGHT)]

    hc_im = Image.open(HELI_SHEET).convert("RGB")
    fw_hc = hc_im.size[0] // 2
    hc_0 = chroma_extract(hc_im.crop((0, 0, fw_hc, hc_im.size[1])), 44, 52)
    hc_1 = chroma_extract(hc_im.crop((fw_hc, 0, 2 * fw_hc, hc_im.size[1])), 44, 54)

    bp_im = Image.open(BEARD_SHEET).convert("RGB")
    fw_bp = bp_im.size[0] // 2
    # Flip horizontally so Beard Papa faces LEFT toward Mr. Teehee!
    bp_hold = chroma_extract(bp_im.crop((0, 0, fw_bp, bp_im.size[1])), 42, 42).transpose(Image.FLIP_LEFT_RIGHT)
    bp_throw = chroma_extract(bp_im.crop((fw_bp, 0, 2 * fw_bp, bp_im.size[1])), 44, 42).transpose(Image.FLIP_LEFT_RIGHT)

    cherry_bomb_im = make_cherry_bomb_sprite(16)
    creampuff_im = make_creampuff_sprite(14)
    cake_tile = make_cake_tile_strip(32, 34)

    rng = np.random.default_rng(1993)
    yy, xx = np.mgrid[0:FB_H, 0:FB_W].astype(np.float32)

    # World entities (in scrolling world-X coordinates!)
    platforms = [
        (240, 108, 72),
        (430, 96, 68),
        (650, 106, 80),
        (860, 94, 72),
        (1090, 106, 76),
    ]

    # Rolling Spiked Donuts
    donuts = [
        {"x": 310.0, "vx": -55.0, "alive": True},
        {"x": 580.0, "vx": -62.0, "alive": True},
        {"x": 890.0, "vx": -58.0, "alive": True},
        {"x": 1180.0, "vx": -64.0, "alive": True},
    ]

    # Helicopter Layer Cakes dropping Cherry-Frosting Bombs
    helis = [
        {"x": 340.0, "y": 46.0, "vx": -28.0, "dropped": False, "drop_x": 270.0, "alive": True},
        {"x": 740.0, "y": 42.0, "vx": -30.0, "dropped": False, "drop_x": 670.0, "alive": True},
        {"x": 1060.0, "y": 48.0, "vx": -28.0, "dropped": False, "drop_x": 980.0, "alive": True},
    ]

    # Beard Papa Enemies throwing Cream Puff Bombs
    beards = [
        {"x": 292.0, "y": 108.0, "last_throw": -1.0, "alive": True},
        {"x": 515.0, "y": float(GROUND_Y), "last_throw": -1.0, "alive": True},
        {"x": 705.0, "y": 106.0, "last_throw": -1.0, "alive": True},
        {"x": 955.0, "y": float(GROUND_Y), "last_throw": -1.0, "alive": True},
        {"x": 1140.0, "y": 106.0, "last_throw": -1.0, "alive": True},
    ]

    projectiles = []  # {"type": "buster"|"cherry_bomb"|"creampuff", "x", "y", "vx", "vy"}
    explosions = []   # {"x", "y", "age"}
    last_shot_t = -1.0

    ffmpeg_log = open("/tmp/ffmpeg_stage16.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 16: Mega Man X Pastel Pink Cake World)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        low, high = float(env_low[i]), float(env_high[i])

        # Player world X & choreography (warp-in for first 0.55s, then dash & platform jumps!)
        if t < 0.55:
            world_x = 80.0
            player_y = float(GROUND_Y)
            is_jumping = False
        else:
            world_x = 80.0 + (t - 0.55) * 76.0
            # Platform & donut jump arcs
            jump_windows = [
                (2.05, 2.85, 52.0),   # jump onto platform 1 / over donut 1
                (4.35, 5.15, 56.0),   # jump onto platform 2
                (6.25, 6.95, 48.0),   # jump over donut 2
                (7.35, 8.20, 52.0),   # jump onto platform 3
                (10.05, 10.95, 56.0), # jump onto platform 4
                (12.95, 13.85, 52.0), # jump onto platform 5
            ]
            j_lift = 0.0
            for j0, j1, pk in jump_windows:
                if j0 <= t <= j1:
                    u = (t - j0) / (j1 - j0)
                    j_lift = max(j_lift, 4.0 * u * (1.0 - u) * pk)
            player_y = float(GROUND_Y) - j_lift
            is_jumping = j_lift > 3.0

        cam_x = world_x - 76.0

        # 1. Pastel Pink & Lavender Cake Sky + Parallax Cake Castles & Whipped Cream Clouds
        frame = np.zeros((FB_H, FB_W, 3), dtype=np.uint8)
        sky_g = np.clip(yy / GROUND_Y, 0.0, 1.0)
        frame[:, :, 0] = (145 + 108 * sky_g).astype(np.uint8)
        frame[:, :, 1] = (105 + 105 * sky_g).astype(np.uint8)
        frame[:, :, 2] = (185 + 55 * sky_g).astype(np.uint8)

        pil_bg = Image.fromarray(frame, "RGB")
        d_bg = ImageDraw.Draw(pil_bg)

        # Distant multi-tier pastel cake castles (0.2x parallax)
        for c_idx in range(8):
            cx_castle = int((c_idx * 110 - cam_x * 0.20) % 880) - 60
            # Tier 1 + Tier 2 + icing roof
            d_bg.rectangle([cx_castle, 92, cx_castle + 64, GROUND_Y], fill=(235, 165, 202))
            d_bg.rectangle([cx_castle + 12, 66, cx_castle + 52, 92], fill=(245, 182, 214))
            d_bg.rectangle([cx_castle + 26, 46, cx_castle + 38, 66], fill=(252, 205, 228))
            d_bg.polygon([(cx_castle + 24, 46), (cx_castle + 32, 34), (cx_castle + 40, 46)], fill=(255, 125, 175))
            d_bg.rectangle([cx_castle, 92, cx_castle + 64, 96], fill=(255, 232, 242))

        # Fluffy whipped-cream clouds (0.35x parallax)
        for cl_idx in range(7):
            clx = int((cl_idx * 95 - cam_x * 0.35) % 665) - 50
            cly = 24 + (cl_idx % 3) * 18
            d_bg.ellipse([clx, cly, clx + 34, cly + 14], fill=(255, 245, 250))
            d_bg.ellipse([clx + 8, cly - 6, clx + 26, cly + 10], fill=(255, 250, 252))

        frame = np.asarray(pil_bg, dtype=np.uint8).copy()

        # 2. Pastel Pink Cake Ground & Floating Cake Platforms
        scroll_off = int(cam_x) % 32
        for tx in range(-scroll_off, FB_W, 32):
            w_clip = min(32, FB_W - tx)
            x_dst0 = max(0, tx)
            x_src0 = x_dst0 - tx
            if w_clip > x_src0:
                frame[GROUND_Y : GROUND_Y + 34, x_dst0 : tx + w_clip] = cake_tile[:, x_src0:w_clip]

        for px, py, pw in platforms:
            draw_cake_platform(frame, int(px - cam_x), py, pw, 16)

        # 3. Fire Mega Man X-Buster Shots on beat/enemies
        if t >= 0.7 and (t - last_shot_t) >= 0.52:
            last_shot_t = t
            projectiles.append({
                "type": "buster",
                "x": world_x + 18.0,
                "y": player_y - 22.0,
                "vx": 220.0,
                "vy": 0.0,
            })

        # 4. Update & Draw Rolling Spiked Donuts
        for dn in donuts:
            if not dn["alive"]:
                continue
            dn["x"] += dn["vx"] / FPS
            sx = dn["x"] - cam_x
            if -40 <= sx <= FB_W + 40:
                d_spr = dn_frames[int(t * 10.0) % 4]
                blit_rgba(frame, d_spr, sx, float(GROUND_Y), anchor_bottom=True)

        # 5. Update & Draw Helicopter Layer Cakes dropping Cherry Bombs
        for hc in helis:
            if not hc["alive"]:
                continue
            hc["x"] += hc["vx"] / FPS
            hc_y = hc["y"] + np.sin(t * 5.0 + hc["x"] * 0.05) * 4.0
            sx = hc["x"] - cam_x
            if not hc["dropped"] and (hc["x"] - world_x) < 120.0:
                hc["dropped"] = True
                projectiles.append({
                    "type": "cherry_bomb",
                    "x": hc["x"],
                    "y": hc_y + 22.0,
                    "vx": -18.0,
                    "vy": 25.0,
                })
            if -50 <= sx <= FB_W + 50:
                h_spr = hc_1 if hc["dropped"] else hc_0
                blit_rgba(frame, h_spr, sx, hc_y, anchor_bottom=False)

        # 6. Update & Draw Beard Papa Enemies throwing Cream Puff Bombs
        for bp in beards:
            if not bp["alive"]:
                continue
            sx = bp["x"] - cam_x
            if 40 <= sx <= FB_W + 20 and (t - bp["last_throw"]) >= 1.35:
                bp["last_throw"] = t
                projectiles.append({
                    "type": "creampuff",
                    "x": bp["x"] - 16.0,
                    "y": bp["y"] - 24.0,
                    "vx": -115.0,
                    "vy": -95.0,
                })
            if -45 <= sx <= FB_W + 45:
                is_throwing = (t - bp["last_throw"]) < 0.30
                b_spr = bp_throw if is_throwing else bp_hold
                blit_rgba(frame, b_spr, sx, bp["y"], anchor_bottom=True)

        # 7. Update & Draw Projectiles + Collisions
        new_proj = []
        for pr in projectiles:
            pr["x"] += pr["vx"] / FPS
            pr["y"] += pr["vy"] / FPS
            if pr["type"] in ("cherry_bomb", "creampuff"):
                pr["vy"] += 185.0 / FPS  # gravity arc!

            px_s = pr["x"] - cam_x
            py_s = pr["y"]

            if pr["type"] == "buster":
                # Check hits on donuts, beards, helis
                hit = False
                for dn in donuts:
                    if dn["alive"] and abs(pr["x"] - dn["x"]) < 18 and abs(pr["y"] - (GROUND_Y - 14)) < 18:
                        dn["alive"] = False
                        explosions.append({"x": dn["x"], "y": GROUND_Y - 14.0, "age": 0.0})
                        hit = True
                        break
                if not hit:
                    for bp in beards:
                        if bp["alive"] and abs(pr["x"] - bp["x"]) < 20 and abs(pr["y"] - (bp["y"] - 20)) < 22:
                            bp["alive"] = False
                            explosions.append({"x": bp["x"], "y": bp["y"] - 20.0, "age": 0.0})
                            hit = True
                            break
                if hit or px_s > FB_W + 20:
                    continue
                pil_p = Image.fromarray(frame, "RGB")
                dp = ImageDraw.Draw(pil_p)
                dp.ellipse([px_s - 6, py_s - 3, px_s + 6, py_s + 3], fill=(125, 245, 255))
                dp.ellipse([px_s - 3, py_s - 2, px_s + 4, py_s + 2], fill=(255, 255, 255))
                frame = np.asarray(pil_p, dtype=np.uint8).copy()
                new_proj.append(pr)

            elif pr["type"] == "cherry_bomb":
                if py_s >= GROUND_Y - 4:
                    explosions.append({"x": pr["x"], "y": float(GROUND_Y - 6), "age": 0.0})
                    continue
                blit_rgba(frame, cherry_bomb_im, px_s, py_s, anchor_bottom=False)
                new_proj.append(pr)

            elif pr["type"] == "creampuff":
                if py_s >= GROUND_Y - 4:
                    explosions.append({"x": pr["x"], "y": float(GROUND_Y - 6), "age": 0.0})
                    continue
                blit_rgba(frame, creampuff_im, px_s, py_s, anchor_bottom=False)
                new_proj.append(pr)
        projectiles = new_proj

        # 8. Draw 16-bit Frosting/Starlight Explosions
        new_exp = []
        for ex in explosions:
            ex["age"] += 1.0 / FPS
            if ex["age"] < 0.36:
                ex_s = ex["x"] - cam_x
                ey_s = ex["y"]
                rad = int(6 + ex["age"] * 48)
                pil_e = Image.fromarray(frame, "RGB")
                de = ImageDraw.Draw(pil_e)
                col_e = (255, 240, 165) if int(ex["age"] * 30) % 2 == 0 else (255, 165, 215)
                de.ellipse([ex_s - rad, ey_s - rad, ex_s + rad, ey_s + rad], outline=col_e, width=2)
                for k_e in range(6):
                    a_e = k_e * np.pi / 3.0 + ex["age"] * 6.0
                    de.rectangle([ex_s + np.cos(a_e) * rad - 1, ey_s + np.sin(a_e) * rad - 1,
                                  ex_s + np.cos(a_e) * rad + 1, ey_s + np.sin(a_e) * rad + 1], fill=(255, 255, 255))
                frame = np.asarray(pil_e, dtype=np.uint8).copy()
                new_exp.append(ex)
        explosions = new_exp

        # 9. Draw Mega Man X Mr. Teehee (with Warp-In Beam for t < 0.55s!)
        px_player = world_x - cam_x
        if t < 0.55:
            u_w = t / 0.55
            beam_y = u_w * player_y
            pil_w = Image.fromarray(frame, "RGB")
            dw = ImageDraw.Draw(pil_w)
            dw.rectangle([px_player - 4, max(0, beam_y - 60), px_player + 4, beam_y], fill=(255, 210, 240))
            dw.rectangle([px_player - 2, max(0, beam_y - 60), px_player + 2, beam_y], fill=(255, 255, 255))
            frame = np.asarray(pil_w, dtype=np.uint8).copy()
            if u_w > 0.78:
                blit_rgba(frame, mm_idle, px_player, player_y, anchor_bottom=True)
        else:
            if is_jumping:
                p_spr = mm_jump
            else:
                beat_pos = t * (BPM / 60.0) * 2.0
                p_spr = [mm_run1, mm_run2][int(beat_pos) % 2]
            blit_rgba(frame, p_spr, px_player, player_y, anchor_bottom=True)

        # Fade-in from Stage 13O's Warp Flash on first 0.35s!
        if t < 0.35:
            fa = (1.0 - t / 0.35) ** 1.5
            flash_col = np.array([255.0, 238.0, 250.0])
            frame = np.clip(frame * (1.0 - fa) + flash_col * fa, 0, 255).astype(np.uint8)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage16.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
