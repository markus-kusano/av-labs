#!/usr/bin/env python3
"""
Stage 16C: Dynamic & Dire Mega Man X Pastel Pink Cake Battle!
- Uses a real reactive physics + lookahead AI for Mr. Teehee (no hand-timed jump keyframes!):
  she scans ahead for rolling donuts, falling cherry bombs, and cream puffs, jumping,
  backstepping, platforming, and firing X-Buster bursts dynamically!
- Multi-HP enemies (Beard Papa HP=3, Helicopter Cake HP=3, Spiked Donut HP=2) with
  white hit-flash, ensuring enemies enter well into frame and unleash barrages before falling.
- Classic Mega Man X pastel-pink HP bar + denser, more dire enemy waves synced to 168 BPM DnB.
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
OUT_MP4 = "/home/antigravity/av-labs/out/stage16c_dire_battle.mp4"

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


def blit_rgba(frame: np.ndarray, spr_im: Image.Image, cx: float, cy: float, anchor_bottom: bool = True, flash_white: bool = False):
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
    if flash_white:
        frame[fy0:fy1, fx0:fx1][m] = [255, 255, 255]
    else:
        frame[fy0:fy1, fx0:fx1][m] = arr[sy0:sy1, sx0:sx1, :3][m]


def make_cherry_bomb_sprite(size: int = 16) -> Image.Image:
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 4, 13, 15], fill=(248, 150, 190, 255), outline=(145, 45, 95, 255))
    d.arc([3, 5, 12, 14], 200, 340, fill=(255, 240, 245, 255), width=2)
    d.line([(8, 4), (10, 1)], fill=(95, 165, 85, 255), width=1)
    d.ellipse([9, 0, 12, 3], fill=(235, 35, 65, 255))
    return im


def make_creampuff_sprite(size: int = 14) -> Image.Image:
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([1, 2, 12, 12], fill=(255, 230, 130, 255))
    d.ellipse([2, 3, 11, 11], fill=(235, 175, 65, 255), outline=(155, 95, 25, 255))
    d.rectangle([3, 6, 10, 8], fill=(255, 248, 215, 255))
    return im


def make_cake_tile_strip(w: int = 32, h: int = 34) -> np.ndarray:
    im = Image.new("RGB", (w, h), (255, 224, 188))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 16, w, 20], fill=(235, 92, 138))
    d.rectangle([0, 21, w, h], fill=(248, 208, 170))
    for sx, sy in [(4, 12), (14, 13), (24, 11), (8, 26), (20, 28), (29, 24)]:
        d.point((sx, sy), fill=(228, 178, 135))
    d.rectangle([0, 0, w, 8], fill=(252, 165, 204))
    d.rectangle([0, 0, w, 2], fill=(255, 225, 238))
    for dx in range(0, w, 8):
        d.ellipse([dx, 5, dx + 7, 11], fill=(252, 165, 204))
        d.ellipse([dx + 2, 6, dx + 5, 10], fill=(245, 135, 185))
    for spx, spy, col in [(5, 3, (175, 245, 225)), (13, 4, (255, 235, 130)), (22, 3, (255, 255, 255))]:
        d.rectangle([spx, spy, spx + 2, spy + 1], fill=col)
    d.ellipse([26, 0, 30, 4], fill=(235, 42, 75))
    return np.asarray(im, dtype=np.uint8)


def draw_cake_platform(frame: np.ndarray, x: int, y: int, w: int, h: int = 16):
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


def draw_mmx_hud(frame: np.ndarray, hp: int, max_hp: int = 16):
    """Classic Mega Man X vertical pastel-pink health bar in the top-left!"""
    pil_h = Image.fromarray(frame, "RGB")
    dh = ImageDraw.Draw(pil_h)
    dh.rectangle([10, 12, 20, 66], fill=(45, 22, 52), outline=(255, 240, 248))
    for seg in range(max_hp):
        sy = 62 - seg * 3
        col = (255, 145, 205) if seg < hp else (75, 45, 82)
        dh.rectangle([12, sy, 18, sy + 1], fill=col)
    frame[:] = np.asarray(pil_h, dtype=np.uint8)


def main():
    t0 = time.time()
    num_frames, env_low, env_high = analyze_audio(WAV_PATH, FPS)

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
    bp_hold = chroma_extract(bp_im.crop((0, 0, fw_bp, bp_im.size[1])), 42, 42).transpose(Image.FLIP_LEFT_RIGHT)
    bp_throw = chroma_extract(bp_im.crop((fw_bp, 0, 2 * fw_bp, bp_im.size[1])), 44, 42).transpose(Image.FLIP_LEFT_RIGHT)

    cherry_bomb_im = make_cherry_bomb_sprite(16)
    creampuff_im = make_creampuff_sprite(14)
    cake_tile = make_cake_tile_strip(32, 34)

    yy, xx = np.mgrid[0:FB_H, 0:FB_W].astype(np.float32)

    platforms = [
        (220, 108, 72),
        (390, 96, 68),
        (560, 106, 80),
        (730, 94, 72),
        (900, 106, 76),
    ]

    # Multi-HP enemies arranged in intense overlapping waves!
    donuts = [
        {"x": 270.0, "vx": -58.0, "hp": 2, "flash": 0.0, "alive": True},
        {"x": 460.0, "vx": -64.0, "hp": 2, "flash": 0.0, "alive": True},
        {"x": 650.0, "vx": -60.0, "hp": 2, "flash": 0.0, "alive": True},
        {"x": 810.0, "vx": -66.0, "hp": 2, "flash": 0.0, "alive": True},
        {"x": 980.0, "vx": -68.0, "hp": 2, "flash": 0.0, "alive": True},
    ]

    helis = [
        {"x": 295.0, "y": 44.0, "vx": -26.0, "hp": 3, "flash": 0.0, "drops": 0, "next_drop": 1.6, "alive": True},
        {"x": 540.0, "y": 42.0, "vx": -28.0, "hp": 3, "flash": 0.0, "drops": 0, "next_drop": 4.5, "alive": True},
        {"x": 760.0, "y": 46.0, "vx": -26.0, "hp": 3, "flash": 0.0, "drops": 0, "next_drop": 7.6, "alive": True},
        {"x": 960.0, "y": 40.0, "vx": -24.0, "hp": 3, "flash": 0.0, "drops": 0, "next_drop": 10.8, "alive": True},
    ]

    beards = [
        {"x": 268.0, "y": 108.0, "hp": 3, "flash": 0.0, "last_throw": -1.0, "alive": True},
        {"x": 335.0, "y": float(GROUND_Y), "hp": 3, "flash": 0.0, "last_throw": -1.0, "alive": True},
        {"x": 438.0, "y": 96.0, "hp": 3, "flash": 0.0, "last_throw": -1.0, "alive": True},
        {"x": 612.0, "y": 106.0, "hp": 3, "flash": 0.0, "last_throw": -1.0, "alive": True},
        {"x": 775.0, "y": 94.0, "hp": 3, "flash": 0.0, "last_throw": -1.0, "alive": True},
        {"x": 855.0, "y": float(GROUND_Y), "hp": 3, "flash": 0.0, "last_throw": -1.0, "alive": True},
        {"x": 950.0, "y": 106.0, "hp": 3, "flash": 0.0, "last_throw": -1.0, "alive": True},
    ]

    # Reactive Player Physics & AI State
    world_x = 80.0
    player_y = float(GROUND_Y)
    vy = 0.0
    on_ground = True
    player_hp = 16
    hurt_flash = 0.0
    cam_x = 4.0

    projectiles = []
    explosions = []
    last_shot_t = -1.0

    ffmpeg_log = open("/tmp/ffmpeg_stage16c.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 16C: Reactive AI + Multi-HP Dire Mega Man X Battle)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        dt = 1.0 / FPS
        low, high = float(env_low[i]), float(env_high[i])

        # --- Reactive Lookahead AI & Physics for Mr. Teehee ---
        if t >= 0.55:
            # 1. Check nearby hazards (donuts, bombs, cream puffs)
            threat_ahead = False
            bomb_overhead = False
            for dn in donuts:
                if dn["alive"] and -8 < (dn["x"] - world_x) < 48 and abs(player_y - GROUND_Y) < 16:
                    threat_ahead = True
            for pr in projectiles:
                if pr["type"] in ("creampuff", "cherry_bomb"):
                    dx_p = pr["x"] - world_x
                    if -14 < dx_p < 36 and pr["y"] > player_y - 44:
                        if pr["type"] == "cherry_bomb" and abs(dx_p) < 22:
                            bomb_overhead = True
                        else:
                            threat_ahead = True

            # 2. Check visible enemies to duel (pause/hold ground if Beard Papa is right ahead!)
            enemy_close = any(
                bp["alive"] and 55 < (bp["x"] - world_x) < 135
                for bp in beards
            )

            if bomb_overhead:
                vx = -48.0  # quick tactical backstep!
            elif enemy_close and on_ground:
                vx = 24.0   # slow advance while dueling
            else:
                vx = 68.0   # brisk Mega Man X dash forward

            world_x += vx * dt

            # Jump over incoming threats OR onto nearby cake platforms!
            plat_ahead = any(
                (px - 18) <= world_x <= (px + 12) and player_y > py + 8
                for px, py, _ in platforms
            )
            if on_ground and (threat_ahead or plat_ahead):
                vy = -215.0
                on_ground = False

            # Gravity & platform landing
            prev_y = player_y
            vy += 490.0 * dt
            player_y += vy * dt
            on_ground = False

            # Check cake platform landings (only when falling downward)
            if vy >= 0:
                for px, py, pw in platforms:
                    if px <= world_x <= px + pw and prev_y <= py + 4 and player_y >= py:
                        player_y = float(py)
                        vy = 0.0
                        on_ground = True
                        break

            if player_y >= GROUND_Y:
                player_y = float(GROUND_Y)
                vy = 0.0
                on_ground = True

        # Smooth camera follow
        target_cam = world_x - 68.0
        cam_x += (target_cam - cam_x) * 0.18

        # 1. Pastel Pink & Lavender Sky + Parallax Cake Castles & Clouds
        frame = np.zeros((FB_H, FB_W, 3), dtype=np.uint8)
        sky_g = np.clip(yy / GROUND_Y, 0.0, 1.0)
        frame[:, :, 0] = (145 + 108 * sky_g).astype(np.uint8)
        frame[:, :, 1] = (105 + 105 * sky_g).astype(np.uint8)
        frame[:, :, 2] = (185 + 55 * sky_g).astype(np.uint8)

        pil_bg = Image.fromarray(frame, "RGB")
        d_bg = ImageDraw.Draw(pil_bg)
        for c_idx in range(8):
            cx_castle = int((c_idx * 110 - cam_x * 0.20) % 880) - 60
            d_bg.rectangle([cx_castle, 92, cx_castle + 64, GROUND_Y], fill=(235, 165, 202))
            d_bg.rectangle([cx_castle + 12, 66, cx_castle + 52, 92], fill=(245, 182, 214))
            d_bg.rectangle([cx_castle + 26, 46, cx_castle + 38, 66], fill=(252, 205, 228))
            d_bg.polygon([(cx_castle + 24, 46), (cx_castle + 32, 34), (cx_castle + 40, 46)], fill=(255, 125, 175))
            d_bg.rectangle([cx_castle, 92, cx_castle + 64, 96], fill=(255, 232, 242))

        for cl_idx in range(7):
            clx = int((cl_idx * 95 - cam_x * 0.35) % 665) - 50
            cly = 24 + (cl_idx % 3) * 18
            d_bg.ellipse([clx, cly, clx + 34, cly + 14], fill=(255, 245, 250))
            d_bg.ellipse([clx + 8, cly - 6, clx + 26, cly + 10], fill=(255, 250, 252))
        frame = np.asarray(pil_bg, dtype=np.uint8).copy()

        # 2. Cake Ground & Platforms
        scroll_off = int(cam_x) % 32
        for tx in range(-scroll_off, FB_W, 32):
            w_clip = min(32, FB_W - tx)
            x_dst0 = max(0, tx)
            x_src0 = x_dst0 - tx
            if w_clip > x_src0:
                frame[GROUND_Y : GROUND_Y + 34, x_dst0 : tx + w_clip] = cake_tile[:, x_src0:w_clip]

        for px, py, pw in platforms:
            draw_cake_platform(frame, int(px - cam_x), py, pw, 16)

        # 3. Fire X-Buster when an enemy is visibly on-screen!
        visible_target = any(
            (e["alive"] and 20 < (e["x"] - cam_x) < FB_W - 22)
            for e in (donuts + beards)
        )
        if t >= 0.65 and visible_target and (t - last_shot_t) >= 0.34:
            last_shot_t = t
            projectiles.append({
                "type": "buster",
                "x": world_x + 18.0,
                "y": player_y - 22.0,
                "vx": 235.0,
                "vy": 0.0,
            })

        # 4. Rolling Spiked Donuts
        for dn in donuts:
            if not dn["alive"]:
                continue
            dn["flash"] = max(0.0, dn["flash"] - dt)
            sx = dn["x"] - cam_x
            if sx < FB_W + 40:
                dn["x"] += dn["vx"] * dt
            if -40 <= sx <= FB_W + 40:
                d_spr = dn_frames[int(t * 10.0) % 4]
                blit_rgba(frame, d_spr, sx, float(GROUND_Y), anchor_bottom=True, flash_white=(dn["flash"] > 0))

        # 5. Helicopter Layer Cakes dropping multiple Cherry Bombs
        for hc in helis:
            if not hc["alive"]:
                continue
            hc["flash"] = max(0.0, hc["flash"] - dt)
            sx = hc["x"] - cam_x
            if sx < FB_W + 50:
                hc["x"] += hc["vx"] * dt
            hc_y = hc["y"] + np.sin(t * 5.0 + hc["x"] * 0.05) * 4.0
            if 30 <= sx <= FB_W - 20 and t >= hc["next_drop"] and hc["drops"] < 2:
                hc["drops"] += 1
                hc["next_drop"] = t + 1.15
                projectiles.append({
                    "type": "cherry_bomb",
                    "x": hc["x"],
                    "y": hc_y + 22.0,
                    "vx": -16.0,
                    "vy": 35.0,
                })
            if -50 <= sx <= FB_W + 50:
                h_spr = hc_1 if (hc["drops"] > 0 and (t % 0.6) < 0.25) else hc_0
                blit_rgba(frame, h_spr, sx, hc_y, anchor_bottom=False, flash_white=(hc["flash"] > 0))

        # 6. Beard Papa Enemies throwing Cream Puff Bombs
        for bp in beards:
            if not bp["alive"]:
                continue
            bp["flash"] = max(0.0, bp["flash"] - dt)
            sx = bp["x"] - cam_x
            if 45 <= sx <= FB_W - 15 and (t - bp["last_throw"]) >= 1.10:
                bp["last_throw"] = t
                projectiles.append({
                    "type": "creampuff",
                    "x": bp["x"] - 16.0,
                    "y": bp["y"] - 24.0,
                    "vx": -110.0,
                    "vy": -90.0,
                })
            if -45 <= sx <= FB_W + 45:
                is_throwing = (t - bp["last_throw"]) < 0.28
                b_spr = bp_throw if is_throwing else bp_hold
                blit_rgba(frame, b_spr, sx, bp["y"], anchor_bottom=True, flash_white=(bp["flash"] > 0))

        # 7. Projectiles & Multi-HP Collisions (only hit enemies well inside the screen!)
        new_proj = []
        for pr in projectiles:
            pr["x"] += pr["vx"] * dt
            pr["y"] += pr["vy"] * dt
            if pr["type"] in ("cherry_bomb", "creampuff"):
                pr["vy"] += 185.0 * dt

            px_s = pr["x"] - cam_x
            py_s = pr["y"]

            if pr["type"] == "buster":
                hit = False
                if px_s < FB_W - 26:
                    for dn in donuts:
                        if dn["alive"] and abs(pr["x"] - dn["x"]) < 17 and abs(pr["y"] - (GROUND_Y - 14)) < 18:
                            dn["hp"] -= 1
                            dn["flash"] = 0.10
                            if dn["hp"] <= 0:
                                dn["alive"] = False
                                explosions.append({"x": dn["x"], "y": GROUND_Y - 14.0, "age": 0.0})
                            hit = True
                            break
                    if not hit:
                        for bp in beards:
                            if bp["alive"] and abs(pr["x"] - bp["x"]) < 19 and abs(pr["y"] - (bp["y"] - 20)) < 22:
                                bp["hp"] -= 1
                                bp["flash"] = 0.10
                                if bp["hp"] <= 0:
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

            elif pr["type"] in ("cherry_bomb", "creampuff"):
                # Chip damage if it hits near Mr. Teehee!
                if abs(pr["x"] - world_x) < 14 and abs(pr["y"] - (player_y - 20)) < 18:
                    player_hp = max(3, player_hp - 2)
                    hurt_flash = 0.15
                    explosions.append({"x": pr["x"], "y": pr["y"], "age": 0.0})
                    continue
                if py_s >= GROUND_Y - 4:
                    explosions.append({"x": pr["x"], "y": float(GROUND_Y - 6), "age": 0.0})
                    continue
                spr_p = cherry_bomb_im if pr["type"] == "cherry_bomb" else creampuff_im
                blit_rgba(frame, spr_p, px_s, py_s, anchor_bottom=False)
                new_proj.append(pr)
        projectiles = new_proj

        # 8. Explosions
        new_exp = []
        for ex in explosions:
            ex["age"] += dt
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

        # 9. Mega Man X Mr. Teehee + HUD
        hurt_flash = max(0.0, hurt_flash - dt)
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
            if not on_ground:
                p_spr = mm_jump
            else:
                beat_pos = t * (BPM / 60.0) * 2.0
                p_spr = [mm_run1, mm_run2][int(beat_pos) % 2]
            blit_rgba(frame, p_spr, px_player, player_y, anchor_bottom=True, flash_white=(hurt_flash > 0))

        draw_mmx_hud(frame, player_hp)

        if t < 0.35:
            fa = (1.0 - t / 0.35) ** 1.5
            flash_col = np.array([255.0, 238.0, 250.0])
            frame = np.clip(frame * (1.0 - fa) + flash_col * fa, 0, 255).astype(np.uint8)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage16c.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
