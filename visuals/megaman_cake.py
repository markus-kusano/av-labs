#!/usr/bin/env python3
"""
Stage 16E: Audio-Driven Mega Man X Cake Battle + Health Drops + Gothic Dash Upgrade!
- Synced to 20-bar extended LTJ Bukem DnB (stage15_b_bukem_dnb_extended.wav, ~29.7s).
- Audio-Based Spawner: FFT low/high onset detectors spawn Rolling Spiked Donuts,
  Cake Platforms + Beard Papas, and Helicopter Layer Cakes dynamically from the music!
- Health Drops: Defeated enemies drop glowing Mega Man X Energy Capsules that Mr. Teehee
  collects to restore HP (+4 HP).
- Dark Volcano Manor Gothic Upgrade Capsule: Placed during the musical breakdown
  (bars 8-9, t~11.8s); grants Mr. Teehee the Mega Man X DASH upgrade with cyan-pink
  afterimage trails and dash-jumps for the second-half combat drop!
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage15_b_bukem_dnb_extended.wav"
MEGAMAN_SHEET = "/home/antigravity/av-labs/assets/teehee_megaman_sheet.jpg"
DONUT_SHEET = "/home/antigravity/av-labs/assets/donut_spike_sheet.jpg"
HELI_SHEET = "/home/antigravity/av-labs/assets/heli_cake_sheet.jpg"
BEARD_SHEET = "/home/antigravity/av-labs/assets/beard_papa_sheet.jpg"
CAPSULE_SHEET = "/home/antigravity/av-labs/assets/gothic_upgrade_capsule.jpg"
DASH_SHEET = "/home/antigravity/av-labs/assets/teehee_dash_sheet.jpg"
CLOUDS_SHEET = "/home/antigravity/av-labs/assets/teehee_pink_clouds_sheet.jpg"
HOLO_SHEET = "/home/antigravity/av-labs/assets/bern_hologram_sheet.jpg"
OUT_MP4 = "/home/antigravity/av-labs/out/stage16k_slow_text.mp4"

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

    low_env = smooth_norm(low_raw, 0.82, 0.28)
    high_env = smooth_norm(high_raw, 0.88, 0.32)
    low_onset = np.maximum(0.0, np.diff(low_env, prepend=low_env[0]))
    high_onset = np.maximum(0.0, np.diff(high_env, prepend=high_env[0]))
    return num_frames, low_env, high_env, low_onset, high_onset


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



def recolor_boots_black_pink(spr_im: Image.Image, horizontal_dash: bool = False) -> Image.Image:
    """
    Deterministically recolors white/mint-blue boot cuffs, knee-guards & soles to
    glossy charcoal-black while preserving pink armor and leaving face/hat/torso untouched.
    """
    arr = np.asarray(spr_im).copy()
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    if horizontal_dash:
        in_zone = (xx <= int(w * 0.56)) & (yy >= int(h * 0.45))
    else:
        in_zone = (yy >= int(h * 0.62))

    r = arr[:, :, 0].astype(np.int32)
    g = arr[:, :, 1].astype(np.int32)
    b = arr[:, :, 2].astype(np.int32)
    a = arr[:, :, 3] > 128

    # White / mint-cyan / light-gray boot parts (non-pink bright pixels in boot zone)
    is_white_mint = in_zone & a & (b >= r - 8) & (g >= r - 8) & ((r + g + b) > 330)
    arr[is_white_mint, 0] = np.clip(r[is_white_mint] * 0.18, 18, 56).astype(np.uint8)
    arr[is_white_mint, 1] = np.clip(g[is_white_mint] * 0.15, 16, 48).astype(np.uint8)
    arr[is_white_mint, 2] = np.clip(b[is_white_mint] * 0.22, 24, 66).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")

def blit_rgba(
    frame: np.ndarray,
    spr_im: Image.Image,
    cx: float,
    cy: float,
    anchor_bottom: bool = True,
    flash_white: bool = False,
    ghost_tint: tuple = None,
):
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
    elif ghost_tint is not None:
        dst = frame[fy0:fy1, fx0:fx1]
        tint = np.array(ghost_tint, dtype=np.float32)
        dst[m] = (dst[m].astype(np.float32) * 0.45 + tint * 0.55).astype(np.uint8)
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


def make_health_pickup_sprite(size: int = 12) -> Image.Image:
    """Mega Man X-style pastel-pink & cream Energy/Health Capsule."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([2, 1, 9, 10], fill=(255, 115, 175, 255), outline=(255, 245, 250, 255))
    d.rectangle([3, 3, 8, 5], fill=(255, 245, 250, 255))
    d.rectangle([4, 7, 7, 8], fill=(135, 245, 225, 255))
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
    pil_h = Image.fromarray(frame, "RGB")
    dh = ImageDraw.Draw(pil_h)
    # Health Bar
    dh.rectangle([10, 12, 20, 66], fill=(32, 12, 28), outline=(64, 24, 52))
    for seg in range(max_hp):
        sy = 62 - seg * 3
        col = (255, 145, 205) if seg < hp else (75, 45, 82)
        dh.rectangle([12, sy, 18, sy + 1], fill=col)

    # Classic Mega Man X base cap with "T" for Mr. Teehee!
    dh.rectangle([10, 67, 20, 77], fill=(28, 10, 25), outline=(64, 24, 52))
    dh.rectangle([13, 69, 17, 70], fill=(135, 245, 255))
    dh.rectangle([15, 70, 15, 74], fill=(255, 165, 215))

    frame[:] = np.asarray(pil_h, dtype=np.uint8)


def draw_dr_light_dialogue(
    frame: np.ndarray,
    holo_frames: list,
    mini_teehee: Image.Image,
    progress_t: float,
    total_dur: float,
    frame_num: int,
    rng: np.random.Generator,
):
    lines = [
        "BECAUSE I HAVE HIDDEN",
        "MR SPEED. YOU MUST BE",
        "THE FIGHTING ONE. NOW",
        "YOU ARE BECOME ONE OF",
        "BEYOND. YOUR OWN PATH",
    ]
    full_text = "\n".join(lines)
    type_dur = total_dur * 0.92
    n_chars = int(np.clip(progress_t / type_dur, 0.0, 1.0) * len(full_text))
    shown_text = full_text[:n_chars]

    pil_d = Image.fromarray(frame, "RGB")
    dd = ImageDraw.Draw(pil_d)
    bx0, by0, bx1, by1 = 36, 24, 286, 108
    dd.rectangle([bx0, by0, bx1, by1], fill=(4, 4, 8), outline=(72, 85, 110))

    y_cur = by0 + 10
    for line in shown_text.split("\n"):
        dd.text((bx0 + 10, y_cur + 1), line, fill=(145, 65, 15))
        dd.text((bx0 + 10, y_cur), line, fill=(255, 205, 85))
        y_cur += 14

    frame[:] = np.asarray(pil_d, dtype=np.uint8)

    is_talking = n_chars < len(full_text)
    if is_talking:
        h_idx = [0, 1, 2, 1, 3, 1][(frame_num // 2) % 6]
    else:
        h_idx = 3 if (frame_num % 6 < 2) else 0

    h_arr = np.asarray(holo_frames[h_idx]).copy().astype(np.float32)
    h_arr[1::2, :, :3] *= 0.72
    if frame_num % 4 == 0 or h_idx == 2:
        tear_y = int(rng.integers(2, h_arr.shape[0] - 2))
        shift = int(rng.choice([-2, -1, 1, 2]))
        h_arr[tear_y : tear_y + 2] = np.roll(h_arr[tear_y : tear_y + 2], shift, axis=1)
    flicker = 0.88 + 0.12 * np.sin(frame_num * 1.9)
    h_arr[:, :, :3] = np.clip(h_arr[:, :, :3] * flicker, 0, 255)

    px, py = bx1 - 48, by0 + 6
    ph, pw = h_arr.shape[:2]
    frame[py : py + ph, px : px + pw] = h_arr[:, :, :3].astype(np.uint8)

    mini = mini_teehee.resize((24, 30), Image.NEAREST)
    blit_rgba(frame, mini, bx1 - 26, by1 - 4, anchor_bottom=True)


def main():
    t0 = time.time()
    num_frames, low_env, high_env, low_onset, high_onset = analyze_audio(WAV_PATH, FPS)

    mm_im = Image.open(MEGAMAN_SHEET).convert("RGB")
    fw_mm = mm_im.size[0] // 4
    mm_idle = recolor_boots_black_pink(chroma_extract(mm_im.crop((0, 0, fw_mm, mm_im.size[1])), 36, 44))
    mm_run1 = recolor_boots_black_pink(chroma_extract(mm_im.crop((fw_mm, 0, 2 * fw_mm, mm_im.size[1])), 36, 44))
    mm_run2 = recolor_boots_black_pink(chroma_extract(mm_im.crop((2 * fw_mm, 0, 3 * fw_mm, mm_im.size[1])), 36, 44))
    mm_jump = recolor_boots_black_pink(chroma_extract(mm_im.crop((3 * fw_mm, 0, 4 * fw_mm, mm_im.size[1])), 36, 46))

    dash_im = Image.open(DASH_SHEET).convert("RGB")
    fw_ds = dash_im.size[0] // 2
    mm_dash_fist = recolor_boots_black_pink(chroma_extract(dash_im.crop((0, 0, fw_ds, dash_im.size[1])), 52, 34), horizontal_dash=True)
    mm_dash_shoot = recolor_boots_black_pink(chroma_extract(dash_im.crop((fw_ds, 0, 2 * fw_ds, dash_im.size[1])), 56, 34), horizontal_dash=True)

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

    cap_im = chroma_extract(Image.open(CAPSULE_SHEET).convert("RGB"), 72, 74, green_thresh=20)

    cl_im = Image.open(CLOUDS_SHEET).convert("RGB")
    fw_cl = cl_im.size[0] // 3
    pink_clouds = [
        chroma_extract(cl_im.crop((idx * fw_cl, 0, (idx + 1) * fw_cl, cl_im.size[1])), 46, 36, green_thresh=18)
        for idx in range(3)
    ]

    holo_im = Image.open(HOLO_SHEET).convert("RGB")
    fw_hl = holo_im.size[0] // 4
    holo_frames = []
    for idx in range(4):
        crop_h = holo_im.crop((idx * fw_hl, 0, (idx + 1) * fw_hl, holo_im.size[1]))
        arr_h = np.asarray(crop_h)
        fg_h = arr_h.max(axis=2) > 22
        ys_h, xs_h = np.where(fg_h)
        cropped_box = crop_h.crop((xs_h.min(), ys_h.min(), xs_h.max() + 1, ys_h.max() + 1))
        holo_frames.append(cropped_box.resize((42, 42), Image.NEAREST))

    cherry_bomb_im = make_cherry_bomb_sprite(16)
    creampuff_im = make_creampuff_sprite(14)
    health_im = make_health_pickup_sprite(12)
    cake_tile = make_cake_tile_strip(32, 34)

    yy, xx = np.mgrid[0:FB_H, 0:FB_W].astype(np.float32)

    platforms = []
    donuts = []
    helis = []
    beards = []
    pickups = []
    projectiles = []
    explosions = []
    dash_sparks = []
    rng_sp = np.random.default_rng(1994)

    # Audio spawner cooldowns
    last_low_spawn = -1.0
    last_high_spawn = -1.0
    low_spawn_count = 0

    # Gothic Upgrade Capsule placed ahead for the bars 8-9 breakdown (~11.4s..14.3s)!
    capsule_x = 760.0
    capsule_used = False
    upgrade_pause = 0.0
    upgrade_elapsed = 0.0
    has_dash = False
    dash_timer = 0.0
    dash_cooldown = 0.0
    banner_timer = 0.0

    # Player state
    world_x = 80.0
    player_y = float(GROUND_Y)
    vy = 0.0
    on_ground = True
    player_hp = 14
    hurt_flash = 0.0
    cam_x = 4.0
    last_shot_t = -1.0

    ffmpeg_log = open("/tmp/ffmpeg_stage16k.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 16K: Mega Man X + 3x Slower Dr. Light Text + Dark Pinkish-Black Health Border)...", flush=True)

    for i in range(num_frames):
        t = i / FPS
        dt = 1.0 / FPS
        low, high = float(low_env[i]), float(high_env[i])
        l_on, h_on = float(low_onset[i]), float(high_onset[i])

        # --- 1. Audio-Based Procedural Spawner ---
        # Pause spawning near the Gothic Upgrade Capsule (10.5s .. 14.3s)
        in_capsule_zone = (10.5 <= t <= 14.4)
        if t >= 0.9 and not in_capsule_zone:
            if l_on > 0.14 and (t - last_low_spawn) >= 1.65:
                last_low_spawn = t
                low_spawn_count += 1
                spawn_x = cam_x + FB_W + 26.0
                if low_spawn_count % 2 == 1:
                    donuts.append({"x": spawn_x, "vx": -62.0 if not has_dash else -74.0, "hp": 2, "flash": 0.0, "alive": True})
                else:
                    plat_y = 104 if (low_spawn_count % 4 == 2) else 94
                    platforms.append((int(spawn_x - 36), plat_y, 74))
                    beards.append({"x": spawn_x + 10.0, "y": float(plat_y), "hp": 3, "flash": 0.0, "last_throw": -1.0, "alive": True})
                    if has_dash:
                        # Extra ground Beard Papa after dash upgrade for intense battles!
                        beards.append({"x": spawn_x + 54.0, "y": float(GROUND_Y), "hp": 3, "flash": 0.0, "last_throw": -1.0, "alive": True})

            if h_on > 0.16 and (t - last_high_spawn) >= 2.60:
                last_high_spawn = t
                helis.append({
                    "x": cam_x + FB_W + 32.0,
                    "y": 44.0 if (len(helis) % 2 == 0) else 38.0,
                    "vx": -28.0,
                    "hp": 3,
                    "flash": 0.0,
                    "drops": 0,
                    "next_drop": t + 0.85,
                    "alive": True,
                })

        # --- 2. Gothic Upgrade Capsule Trigger ---
        if not capsule_used and abs(world_x - capsule_x) < 14.0 and on_ground:
            capsule_used = True
            upgrade_pause = 9.50
            upgrade_elapsed = 0.0
            has_dash = True
            banner_timer = 2.4

        # --- 3. Reactive AI + Dash Physics for Mr. Teehee ---
        dash_cooldown = max(0.0, dash_cooldown - dt)
        banner_timer = max(0.0, banner_timer - dt)

        if upgrade_pause > 0.0:
            upgrade_pause -= dt
            upgrade_elapsed += dt
            vx = 0.0
        elif t >= 0.55:
            threat_ahead = False
            bomb_overhead = False
            for dn in donuts:
                if dn["alive"] and -8 < (dn["x"] - world_x) < 52 and abs(player_y - GROUND_Y) < 16:
                    threat_ahead = True
            for pr in projectiles:
                if pr["type"] in ("creampuff", "cherry_bomb"):
                    dx_p = pr["x"] - world_x
                    if -14 < dx_p < 40 and pr["y"] > player_y - 44:
                        if pr["type"] == "cherry_bomb" and abs(dx_p) < 24:
                            bomb_overhead = True
                        else:
                            threat_ahead = True

            enemy_close = any(bp["alive"] and 50 < (bp["x"] - world_x) < 130 for bp in beards)

            # Trigger Mega Man X Dash after acquiring Dash Boots!
            if has_dash and dash_timer <= 0.0 and dash_cooldown <= 0.0:
                if bomb_overhead or threat_ahead or (not enemy_close and low > 0.55):
                    dash_timer = 0.36
                    dash_cooldown = 0.85

            if dash_timer > 0.0:
                dash_timer -= dt
                vx = 148.0 if not bomb_overhead else -115.0
                dir_sign = 1.0 if vx >= 0 else -1.0
                # Emit 4 pinkish-white sparks shooting backward off her boots!
                for _ in range(4):
                    dash_sparks.append({
                        "x": world_x - dir_sign * 20.0 + float(rng_sp.uniform(-4, 4)),
                        "y": player_y - float(rng_sp.uniform(3, 12)),
                        "vx": -dir_sign * float(rng_sp.uniform(60, 145)),
                        "vy": float(rng_sp.uniform(-34, 16)),
                        "age": 0.0,
                        "life": float(rng_sp.uniform(0.16, 0.30)),
                    })
            elif bomb_overhead:
                vx = -50.0
            elif enemy_close and on_ground:
                vx = 24.0
            else:
                vx = 68.0

            world_x += vx * dt

            plat_ahead = any(
                (px - 18) <= world_x <= (px + 12) and player_y > py + 8
                for px, py, _ in platforms
            )
            if on_ground and (threat_ahead or plat_ahead):
                vy = -232.0 if dash_timer > 0.0 else -215.0
                on_ground = False

            prev_y = player_y
            vy += 490.0 * dt
            player_y += vy * dt
            on_ground = False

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

        target_cam = world_x - 68.0
        cam_x += (target_cam - cam_x) * 0.18

        # --- 4. Render Pastel Pink Cake World ---
        frame = np.zeros((FB_H, FB_W, 3), dtype=np.uint8)
        sky_g = np.clip(yy / GROUND_Y, 0.0, 1.0)
        # Subtle gothic dusk tint when near the Volcano Manor capsule!
        goth = np.clip(1.0 - abs(world_x - capsule_x) / 220.0, 0.0, 1.0) * 0.45
        frame[:, :, 0] = np.clip((145 + 108 * sky_g) * (1 - goth) + 95 * goth, 0, 255).astype(np.uint8)
        frame[:, :, 1] = np.clip((105 + 105 * sky_g) * (1 - goth) + 38 * goth, 0, 255).astype(np.uint8)
        frame[:, :, 2] = np.clip((185 + 55 * sky_g) * (1 - goth) + 65 * goth, 0, 255).astype(np.uint8)

        pil_bg = Image.fromarray(frame, "RGB")
        d_bg = ImageDraw.Draw(pil_bg)
        for c_idx in range(8):
            cx_castle = int((c_idx * 110 - cam_x * 0.20) % 880) - 60
            d_bg.rectangle([cx_castle, 92, cx_castle + 64, GROUND_Y], fill=(235, 165, 202))
            d_bg.rectangle([cx_castle + 12, 66, cx_castle + 52, 92], fill=(245, 182, 214))
            d_bg.rectangle([cx_castle + 26, 46, cx_castle + 38, 66], fill=(252, 205, 228))
            d_bg.polygon([(cx_castle + 24, 46), (cx_castle + 32, 34), (cx_castle + 40, 46)], fill=(255, 125, 175))
            d_bg.rectangle([cx_castle, 92, cx_castle + 64, 96], fill=(255, 232, 242))

        frame = np.asarray(pil_bg, dtype=np.uint8).copy()

        for cl_idx in range(7):
            clx = int((cl_idx * 105 - cam_x * 0.32) % 735) - 55
            cly = 26 + (cl_idx % 3) * 18 + np.sin(t * 1.4 + cl_idx) * 2.0
            blit_rgba(frame, pink_clouds[cl_idx % 3], clx, cly, anchor_bottom=False)

        scroll_off = int(cam_x) % 32
        for tx in range(-scroll_off, FB_W, 32):
            w_clip = min(32, FB_W - tx)
            x_dst0 = max(0, tx)
            x_src0 = x_dst0 - tx
            if w_clip > x_src0:
                frame[GROUND_Y : GROUND_Y + 34, x_dst0 : tx + w_clip] = cake_tile[:, x_src0:w_clip]

        for px, py, pw in platforms:
            draw_cake_platform(frame, int(px - cam_x), py, pw, 16)

        # Draw Gothic Volcano Manor Upgrade Capsule!
        cap_sx = capsule_x - cam_x
        if -80 <= cap_sx <= FB_W + 80:
            blit_rgba(frame, cap_im, cap_sx, float(GROUND_Y), anchor_bottom=True)
            if upgrade_pause > 0.0:
                pil_u = Image.fromarray(frame, "RGB")
                du = ImageDraw.Draw(pil_u)
                col_u = (255, 210, 95) if (i % 2 == 0) else (255, 85, 115)
                du.rectangle([cap_sx - 14, 20, cap_sx + 14, GROUND_Y], outline=col_u, width=2)
                frame = np.asarray(pil_u, dtype=np.uint8).copy()

        # --- 5. X-Buster Firing ---
        visible_target = any(
            (e["alive"] and 20 < (e["x"] - cam_x) < FB_W - 22)
            for e in (donuts + beards + helis)
        )
        fire_cd = 0.28 if has_dash else 0.35
        if t >= 0.65 and upgrade_pause <= 0.0 and visible_target and (t - last_shot_t) >= fire_cd:
            last_shot_t = t
            projectiles.append({
                "type": "buster",
                "x": world_x + 18.0,
                "y": player_y - 22.0,
                "vx": 245.0,
                "vy": 0.0,
            })

        # --- 6. Update & Draw Enemies ---
        for dn in donuts:
            if not dn["alive"]:
                continue
            dn["flash"] = max(0.0, dn["flash"] - dt)
            sx = dn["x"] - cam_x
            if sx < FB_W + 40:
                dn["x"] += dn["vx"] * dt
            if -40 <= sx <= FB_W + 40:
                blit_rgba(frame, dn_frames[int(t * 10.0) % 4], sx, float(GROUND_Y), anchor_bottom=True, flash_white=(dn["flash"] > 0))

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

        for bp in beards:
            if not bp["alive"]:
                continue
            bp["flash"] = max(0.0, bp["flash"] - dt)
            sx = bp["x"] - cam_x
            if 45 <= sx <= FB_W - 15 and (t - bp["last_throw"]) >= 1.15:
                bp["last_throw"] = t
                projectiles.append({
                    "type": "creampuff",
                    "x": bp["x"] - 16.0,
                    "y": bp["y"] - 24.0,
                    "vx": -110.0,
                    "vy": -90.0,
                })
            if -45 <= sx <= FB_W + 45:
                b_spr = bp_throw if (t - bp["last_throw"]) < 0.28 else bp_hold
                blit_rgba(frame, b_spr, sx, bp["y"], anchor_bottom=True, flash_white=(bp["flash"] > 0))

        # --- 7. Projectiles & Health Drop Spawning ---
        new_proj = []
        for pr in projectiles:
            pr["x"] += pr["vx"] / FPS
            pr["y"] += pr["vy"] / FPS
            if pr["type"] in ("cherry_bomb", "creampuff"):
                pr["vy"] += 185.0 / FPS

            px_s = pr["x"] - cam_x
            py_s = pr["y"]

            if pr["type"] == "buster":
                hit = False
                if px_s < FB_W - 24:
                    for dn in donuts:
                        if dn["alive"] and abs(pr["x"] - dn["x"]) < 17 and abs(pr["y"] - (GROUND_Y - 14)) < 18:
                            dn["hp"] -= 1
                            dn["flash"] = 0.10
                            if dn["hp"] <= 0:
                                dn["alive"] = False
                                explosions.append({"x": dn["x"], "y": GROUND_Y - 14.0, "age": 0.0})
                                pickups.append({"x": dn["x"], "y": GROUND_Y - 10.0, "vy": -95.0})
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
                                    pickups.append({"x": bp["x"], "y": bp["y"] - 12.0, "vy": -95.0})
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
                if abs(pr["x"] - world_x) < 14 and abs(pr["y"] - (player_y - 20)) < 18 and dash_timer <= 0.0:
                    player_hp = max(2, player_hp - 2)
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

        # --- 8. Health Pickups ---
        new_pickups = []
        for pk in pickups:
            pk["vy"] += 280.0 * dt
            pk["y"] += pk["vy"] * dt
            if pk["y"] >= GROUND_Y - 6:
                pk["y"] = float(GROUND_Y - 6)
                pk["vy"] = 0.0
            if abs(pk["x"] - world_x) < 18 and abs(pk["y"] - (player_y - 16)) < 24:
                player_hp = min(16, player_hp + 4)
                explosions.append({"x": pk["x"], "y": pk["y"], "age": 0.0})
                continue
            pk_sx = pk["x"] - cam_x
            if -20 <= pk_sx <= FB_W + 20:
                bob_y = pk["y"] - abs(np.sin(t * 7.0)) * 3.0
                blit_rgba(frame, health_im, pk_sx, bob_y, anchor_bottom=False)
                new_pickups.append(pk)
        pickups = new_pickups

        # --- 9. Explosions ---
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
                frame = np.asarray(pil_e, dtype=np.uint8).copy()
                new_exp.append(ex)
        explosions = new_exp

        # --- 10. Pinkish-White Boot Dash Sparks & Mega Man X Mr. Teehee ---
        new_sparks = []
        for sp_k in dash_sparks:
            sp_k["age"] += dt
            if sp_k["age"] < sp_k["life"]:
                sp_k["x"] += sp_k["vx"] * dt
                sp_k["y"] += sp_k["vy"] * dt
                sp_k["vy"] += 45.0 * dt
                sx = int(round(sp_k["x"] - cam_x))
                sy = int(round(sp_k["y"]))
                u_age = sp_k["age"] / sp_k["life"]
                if 2 <= sx < FB_W - 2 and 2 <= sy < FB_H - 2:
                    if u_age < 0.30:
                        # Hot white-pink core + 4-point star
                        frame[sy, sx] = [255, 255, 255]
                        frame[sy - 1, sx] = [255, 225, 245]
                        frame[sy + 1, sx] = [255, 225, 245]
                        frame[sy, sx - 1] = [255, 225, 245]
                        frame[sy, sx + 1] = [255, 225, 245]
                    elif u_age < 0.65:
                        # Cotton-candy pastel pink streak
                        frame[sy : sy + 2, sx : sx + 2] = [255, 175, 225]
                    else:
                        # Fading rose-pink ember
                        frame[sy, sx] = [255, 105, 185]
                new_sparks.append(sp_k)
        dash_sparks = new_sparks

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
            if upgrade_pause > 0.0:
                p_spr = mm_idle
            elif dash_timer > 0.0:
                p_spr = mm_dash_shoot if (t - last_shot_t) < 0.22 else mm_dash_fist
            elif not on_ground:
                p_spr = mm_jump
            else:
                beat_pos = t * (BPM / 60.0) * 2.0
                p_spr = [mm_run1, mm_run2][int(beat_pos) % 2]
            blit_rgba(frame, p_spr, px_player, player_y, anchor_bottom=True, flash_white=(hurt_flash > 0))

        draw_mmx_hud(frame, player_hp)
        if upgrade_pause > 0.0:
            draw_dr_light_dialogue(frame, holo_frames, mm_idle, upgrade_elapsed, 9.50, i, rng_sp)

        if t < 0.35:
            fa = (1.0 - t / 0.35) ** 1.5
            flash_col = np.array([255.0, 238.0, 250.0])
            frame = np.clip(frame * (1.0 - fa) + flash_col * fa, 0, 255).astype(np.uint8)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage16k.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
