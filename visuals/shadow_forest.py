#!/usr/bin/env python3
"""
Stage 17M: Endless Procedural Shadow Forest + Disappearing Tunnel + AI Combat Loop!
- Infinite chunked rolling hills with procedural N64 grass & dirt textures
- Small procedural ponds with shimmering pastel-pink water
- Infinite deterministic gnarled Shadow Forest trees with puffy pink leaves (pillars removed)
- Surreal disappearing hallway/tunnel that sinks & vanishes into the fog as Mr. Teehee leaves it
- Explosive low-vertical sideways lunge-jump dodges (L/R), backflip, roll, vertical/horizontal slash, roll-to-slash
- Spawning pastel-purple unicorn waves & Mr. Teehee's autonomous AI combat loop
"""
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time
import numpy as np
import moderngl
from PIL import Image, ImageDraw, ImageFont
from combat_sfx import mix_combat_sfx
from stats import stats_from_argv
from rig import (
    ArmPose,
    Pose,
    SpringChain,
    TEEHEE_RIG,
    draw_limbs,
    eval_skeleton,
    heval,
    socket_world_pos,
    swept_capsule_hit,
)
from combat_actor import (
    render_and_collide_actor,
    spawn_actor,
    step_actor_fsm,
)
from ham_bear import (
    HAM_BEAR_MOVES,
    HAM_BEAR_RIG,
    HAM_BEAR_SPEC,
    build_ham_bear_meshes,
    draw_ham_bear,
    enabled_ham_bear_moves,
    eval_ham_bear_pose,
)
from mr_minion import (
    MR_MINION_MOVES,
    MR_MINION_RIG,
    MR_MINION_SPEC,
    build_mr_minion_meshes,
    draw_mr_minion,
    eval_mr_minion_pose,
)
from candle_wraith import (
    CANDLE_SACK_SPEC,
    CANDLE_WHIP_SPEC,
    CANDLE_WRAITH_RIG,
    build_candle_wraith_meshes,
    draw_candle_sack,
    draw_candle_whip,
    eval_candle_sack_pose,
    eval_candle_whip_pose,
)
from mr_mole import (
    MR_MOLE_RIG,
    MR_MOLE_SPEC,
    build_mr_mole_meshes,
    draw_mr_mole,
    eval_mr_mole_pose,
)
from mr_big import (
    MR_BIG_RIG,
    MR_BIG_SPEC,
    build_mr_big_meshes,
    draw_mr_big,
    eval_mr_big_pose,
)
from environment_fx import (
    BloomPostProcessor,
    GodRaySystem,
    GrassField,
    RoseBulbField,
    ShadowMapRenderer,
    WaterRenderer,
    build_rose_bulb_meshes,
    build_tree_vine_meshes,
    make_leaf_card_texture,
    make_leaf_crown_cluster,
)
from fur_fx import (
    ShellFurRenderer,
    make_bone_texture,
    make_botanical_leaf_texture,
    make_burlap_sack_texture,
    make_carrot_bulb_texture,
    make_chainmail_hires,
    make_crochet_hat_hires,
    make_filigree_armor_texture,
    make_flesh_tendril_texture,
    make_forest_ground_hires,
    make_moon_rock_texture,
    make_plush_eye_texture,
    make_reindeer_coat_texture,
    make_rose_petal_texture,
    make_scratched_sword_texture,
    make_sherpa_curl_texture,
    make_statue_stone_texture,
    make_surreal_iris_texture,
    make_velvet_fur_texture,
    make_wood_bark_texture,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR = Path(tempfile.gettempdir())

DEMO_MOVE = None
DEMO_BEAR = False
DEMO_BEAR_MOVE = None
DEMO_MINION = False
DEMO_MINION_MOVE = None
DEMO_WHIP = False
DEMO_SACK = False
DEMO_MOLE = False
DEMO_BIG = False
DEMO_FIGHT = False
DEMO_FIGHT_MINION = False
DEMO_FIGHT_WHIP = False
DEMO_FIGHT_SACK = False
DEMO_FIGHT_MOLE = False
DEMO_FIGHT_BIG = False
DEMO_LEVEL = False
USE_NVENC = "--no-nvenc" not in sys.argv
for _ai, _arg in enumerate(sys.argv[1:], 1):
    if _arg.startswith("--demo="):
        DEMO_MOVE = _arg.split("=", 1)[1].strip().upper()
    elif _arg == "--move" and _ai + 1 < len(sys.argv):
        DEMO_MOVE = sys.argv[_ai + 1].strip().upper()
    elif _arg == "--demo-bear":
        DEMO_BEAR = True
    elif _arg.startswith("--demo-bear="):
        DEMO_BEAR = True
        DEMO_BEAR_MOVE = _arg.split("=", 1)[1].strip().upper()
    elif _arg == "--demo-minion":
        DEMO_MINION = True
    elif _arg.startswith("--demo-minion="):
        DEMO_MINION = True
        DEMO_MINION_MOVE = _arg.split("=", 1)[1].strip().upper()
    elif _arg == "--demo-whip":
        DEMO_WHIP = True
    elif _arg == "--demo-sack":
        DEMO_SACK = True
    elif _arg == "--demo-mole":
        DEMO_MOLE = True
    elif _arg == "--demo-big":
        DEMO_BIG = True
    elif _arg == "--demo-fight":
        DEMO_FIGHT = True
    elif _arg == "--demo-fight-minion":
        DEMO_FIGHT = True
        DEMO_FIGHT_MINION = True
    elif _arg == "--demo-fight-whip":
        DEMO_FIGHT = True
        DEMO_FIGHT_WHIP = True
    elif _arg == "--demo-fight-sack":
        DEMO_FIGHT = True
        DEMO_FIGHT_SACK = True
    elif _arg == "--demo-fight-mole":
        DEMO_FIGHT = True
        DEMO_FIGHT_MOLE = True
    elif _arg == "--demo-fight-big":
        DEMO_FIGHT = True
        DEMO_FIGHT_BIG = True
    elif _arg == "--demo-level":
        DEMO_FIGHT = True
        DEMO_LEVEL = True
MOVESET_DEMO = ("--demo" in sys.argv) or (DEMO_MOVE is not None) or DEMO_BEAR or DEMO_MINION or DEMO_WHIP or DEMO_SACK or DEMO_MOLE or DEMO_BIG
_DEFAULT_SH_WAV = OUT_DIR / "silent_hill_dark_ambient.wav"
WAV_PATH = str(_DEFAULT_SH_WAV if _DEFAULT_SH_WAV.exists() else (OUT_DIR / "stage15_b_bukem_dnb_extended.wav"))
for _mi, _marg in enumerate(sys.argv[1:], 1):
    if _marg.startswith("--music="):
        WAV_PATH = _marg.split("=", 1)[1].strip()
    elif _marg == "--music" and _mi + 1 < len(sys.argv):
        WAV_PATH = sys.argv[_mi + 1].strip()
if DEMO_LEVEL:
    OUT_MP4 = str(OUT_DIR / "shadow_forest_level_demo.mp4")
elif DEMO_FIGHT_BIG:
    OUT_MP4 = str(OUT_DIR / "teehee_vs_mr_big.mp4")
elif DEMO_FIGHT_MOLE:
    OUT_MP4 = str(OUT_DIR / "teehee_vs_mr_mole.mp4")
elif DEMO_FIGHT_WHIP:
    OUT_MP4 = str(OUT_DIR / "teehee_vs_candle_whip.mp4")
elif DEMO_FIGHT_SACK:
    OUT_MP4 = str(OUT_DIR / "teehee_vs_candle_sack.mp4")
elif DEMO_FIGHT_MINION:
    OUT_MP4 = str(OUT_DIR / "teehee_vs_mr_minion.mp4")
elif DEMO_FIGHT:
    OUT_MP4 = str(OUT_DIR / "teehee_vs_hambear.mp4")
elif DEMO_BIG:
    OUT_MP4 = str(OUT_DIR / "mr_big_demo.mp4")
elif DEMO_MOLE:
    OUT_MP4 = str(OUT_DIR / "mr_mole_demo.mp4")
elif DEMO_WHIP:
    OUT_MP4 = str(OUT_DIR / "candle_whip_demo.mp4")
elif DEMO_SACK:
    OUT_MP4 = str(OUT_DIR / "candle_sack_demo.mp4")
elif DEMO_MINION:
    OUT_MP4 = str(OUT_DIR / "mr_minion_demo.mp4")
elif DEMO_BEAR:
    OUT_MP4 = str(OUT_DIR / "ham_bear_demo.mp4")
elif MOVESET_DEMO:
    OUT_MP4 = str(OUT_DIR / "moveset_demo.mp4")
else:
    OUT_MP4 = str(OUT_DIR / "stage17zz_full_articulated_combat.mp4")
if "--out" in sys.argv:
    _oi = sys.argv.index("--out")
    if _oi + 1 < len(sys.argv):
        OUT_MP4 = sys.argv[_oi + 1]

W, H = 960, 720
if "--4k" in sys.argv:
    W, H = 3840, 2160
elif "--1080p" in sys.argv:
    W, H = 1920, 1080
for _ri, _rarg in enumerate(sys.argv[1:], 1):
    if _rarg.startswith("--res="):
        _rw, _rh = _rarg.split("=", 1)[1].lower().split("x")
        W, H = int(_rw), int(_rh)
    elif _rarg == "--res" and _ri + 1 < len(sys.argv):
        _rw, _rh = sys.argv[_ri + 1].lower().split("x")
        W, H = int(_rw), int(_rh)
FPS = 30
if DEMO_LEVEL:
    DURATION = 130.0
elif DEMO_FIGHT:
    DURATION = 16.0
elif DEMO_BIG:
    DURATION = 17.2
elif DEMO_MOLE:
    DURATION = 21.5
elif DEMO_WHIP:
    DURATION = 22.5
elif DEMO_SACK:
    DURATION = 16.5
elif DEMO_MINION:
    DURATION = 14.4 if DEMO_MINION_MOVE == "SURREAL" else (3.2 if DEMO_MINION_MOVE else 12.0)
else:
    _bear_mv_dur = 9.6 if DEMO_BEAR_MOVE == "KICKS" else (4.8 if DEMO_BEAR_MOVE == "TURKEY_COMBO" else 3.4)
    DURATION = ((_bear_mv_dur if DEMO_BEAR_MOVE else 16.8) if DEMO_BEAR else (4.6 if DEMO_MOVE else 25.5)) if MOVESET_DEMO else 30.0
for _di, _darg in enumerate(sys.argv[1:], 1):
    if _darg.startswith("--dur="):
        DURATION = float(_darg.split("=", 1)[1])
    elif _darg == "--dur" and _di + 1 < len(sys.argv):
        DURATION = float(sys.argv[_di + 1])
SKIP_INTRO = True  # Set False to include the 7.6s fairy hallway + sky-fall intro


# --- Math Helpers (Column-major 4x4 matrices for OpenGL) ---
def mat4_identity():
    return np.eye(4, dtype=np.float32)


def mat4_translate(x, y, z):
    m = np.eye(4, dtype=np.float32)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def mat4_scale(sx, sy, sz):
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[1, 1], m[2, 2] = sx, sy, sz
    return m


def mat4_rot_x(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4, dtype=np.float32)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def mat4_rot_y(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def mat4_rot_z(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def mat4_perspective(fov_deg, aspect, near, far):
    f = 1.0 / np.tan(np.radians(fov_deg) * 0.5)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = (2.0 * far * near) / (near - far)
    m[3, 2] = -1.0
    return m


def mat4_look_at(eye, target, up=(0.0, 1.0, 0.0)):
    eye = np.asarray(eye, dtype=np.float32)
    target = np.asarray(target, dtype=np.float32)
    up = np.asarray(up, dtype=np.float32)
    f = target - eye
    f /= np.linalg.norm(f) + 1e-8
    s = np.cross(f, up)
    s /= np.linalg.norm(s) + 1e-8
    u = np.cross(s, f)
    m = np.eye(4, dtype=np.float32)
    m[0, :3] = s
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3] = -np.dot(s, eye)
    m[1, 3] = -np.dot(u, eye)
    m[2, 3] = np.dot(f, eye)
    return m




def make_limb_mat(p0, p1, seg_len):
    dv = np.asarray(p1, dtype=np.float32) - np.asarray(p0, dtype=np.float32)
    dlen = float(np.linalg.norm(dv)) + 1e-6
    neg_y = dv / dlen
    up_ref = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    if abs(float(np.dot(neg_y, up_ref))) > 0.92:
        up_ref = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    ax_x = np.cross(-neg_y, up_ref)
    ax_x /= float(np.linalg.norm(ax_x)) + 1e-6
    ax_z = np.cross(ax_x, -neg_y)
    m = np.eye(4, dtype=np.float32)
    m[:3, 0] = ax_x
    m[:3, 1] = -neg_y
    m[:3, 2] = ax_z
    m[:3, 3] = p0
    return m @ mat4_scale(1.0, min(1.35, dlen / seg_len), 1.0)


def solve_2bone_ik(p_root_pt, p_target, L1, L2, pole_dir):
    """Returns the elbow/knee joint position in local space for a 2-bone limb."""
    p0 = np.asarray(p_root_pt, dtype=np.float32)
    p2 = np.asarray(p_target, dtype=np.float32)
    d_vec = p2 - p0
    d = float(np.linalg.norm(d_vec))
    max_d = L1 + L2 - 1e-4
    min_d = abs(L1 - L2) + 1e-4
    d_clamped = float(np.clip(d, min_d, max_d))
    dir_v = d_vec / (d + 1e-6)
    cos_a = float(np.clip((L1 * L1 + d_clamped * d_clamped - L2 * L2) / (2.0 * L1 * d_clamped), -1.0, 1.0))
    sin_a = float(np.sqrt(max(0.0, 1.0 - cos_a * cos_a)))
    pole = np.asarray(pole_dir, dtype=np.float32)
    perp = pole - dir_v * float(np.dot(pole, dir_v))
    pn = float(np.linalg.norm(perp))
    if pn < 1e-5:
        perp = np.array([-1.0, 0.0, 0.0], dtype=np.float32)
    else:
        perp /= pn
    return p0 + dir_v * (L1 * cos_a) + perp * (L1 * sin_a)


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# --- Infinite Procedural World Functions ---
def cell_hash(ix, iz, seed=0):
    n = (ix * 374761393 + iz * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return (n & 0xFFFFFF) / float(0x1000000)


POND_CELL = 22.0


def get_pond_in_cell(cx, cz):
    """Returns (px, pz, radius, water_y) if this 22x22 cell has a pink-water pond, else None."""
    if cell_hash(cx, cz, 101) > 0.52:
        return None
    px = (cx + 0.25 + 0.50 * cell_hash(cx, cz, 102)) * POND_CELL
    pz = (cz + 0.25 + 0.50 * cell_hash(cx, cz, 103)) * POND_CELL
    # Keep clear of the starting hallway & initial duel spot
    if pz > -18.5 and abs(px) < 11.0:
        return None
    if np.hypot(px - 0.5, pz - (-21.0)) < 7.5:
        return None
    rad = 2.6 + 1.5 * cell_hash(cx, cz, 104)
    base_h = base_hill_h(px, pz)
    water_y = base_h - 0.18
    return (px, pz, rad, water_y)


def base_hill_h(x, z):
    out_blend = smoothstep(-15.0, -21.5, -z)  # wait: z goes negative! Use -z from 15.0 to 21.5
    out_blend = smoothstep(15.0, 22.0, -z)
    h = (
        np.sin(x * 0.12) * np.cos(z * 0.10) * 1.25
        + np.sin(x * 0.055 + z * 0.075) * 1.05
        + np.cos(x * 0.21 - z * 0.18) * 0.38
    )
    return float(h * out_blend)


def terrain_h(x, z):
    """Infinite rolling hills with carved basins for small pink-water ponds."""
    h = base_hill_h(x, z)
    cx = int(np.floor(x / POND_CELL))
    cz = int(np.floor(z / POND_CELL))
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            pond = get_pond_in_cell(cx + dx, cz + dz)
            if pond is not None:
                px, pz, rad, water_y = pond
                d = np.hypot(x - px, z - pz)
                if d < rad + 2.4:
                    dip = 1.0 - smoothstep(rad * 0.45, rad + 2.2, d)
                    target_y = water_y - 0.90
                    h = h * (1.0 - dip) + target_y * dip
    return float(h)


def terrain_normal(x, z):
    eps = 0.25
    hl = terrain_h(x - eps, z)
    hr = terrain_h(x + eps, z)
    hd = terrain_h(x, z - eps)
    hu = terrain_h(x, z + eps)
    n = np.array([hl - hr, 2.0 * eps, hd - hu], dtype=np.float32)
    n /= np.linalg.norm(n) + 1e-8
    return n



TREE_CELL = 11.2


def get_tree_in_cell(gx, gz):
    if cell_hash(gx, gz, 201) > 0.46:
        return None
    tx = (gx + 0.15 + 0.70 * cell_hash(gx, gz, 202)) * TREE_CELL
    tz = (gz + 0.15 + 0.70 * cell_hash(gx, gz, 203)) * TREE_CELL
    if tz > -16.2 and abs(tx) < 5.5:
        return None
    if np.hypot(tx - 0.5, tz - (-21.0)) < 4.5:
        return None
    pcx, pcz = int(np.floor(tx / POND_CELL)), int(np.floor(tz / POND_CELL))
    for pdx in (-1, 0, 1):
        for pdz in (-1, 0, 1):
            pnd = get_pond_in_cell(pcx + pdx, pcz + pdz)
            if pnd is not None and np.hypot(tx - pnd[0], tz - pnd[1]) < pnd[2] + 1.2:
                return None
    sc_t = 0.88 + 0.48 * cell_hash(gx, gz, 204)
    rot_t = cell_hash(gx, gz, 205) * 2.0 * np.pi
    return (tx, tz, sc_t, rot_t)



BUSH_CELL = 5.6
def get_bush_in_cell(gx, gz):
    if cell_hash(gx, gz, 401) > 0.52:
        return None
    bx = (gx + 0.18 + 0.64 * cell_hash(gx, gz, 402)) * BUSH_CELL
    bz = (gz + 0.18 + 0.64 * cell_hash(gx, gz, 403)) * BUSH_CELL
    if bz > -16.5 and abs(bx) < 5.2:
        return None
    # Avoid ponds
    pcx, pcz = int(np.floor(bx / POND_CELL)), int(np.floor(bz / POND_CELL))
    for pdx in (-1, 0, 1):
        for pdz in (-1, 0, 1):
            pnd = get_pond_in_cell(pcx + pdx, pcz + pdz)
            if pnd is not None and np.hypot(bx - pnd[0], bz - pnd[1]) < pnd[2] + 0.85:
                return None
    # Avoid overlapping tree trunks
    tcx, tcz = int(np.floor(bx / TREE_CELL)), int(np.floor(bz / TREE_CELL))
    for tdx in (-1, 0, 1):
        for tdz in (-1, 0, 1):
            tr = get_tree_in_cell(tcx + tdx, tcz + tdz)
            if tr is not None and np.hypot(bx - tr[0], bz - tr[1]) < 1.65:
                return None
    sc_b = 0.42 + 0.24 * cell_hash(gx, gz, 404)
    rot_b = cell_hash(gx, gz, 405) * 2.0 * np.pi
    has_heart = (cell_hash(gx, gz, 406) < 0.22)
    return (bx, bz, sc_b, rot_b, has_heart)


def find_nearest_bush(x, z, avoid_pos=None, min_dist=0.0, max_dist=16.0):
    bcx, bcz = int(np.floor(x / BUSH_CELL)), int(np.floor(z / BUSH_CELL))
    best = None
    best_score = 1e9
    for dbx in range(-3, 4):
        for dbz in range(-3, 4):
            b = get_bush_in_cell(bcx + dbx, bcz + dbz)
            if b is None:
                continue
            bx, bz = b[0], b[1]
            d = float(np.hypot(bx - x, bz - z))
            if d < min_dist or d > max_dist:
                continue
            score = d
            if avoid_pos is not None:
                d_av = float(np.hypot(bx - avoid_pos[0], bz - avoid_pos[1]))
                score -= min(10.0, d_av) * 0.85
            if score < best_score:
                best_score = score
                best = (bx, bz, b[2])
    return best

def push_out_of_trees(x, z, radius=0.55):
    t_cx = int(np.floor(x / TREE_CELL))
    t_cz = int(np.floor(z / TREE_CELL))
    for dtx in (-1, 0, 1):
        for dtz in (-1, 0, 1):
            tr = get_tree_in_cell(t_cx + dtx, t_cz + dtz)
            if tr is not None:
                tx, tz, sc_t, _ = tr
                min_d = radius + 0.42 * sc_t
                dx, dz = x - tx, z - tz
                d = float(np.hypot(dx, dz))
                if 1e-5 < d < min_d:
                    push = (min_d - d) / d
                    x += dx * push
                    z += dz * push
    return x, z


def build_terrain_chunk(cx, cz, chunk_size=16.0, divs=14):
    """Builds a terrain mesh chunk + any pink-water pond disc meshes inside it."""
    x0, z0 = cx * chunk_size, cz * chunk_size
    step = chunk_size / divs
    verts = []
    for ix in range(divs):
        for iz in range(divs):
            wx0, wz0 = x0 + ix * step, z0 + iz * step
            wx1, wz1 = wx0 + step, wz0 + step
            pts = [(wx0, wz0), (wx1, wz0), (wx1, wz1), (wx0, wz1)]
            p_data = []
            for wx, wz in pts:
                wy = terrain_h(wx, wz)
                n = terrain_normal(wx, wz)
                dirt_mix = 0.5 + 0.5 * np.sin(wx * 0.27 + wz * 0.19) * np.cos(wx * 0.11 - wz * 0.29)
                slope = 1.0 - float(n[1])
                dirt_f = float(np.clip(dirt_mix * 0.75 + slope * 1.8, 0.0, 1.0))
                # Shadowy mossy grass vs earthy plum-dirt
                g_col = np.array([0.74, 0.68, 0.86])
                d_col = np.array([0.92, 0.72, 0.78])
                c = g_col * (1.0 - dirt_f) + d_col * dirt_f
                p_data.append((wx, wy, wz, n[0], n[1], n[2], wx * 0.35, wz * 0.35, c[0], c[1], c[2]))
            for idx in (0, 2, 1, 0, 3, 2):
                verts.extend(p_data[idx])
    return np.array(verts, dtype=np.float32)


def make_water_disc(px, pz, rad, water_y, segs=18):
    verts = []
    angs = np.linspace(0, 2 * np.pi, segs + 1)
    for k in range(segs):
        a0, a1 = angs[k], angs[k + 1]
        x0, z0 = px + np.cos(a0) * rad, pz + np.sin(a0) * rad
        x1, z1 = px + np.cos(a1) * rad, pz + np.sin(a1) * rad
        c = (1.0, 0.72, 0.90)
        verts.extend([px, water_y, pz, 0, 1, 0, 0.5, 0.5, *c])
        verts.extend([x1, water_y, z1, 0, 1, 0, 0.5 + 0.5 * np.cos(a1), 0.5 + 0.5 * np.sin(a1), *c])
        verts.extend([x0, water_y, z0, 0, 1, 0, 0.5 + 0.5 * np.cos(a0), 0.5 + 0.5 * np.sin(a0), *c])
    return np.array(verts, dtype=np.float32)


# --- Low-Poly Mesh Builders (pos3 + normal3 + uv2 + color3 = 11 floats/vert) ---
def make_box(w=1.0, h=1.0, d=1.0, color=(1, 1, 1), uv_scale=(1.0, 1.0)):
    hw, hh, hd = w * 0.5, h * 0.5, d * 0.5
    faces = [
        ((0, 0, 1),  [(-hw, -hh, hd, 0, 0), (hw, -hh, hd, 1, 0), (hw, hh, hd, 1, 1), (-hw, hh, hd, 0, 1)]),
        ((0, 0, -1), [(hw, -hh, -hd, 0, 0), (-hw, -hh, -hd, 1, 0), (-hw, hh, -hd, 1, 1), (hw, hh, -hd, 0, 1)]),
        ((1, 0, 0),  [(hw, -hh, hd, 0, 0), (hw, -hh, -hd, 1, 0), (hw, hh, -hd, 1, 1), (hw, hh, hd, 0, 1)]),
        ((-1, 0, 0), [(-hw, -hh, -hd, 0, 0), (-hw, -hh, hd, 1, 0), (-hw, hh, hd, 1, 1), (-hw, hh, -hd, 0, 1)]),
        ((0, 1, 0),  [(-hw, hh, hd, 0, 0), (hw, hh, hd, 1, 0), (hw, hh, -hd, 1, 1), (-hw, hh, -hd, 0, 1)]),
        ((0, -1, 0), [(-hw, -hh, -hd, 0, 0), (hw, -hh, -hd, 1, 0), (hw, -hh, hd, 1, 1), (-hw, -hh, hd, 0, 1)]),
    ]
    verts = []
    for n, quad in faces:
        for idx in (0, 1, 2, 0, 2, 3):
            x, y, z, u, v = quad[idx]
            verts.extend([x, y, z, n[0], n[1], n[2], u * uv_scale[0], v * uv_scale[1], color[0], color[1], color[2]])
    return np.array(verts, dtype=np.float32)


def make_lathe(profile, segs=10, color=(1, 1, 1), rx_scale=1.0, rz_scale=1.0, uv_u_repeat=1.0, smooth=None):
    if smooth is None:
        smooth = (segs >= 6)
    verts = []
    angs = np.linspace(0, 2 * np.pi, segs + 1)
    n_prof = len(profile)
    # Precompute smooth outward analytical normals per profile ring (handles both +Y and -Y profiles!)
    y_dir = 1.0 if (profile[-1][1] >= profile[0][1]) else -1.0
    ring_n_rad = []
    ring_n_y = []
    for i in range(n_prof):
        i0 = max(0, i - 1)
        i1 = min(n_prof - 1, i + 1)
        dr = (profile[i1][0] - profile[i0][0]) * y_dir
        dy = (profile[i1][1] - profile[i0][1]) * y_dir
        if abs(dy) < 1e-6 and abs(dr) < 1e-6:
            dy = 1.0
        ring_n_rad.append(max(0.0, dy) if abs(dy) > 1e-6 else 0.0)
        ring_n_y.append(-dr)

    def _smooth_norm(i_ring, ang):
        hx = np.cos(ang) / max(1e-4, rx_scale)
        hz = np.sin(ang) / max(1e-4, rz_scale)
        hl = np.hypot(hx, hz) + 1e-6
        nx = (hx / hl) * ring_n_rad[i_ring]
        ny = ring_n_y[i_ring]
        nz = (hz / hl) * ring_n_rad[i_ring]
        nl = np.sqrt(nx * nx + ny * ny + nz * nz)
        if nl > 1e-6:
            return (nx / nl, ny / nl, nz / nl)
        return (hx / hl, 0.0, hz / hl)

    for i in range(n_prof - 1):
        r0, y0 = profile[i]
        r1, y1 = profile[i + 1]
        v0 = i / max(1, n_prof - 1)
        v1 = (i + 1) / max(1, n_prof - 1)
        for j in range(segs):
            a0, a1 = angs[j], angs[j + 1]
            u0 = (j / segs) * uv_u_repeat
            u1 = ((j + 1) / segs) * uv_u_repeat
            p00 = (np.cos(a0) * r0 * rx_scale, y0, np.sin(a0) * r0 * rz_scale)
            p10 = (np.cos(a1) * r0 * rx_scale, y0, np.sin(a1) * r0 * rz_scale)
            p11 = (np.cos(a1) * r1 * rx_scale, y1, np.sin(a1) * r1 * rz_scale)
            p01 = (np.cos(a0) * r1 * rx_scale, y1, np.sin(a0) * r1 * rz_scale)
            if smooth:
                n00 = _smooth_norm(i, a0)
                n10 = _smooth_norm(i, a1)
                n11 = _smooth_norm(i + 1, a1)
                n01 = _smooth_norm(i + 1, a0)
                tri_list = [
                    ((p00, p10, p11), (n00, n10, n11), (u0, v0, u1, v0, u1, v1)),
                    ((p00, p11, p01), (n00, n11, n01), (u0, v0, u1, v1, u0, v1)),
                ]
                for tri, norms, uvs in tri_list:
                    for k, pt in enumerate(tri):
                        nk = norms[k]
                        verts.extend([pt[0], pt[1], pt[2], nk[0], nk[1], nk[2], uvs[k * 2], uvs[k * 2 + 1], color[0], color[1], color[2]])
            else:
                for tri, uvs in [((p00, p10, p11), (u0, v0, u1, v0, u1, v1)), ((p00, p11, p01), (u0, v0, u1, v1, u0, v1))]:
                    e1 = np.subtract(tri[1], tri[0])
                    e2 = np.subtract(tri[2], tri[0])
                    n = np.cross(e2, e1) * y_dir
                    nl = np.linalg.norm(n)
                    n = n / nl if nl > 1e-6 else np.array([0, 1, 0])
                    for k, pt in enumerate(tri):
                        verts.extend([pt[0], pt[1], pt[2], n[0], n[1], n[2], uvs[k * 2], uvs[k * 2 + 1], color[0], color[1], color[2]])
    return np.array(verts, dtype=np.float32)


def make_octa_puff(radius=1.0, color=(1, 1, 1)):
    pts = [(0, radius, 0), (0, -radius, 0), (radius, 0, 0), (-radius, 0, 0), (0, 0, radius), (0, 0, -radius)]
    faces = [
        (0, 4, 2), (0, 2, 5), (0, 5, 3), (0, 3, 4),
        (1, 2, 4), (1, 5, 2), (1, 3, 5), (1, 4, 3),
    ]
    verts = []
    for a, b, c in faces:
        pa, pb, pc = pts[a], pts[b], pts[c]
        n = np.cross(np.subtract(pb, pa), np.subtract(pc, pa))
        n = n / (np.linalg.norm(n) + 1e-6)
        for pt in (pa, pb, pc):
            verts.extend([pt[0], pt[1], pt[2], n[0], n[1], n[2], 0.5, 0.5, color[0], color[1], color[2]])
    return np.array(verts, dtype=np.float32)



def make_lowpoly_moon_sphere(radius=1.0, lat_segs=16, lon_segs=24):
    """Rugged cratered Majora's Mask rocky moon sphere with spherical UVs & deep volcanic relief."""
    rng_m = np.random.default_rng(1337)
    grid = []
    for i in range(lat_segs + 1):
        phi = np.pi * i / lat_segs
        v_uv = i / float(lat_segs)
        row = []
        for j in range(lon_segs + 1):
            u_uv = j / float(lon_segs)
            theta = 2.0 * np.pi * (j % lon_segs) / lon_segs
            x = np.sin(phi) * np.cos(theta)
            y = np.cos(phi)
            z = np.sin(phi) * np.sin(theta)
            # Rugged volcanic crags & crater dips (slightly smoother across center front face for facial features)
            ridge = 0.045 * np.sin(theta * 5.0 + phi * 4.0) * np.cos(phi * 6.0 - theta * 3.0)
            crater = 1.0 + ridge + (rng_m.uniform(-0.070, 0.060) if (0 < i < lat_segs and z < 0.65) else rng_m.uniform(-0.022, 0.022))
            r = radius * crater
            shade = 0.84 + (crater - 1.0) * 2.1
            col = (
                float(np.clip(0.86 * shade, 0.44, 0.98)),
                float(np.clip(0.78 * shade, 0.40, 0.92)),
                float(np.clip(0.92 * shade, 0.48, 1.00)),
            )
            row.append(((x * r, y * r, z * r), col, (u_uv * 2.0, v_uv)))
        grid.append(row)
    verts = []
    for i in range(lat_segs):
        for j in range(lon_segs):
            p00, c00, uv00 = grid[i][j]
            p10, c10, uv10 = grid[i + 1][j]
            p11, c11, uv11 = grid[i + 1][j + 1]
            p01, c01, uv01 = grid[i][j + 1]
            for tri, cols, uvs in [
                ((p00, p10, p11), (c00, c10, c11), (uv00, uv10, uv11)),
                ((p00, p11, p01), (c00, c11, c01), (uv00, uv11, uv01)),
            ]:
                e1 = np.subtract(tri[1], tri[0])
                e2 = np.subtract(tri[2], tri[0])
                n = np.cross(e1, e2)
                nl = np.linalg.norm(n)
                if nl < 1e-6:
                    continue
                n = n / nl
                for pt, col, uv in zip(tri, cols, uvs):
                    verts.extend([pt[0], pt[1], pt[2], n[0], n[1], n[2], uv[0], uv[1], col[0], col[1], col[2]])
    return np.array(verts, dtype=np.float32)


def make_fluffy_puff(radius=1.0, color=(0.98, 0.72, 0.85), seed=42, lat_segs=4, lon_segs=6):
    """Organic lumpy low-poly N64 foliage cloud with spherical UVs for procedural leaf textures."""
    rng_f = np.random.default_rng(seed)
    grid = []
    for i in range(lat_segs + 1):
        phi = np.pi * i / lat_segs
        row = []
        for j in range(lon_segs + 1):
            theta = 2.0 * np.pi * (j % lon_segs) / lon_segs
            x = np.sin(phi) * np.cos(theta)
            y = np.cos(phi) * 0.84  # Slightly pillowy/fluffy vertically
            z = np.sin(phi) * np.sin(theta)
            # Algorithmic lumpy petal clusters (seamless at j == lon_segs)
            if j == lon_segs:
                r, shade = row[0][2], row[0][3]
            else:
                bump = 1.0 + 0.16 * np.sin(theta * 3.0 + seed) * np.sin(phi * 2.0) + rng_f.uniform(-0.10, 0.12)
                if i == 0 or i == lat_segs:
                    bump = 1.0 + rng_f.uniform(-0.04, 0.06)
                r = radius * bump
                # Subtle self-shadowing: brighter crown top, deeper rose underside
                shade = float(np.clip(0.84 + 0.22 * np.cos(phi) + (bump - 1.0) * 0.65, 0.62, 1.15))
            u = (j / lon_segs) * 2.0
            v = (i / lat_segs) * 1.5
            col = (
                float(np.clip(color[0] * shade, 0.0, 1.0)),
                float(np.clip(color[1] * shade, 0.0, 1.0)),
                float(np.clip(color[2] * shade, 0.0, 1.0)),
            )
            row.append(((x * r, y * r, z * r), (u, v), r, shade, col))
        grid.append(row)
    verts = []
    for i in range(lat_segs):
        for j in range(lon_segs):
            p00, uv00, _, _, c00 = grid[i][j]
            p10, uv10, _, _, c10 = grid[i + 1][j]
            p11, uv11, _, _, c11 = grid[i + 1][j + 1]
            p01, uv01, _, _, c01 = grid[i][j + 1]
            for tri, uvs, cols in [
                ((p00, p10, p11), (uv00, uv10, uv11), (c00, c10, c11)),
                ((p00, p11, p01), (uv00, uv11, uv01), (c00, c11, c01)),
            ]:
                e1 = np.subtract(tri[1], tri[0])
                e2 = np.subtract(tri[2], tri[0])
                n = np.cross(e1, e2)
                nl = np.linalg.norm(n)
                if nl < 1e-6:
                    continue
                n = n / nl
                for pt, uv, col in zip(tri, uvs, cols):
                    verts.extend([pt[0], pt[1], pt[2], n[0], n[1], n[2], uv[0], uv[1], col[0], col[1], col[2]])
    return np.array(verts, dtype=np.float32)


def make_fluffy_leaf_texture() -> Image.Image:
    """64x64 algorithmic painted N64 sakura/pastel leaf-cluster texture with dappled highlights."""
    rng_l = np.random.default_rng(8808)
    im = Image.new("RGB", (64, 64), (196, 134, 166))
    d = ImageDraw.Draw(im)
    # Shadow leaf pockets (tiled seamlessly across wrap edges)
    for _ in range(95):
        cx, cy = int(rng_l.integers(0, 64)), int(rng_l.integers(0, 64))
        rx, ry = int(rng_l.integers(3, 8)), int(rng_l.integers(2, 6))
        c = (int(rng_l.integers(142, 178)), int(rng_l.integers(86, 118)), int(rng_l.integers(122, 154)))
        for ox in (-64, 0, 64):
            for oy in (-64, 0, 64):
                d.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=c)
    # Mid pastel pink leaf clusters
    for _ in range(135):
        cx, cy = int(rng_l.integers(0, 64)), int(rng_l.integers(0, 64))
        rx, ry = int(rng_l.integers(3, 7)), int(rng_l.integers(2, 5))
        c = (int(rng_l.integers(226, 252)), int(rng_l.integers(156, 198)), int(rng_l.integers(190, 224)))
        for ox in (-64, 0, 64):
            for oy in (-64, 0, 64):
                d.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=c)
    # Bright blush blossom highlights
    for _ in range(70):
        cx, cy = int(rng_l.integers(0, 64)), int(rng_l.integers(0, 64))
        rx, ry = int(rng_l.integers(2, 4)), int(rng_l.integers(2, 4))
        c = (255, int(rng_l.integers(212, 240)), int(rng_l.integers(230, 248)))
        for ox in (-64, 0, 64):
            for oy in (-64, 0, 64):
                d.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=c)
    return im


def make_pastel_green_bush_texture() -> Image.Image:
    """64x64 algorithmic painted N64 pastel-mint/sage leaf-cluster texture for cherry bushes."""
    rng_g = np.random.default_rng(9909)
    im = Image.new("RGB", (64, 64), (118, 174, 146))
    d = ImageDraw.Draw(im)
    # Soft sage-teal shadow pockets
    for _ in range(95):
        cx, cy = int(rng_g.integers(0, 64)), int(rng_g.integers(0, 64))
        rx, ry = int(rng_g.integers(3, 8)), int(rng_g.integers(2, 6))
        c = (int(rng_g.integers(76, 108)), int(rng_g.integers(126, 158)), int(rng_g.integers(106, 138)))
        for ox in (-64, 0, 64):
            for oy in (-64, 0, 64):
                d.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=c)
    # Mid pastel mint-green leaf clusters
    for _ in range(135):
        cx, cy = int(rng_g.integers(0, 64)), int(rng_g.integers(0, 64))
        rx, ry = int(rng_g.integers(3, 7)), int(rng_g.integers(2, 5))
        c = (int(rng_g.integers(144, 184)), int(rng_g.integers(208, 238)), int(rng_g.integers(170, 204)))
        for ox in (-64, 0, 64):
            for oy in (-64, 0, 64):
                d.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=c)
    # Soft pale-mint leaf highlights
    for _ in range(65):
        cx, cy = int(rng_g.integers(0, 64)), int(rng_g.integers(0, 64))
        rx, ry = int(rng_g.integers(2, 4)), int(rng_g.integers(2, 4))
        c = (int(rng_g.integers(196, 224)), int(rng_g.integers(240, 255)), int(rng_g.integers(212, 236)))
        for ox in (-64, 0, 64):
            for oy in (-64, 0, 64):
                d.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=c)
    return im


def make_gothic_armor_texture() -> Image.Image:
    """64x64 procedural luminous pastel-sakura rose-pearl knight armor & vivid pink filigree texture."""
    rng_a = np.random.default_rng(6661)
    im = Image.new("RGB", (64, 64), (218, 174, 202))
    d = ImageDraw.Draw(im)
    # Soft forged pearl-rose shimmer grain
    for _ in range(180):
        x, y = int(rng_a.integers(0, 64)), int(rng_a.integers(0, 64))
        c = int(rng_a.integers(198, 240))
        d.point((x, y), fill=(min(255, c + 14), max(0, c - 26), min(255, c + 2)))
    # Horizontal gothic armor lames / plate seams with soft mauve shadow & sakura highlight
    for y in range(0, 64, 16):
        d.line([(0, y), (63, y)], fill=(144, 92, 126))
        d.line([(0, y + 1), (63, y + 1)], fill=(255, 228, 244))
    # Ornate V-chevron bright rose-pink gothic filigree engravings!
    for x0 in range(0, 64, 16):
        for y0 in range(0, 64, 16):
            d.line([(x0 + 2, y0 + 4), (x0 + 8, y0 + 12), (x0 + 14, y0 + 4)], fill=(246, 128, 192))
            d.line([(x0 + 4, y0 + 4), (x0 + 8, y0 + 9), (x0 + 12, y0 + 4)], fill=(255, 214, 238))
    return im


def make_gothic_chainmail_texture() -> Image.Image:
    """64x64 light pastel rose-silver chainmail skirt texture with bright pink trim."""
    im = Image.new("RGB", (64, 64), (196, 148, 180))
    d = ImageDraw.Draw(im)
    for y in range(0, 64, 4):
        off = 2 if (y // 4) % 2 == 1 else 0
        for x in range(0, 64, 4):
            d.ellipse([x + off, y, x + off + 3, y + 3], outline=(246, 208, 232))
    # Bright sakura-rose trim near the top waistband
    d.rectangle([0, 0, 63, 5], fill=(252, 150, 204))
    return im


def make_spooky_trunk(height=7.6, segs=7, rings=9):
    """Tall, spindly, subtly twisting gnarled Dark Souls Shadow Forest trunk."""
    profile = [
        (0.00, 0.54, 0.00, 0.00, (0.20, 0.13, 0.19)),
        (0.09, 0.34, 0.05, 0.02, (0.24, 0.16, 0.22)),
        (0.22, 0.25, 0.14, -0.06, (0.26, 0.17, 0.24)),
        (0.38, 0.21, 0.18, -0.14, (0.25, 0.17, 0.23)),
        (0.54, 0.17, 0.06, -0.10, (0.27, 0.18, 0.25)),
        (0.70, 0.14, -0.10, 0.04, (0.28, 0.19, 0.26)),
        (0.86, 0.10, -0.16, 0.12, (0.26, 0.18, 0.25)),
        (1.00, 0.05, -0.12, 0.16, (0.24, 0.16, 0.23)),
    ]
    ring_pts = []
    for fy, rad, ox, oz, col in profile:
        y = fy * height
        pts = []
        for j in range(segs):
            th = 2.0 * np.pi * j / segs + fy * 1.15  # subtle spiral bark twist!
            # Gnarled fluted root ridges near the base
            ridge = 1.0 + (0.24 * np.sin(th * 4.0) if fy < 0.18 else 0.07 * np.sin(th * 3.0 + fy * 5.0))
            pts.append((ox + np.cos(th) * rad * ridge, y, oz + np.sin(th) * rad * ridge))
        ring_pts.append((pts, col))
    verts = []
    for i in range(len(ring_pts) - 1):
        r0, c0 = ring_pts[i]
        r1, c1 = ring_pts[i + 1]
        for j in range(segs):
            jn = (j + 1) % segs
            p00, p10 = r0[j], r0[jn]
            p11, p01 = r1[jn], r1[j]
            for tri, cols in [((p00, p10, p11), (c0, c0, c1)), ((p00, p11, p01), (c0, c1, c1))]:
                e1 = np.subtract(tri[1], tri[0])
                e2 = np.subtract(tri[2], tri[0])
                n = np.cross(e2, e1)
                nl = np.linalg.norm(n)
                n = n / nl if nl > 1e-6 else np.array([0, 1, 0])
                for pt, col in zip(tri, cols):
                    verts.extend([pt[0], pt[1], pt[2], n[0], n[1], n[2], 0.5, 0.5, col[0], col[1], col[2]])
    return np.array(verts, dtype=np.float32)

def make_black_knight_greatsword():
    """Sculpted Black Knight Greatsword with curved notched cutouts & clean blade UVs for scratched steel texture."""
    slices = [
        (0.00, 0.142, 0.044, 0.0,  (0.68, 0.58, 0.76)),
        (0.24, 0.158, 0.046, 0.02, (0.74, 0.64, 0.82)),
        (0.43, 0.104, 0.038, 0.01, (0.64, 0.54, 0.72)),
        (0.67, 0.144, 0.042, 0.03, (0.78, 0.68, 0.86)),
        (0.91, 0.090, 0.036, 0.01, (0.68, 0.58, 0.76)),
        (1.16, 0.126, 0.038, 0.04, (0.82, 0.72, 0.90)),
        (1.42, 0.078, 0.030, 0.02, (0.88, 0.78, 0.94)),
        (1.72, 0.006, 0.008, 0.00, (0.96, 0.88, 1.00)),
    ]
    verts = []
    def ring_pts(y, w, t, off):
        return [
            (w + off, y, 0.0),
            (off * 0.3, y, t),
            (-w + off * 0.6, y, 0.0),
            (off * 0.3, y, -t),
        ]
    for i in range(len(slices) - 1):
        y0, w0, t0, o0, c0 = slices[i]
        y1, w1, t1, o1, c1 = slices[i + 1]
        v0 = (y0 / 1.72) * 2.5
        v1 = (y1 / 1.72) * 2.5
        r0 = ring_pts(y0, w0, t0, o0)
        r1 = ring_pts(y1, w1, t1, o1)
        for j in range(4):
            jn = (j + 1) % 4
            u0 = (j % 2) * 0.5
            u1 = u0 + 0.5
            p00, p10 = r0[j], r0[jn]
            p11, p01 = r1[jn], r1[j]
            for tri, cols, uvs in [
                ((p00, p10, p11), (c0, c0, c1), ((u0, v0), (u1, v0), (u1, v1))),
                ((p00, p11, p01), (c0, c1, c1), ((u0, v0), (u1, v1), (u0, v1))),
            ]:
                e1 = np.subtract(tri[1], tri[0])
                e2 = np.subtract(tri[2], tri[0])
                n = np.cross(e2, e1)
                nl = np.linalg.norm(n)
                n = n / nl if nl > 1e-6 else np.array([0, 0, 1])
                for pt, col, uv in zip(tri, cols, uvs):
                    verts.extend([pt[0], pt[1], pt[2], n[0], n[1], n[2], uv[0], uv[1], col[0], col[1], col[2]])
    return np.array(verts, dtype=np.float32)


# --- Procedural N64 Textures ---
def make_dirty_pink_brick_texture() -> Image.Image:
    rng = np.random.default_rng(77)
    im = Image.new("RGB", (64, 64), (72, 46, 62))
    d = ImageDraw.Draw(im)
    for row in range(4):
        y0 = row * 16
        offset = 16 if (row % 2 == 1) else 0
        for col in range(-1, 3):
            x0 = col * 32 + offset
            tone = int(rng.integers(-12, 14))
            r = int(np.clip(168 + tone, 120, 210))
            g = int(np.clip(108 + tone // 2, 75, 145))
            b = int(np.clip(134 + tone, 95, 170))
            d.rectangle([x0 + 1, y0 + 1, x0 + 30, y0 + 14], fill=(r, g, b))
            d.line([(x0 + 1, y0 + 1), (x0 + 30, y0 + 1)], fill=(min(255, r + 22), min(255, g + 18), min(255, b + 20)))
            d.line([(x0 + 1, y0 + 14), (x0 + 30, y0 + 14)], fill=(r - 32, g - 26, b - 28))
    arr = np.asarray(im).copy().astype(np.int32)
    arr = np.clip(arr + rng.integers(-18, 15, size=(64, 64, 1)), 25, 235).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def make_forest_ground_texture() -> Image.Image:
    """64x64 procedural dreamy pastel-lavender / lilac forest meadow ground texture."""
    rng = np.random.default_rng(4242)
    arr = np.zeros((64, 64, 3), dtype=np.int32)
    arr[:, :] = [174, 146, 204]
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    # Soft pastel lavender, blush-lilac, and mint-moss dapples
    for _ in range(95):
        x, y = int(rng.integers(0, 64)), int(rng.integers(0, 64))
        w, h = int(rng.integers(2, 7)), int(rng.integers(2, 6))
        if rng.random() < 0.55:
            # Soft pastel lilac-moss patch
            col = (int(rng.integers(156, 192)), int(rng.integers(164, 198)), int(rng.integers(198, 228)))
        else:
            # Dreamy pastel pink-lavender petal/earth patch
            col = (int(rng.integers(186, 218)), int(rng.integers(142, 174)), int(rng.integers(196, 226)))
        d.ellipse([x, y, x + w, y + h], fill=col)
    for _ in range(70):
        x, y = int(rng.integers(0, 64)), int(rng.integers(2, 63))
        d.line([(x, y), (x + int(rng.integers(-1, 2)), y - 2)], fill=(192, 214, 198))
    arr = np.asarray(im).astype(np.int32) + rng.integers(-8, 8, size=(64, 64, 1))
    return Image.fromarray(np.clip(arr, 90, 245).astype(np.uint8), "RGB")


def make_pink_water_texture() -> Image.Image:
    """64x64 dreamy pastel-pink pond water with soft ripples."""
    y_g, x_g = np.mgrid[0:64, 0:64]
    wave = 0.5 + 0.5 * np.sin(x_g * 0.29 + np.sin(y_g * 0.20) * 1.4) * np.cos(y_g * 0.29)
    r = np.clip(226 + wave * 28, 0, 255).astype(np.uint8)
    g = np.clip(134 + wave * 54, 0, 255).astype(np.uint8)
    b = np.clip(186 + wave * 42, 0, 255).astype(np.uint8)
    return Image.fromarray(np.stack([r, g, b], axis=-1), "RGB")


def make_crochet_hat_texture() -> Image.Image:
    im = Image.new("RGB", (64, 64), (250, 175, 208))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 63, 16], fill=(248, 152, 194))
    for x in range(0, 64, 8):
        d.rectangle([x + 2, 2, x + 5, 12], fill=(255, 205, 226))
    d.rectangle([6, 18, 57, 56], fill=(255, 244, 246), outline=(245, 160, 198), width=3)
    d.line([(32, 26), (22, 42)], fill=(95, 175, 92), width=3)
    d.line([(32, 26), (42, 42)], fill=(95, 175, 92), width=3)
    d.polygon([(32, 24), (44, 20), (39, 29)], fill=(88, 165, 86))
    d.ellipse([13, 37, 27, 51], fill=(235, 38, 72), outline=(165, 20, 48))
    d.ellipse([36, 37, 50, 51], fill=(235, 38, 72), outline=(165, 20, 48))
    d.point([(18, 41), (19, 41), (41, 41), (42, 41)], fill=(255, 210, 220))
    return im


def make_cherry_shield_texture() -> Image.Image:
    rng = np.random.default_rng(314)
    im = Image.new("RGB", (64, 64), (66, 44, 52))
    d = ImageDraw.Draw(im)
    for x in range(0, 64, 8):
        shade = int(rng.integers(-8, 9))
        d.rectangle([x, 0, x + 7, 63], fill=(66 + shade, 44 + shade // 2, 52 + shade))
    d.rectangle([0, 0, 63, 63], outline=(42, 26, 36), width=4)
    d.line([(32, 16), (23, 34)], fill=(118, 138, 108), width=2)
    d.line([(32, 16), (41, 34)], fill=(118, 138, 108), width=2)
    d.polygon([(32, 15), (42, 12), (38, 20)], fill=(112, 134, 104))
    d.ellipse([16, 32, 29, 46], fill=(178, 86, 112), outline=(118, 52, 74))
    d.ellipse([34, 32, 47, 46], fill=(178, 86, 112), outline=(118, 52, 74))
    d.point([(20, 36), (21, 36), (38, 36), (39, 36)], fill=(224, 164, 178))
    arr = np.asarray(im).astype(np.int32) + rng.integers(-8, 8, size=(64, 64, 1))
    return Image.fromarray(np.clip(arr, 15, 240).astype(np.uint8), "RGB")



def _load_font(size: int, serif: bool = False):
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
            "C:/Windows/Fonts/georgiab.ttf",
            "C:/Windows/Fonts/timesbd.ttf",
            "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
        ]
        if serif
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
    )
    for fp in candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def make_hud_hearts_image(hp: float, max_hp: float = 100.0, stamina: float = 100.0, max_stamina: float = 100.0, demo_label: str = "", hp_trail: float = None) -> Image.Image:
    """Sleek Dark Souls continuous HP bar (with trailing yellow damage chunk) + emerald stamina bar (or move label in --demo mode)."""
    if demo_label:
        im_b = Image.new("RGBA", (760, 96), (0, 0, 0, 0))
        db = ImageDraw.Draw(im_b)
        db.rounded_rectangle([6, 6, 754, 90], radius=14, fill=(22, 12, 32, 220), outline=(248, 156, 210, 245), width=4)
        f_big = _load_font(46, serif=False)
        bbox = db.textbbox((0, 0), demo_label, font=f_big)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx = max(16, (760 - tw) // 2)
        ty = max(10, (96 - th) // 2 - 4)
        db.text((tx + 2, ty + 2), demo_label, font=f_big, fill=(10, 4, 16, 230))
        db.text((tx, ty), demo_label, font=f_big, fill=(255, 244, 252, 255))
        return im_b

    im = Image.new("RGBA", (260, 56), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # 1. Continuous Dark Souls HP Bar (visibly grows wider with VIT! crimson-rose fill + amber damage-drain trail)
    hp_bar_w = int(round(max(140, min(244, 180 + (float(max_hp) - 100.0) * 0.90))))
    hx0, hy0, hx1, hy1 = 8, 8, 8 + hp_bar_w, 26
    d.rectangle([hx0 - 1, hy0 - 1, hx1 + 1, hy1 + 1], fill=(16, 10, 22, 230), outline=(218, 166, 200, 245), width=1)
    d.rectangle([hx0 + 1, hy0 + 1, hx1 - 1, hy1 - 1], fill=(42, 18, 34, 225))
    inner_w = (hx1 - hx0) - 4
    hp_frac = max(0.0, min(1.0, float(hp) / max(1.0, float(max_hp))))
    tr_val = float(hp) if hp_trail is None else max(float(hp), float(hp_trail))
    tr_frac = max(0.0, min(1.0, tr_val / max(1.0, float(max_hp))))
    tr_w = int(round(inner_w * tr_frac))
    hp_w = int(round(inner_w * hp_frac))
    if tr_w > hp_w:
        d.rectangle([hx0 + 2, hy0 + 2, hx0 + 2 + tr_w, hy1 - 2], fill=(246, 202, 86, 245))
    if hp_w > 0:
        d.rectangle([hx0 + 2, hy0 + 2, hx0 + 2 + hp_w, hy1 - 2], fill=(238, 64, 128, 252))
        d.rectangle([hx0 + 2, hy0 + 2, hx0 + 2 + hp_w, hy0 + 5], fill=(255, 164, 206, 255))
        d.line([(hx0 + 2, hy1 - 3), (hx0 + 2 + hp_w, hy1 - 3)], fill=(156, 28, 76, 255))

    # 2. Dark Souls Stamina Bar underneath the HP bar (visibly grows wider with END!)
    stam_bar_w = int(round(max(120, min(220, 156 + (float(max_stamina) - 100.0) * 1.15))))
    bx0, by0, bx1, by1 = 8, 33, 8 + stam_bar_w, 46
    d.rectangle([bx0 - 1, by0 - 1, bx1 + 1, by1 + 1], fill=(16, 10, 22, 225), outline=(168, 134, 164, 235), width=1)
    d.rectangle([bx0 + 1, by0 + 1, bx1 - 1, by1 - 1], fill=(28, 22, 34, 220))
    frac = max(0.0, min(1.0, float(stamina) / max(1.0, float(max_stamina))))
    fill_w = int(round((bx1 - bx0 - 4) * frac))
    if fill_w > 0:
        d.rectangle([bx0 + 2, by0 + 2, bx0 + 2 + fill_w, by1 - 2], fill=(104, 216, 148, 248))
        d.line([(bx0 + 2, by0 + 3), (bx0 + 2 + fill_w, by0 + 3)], fill=(186, 250, 208, 255))
    return im


def make_boss_hud_image(name: str, hp: float, max_hp: float = 260.0, hp_trail: float = None) -> Image.Image:
    """Dark Souls bottom-center Boss HP Bar with serif/bold boss title & trailing yellow damage chunk."""
    im = Image.new("RGBA", (640, 66), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f_title = _load_font(22, serif=True)
    # Boss title with crisp drop shadow (Dark Souls style)
    tx, ty = 14, 4
    d.text((tx + 2, ty + 2), name, font=f_title, fill=(8, 4, 14, 235))
    d.text((tx, ty), name, font=f_title, fill=(252, 236, 246, 255))

    # Wide crimson Boss HP bar with ornate pale-gold/rose border
    bx0, by0, bx1, by1 = 12, 34, 628, 54
    d.rectangle([bx0 - 2, by0 - 2, bx1 + 2, by1 + 2], fill=(14, 8, 20, 235), outline=(228, 178, 198, 248), width=2)
    d.rectangle([bx0 + 1, by0 + 1, bx1 - 1, by1 - 1], fill=(38, 14, 28, 228))
    inner_w = (bx1 - bx0) - 4
    hp_frac = max(0.0, min(1.0, float(hp) / max(1.0, float(max_hp))))
    tr_val = float(hp) if hp_trail is None else max(float(hp), float(hp_trail))
    tr_frac = max(0.0, min(1.0, tr_val / max(1.0, float(max_hp))))
    tr_w = int(round(inner_w * tr_frac))
    hp_w = int(round(inner_w * hp_frac))
    if tr_w > hp_w:
        d.rectangle([bx0 + 2, by0 + 2, bx0 + 2 + tr_w, by1 - 2], fill=(248, 204, 82, 248))
    if hp_w > 0:
        d.rectangle([bx0 + 2, by0 + 2, bx0 + 2 + hp_w, by1 - 2], fill=(198, 28, 66, 252))
        d.rectangle([bx0 + 2, by0 + 2, bx0 + 2 + hp_w, by0 + 6], fill=(248, 108, 142, 255))
        d.line([(bx0 + 2, by1 - 3), (bx0 + 2 + hp_w, by1 - 3)], fill=(116, 12, 36, 255))
    return im


def make_estus_hotdog_hud_image(count: int) -> Image.Image:
    """Dark Souls bottom-left quick-item Estus slot featuring a glowing Hot Dog icon + charge count!"""
    im = Image.new("RGBA", (112, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    has_dog = count > 0

    # 1. Dark Souls ornate vertical item slot frame (obsidian fill + antique gold double border)
    fx0, fy0, fx1, fy1 = 10, 6, 102, 104
    d.rectangle([fx0 - 2, fy0 - 2, fx1 + 2, fy1 + 2], fill=(10, 8, 16, 225), outline=(112, 86, 52, 235), width=2)
    d.rectangle([fx0, fy0, fx1, fy1], fill=(22, 16, 28, 220), outline=(212, 174, 108, 248), width=2)
    # Corner filigree ticks (classic Dark Souls diamond frame corners)
    for cx, cy in ((fx0, fy0), (fx1, fy0), (fx0, fy1), (fx1, fy1)):
        d.rectangle([cx - 3, cy - 3, cx + 3, cy + 3], fill=(238, 204, 136, 255))

    # 2. Subtle warm Estus amber aura behind the hot dog when charges > 0
    if has_dog:
        d.ellipse([22, 20, 90, 88], fill=(242, 168, 56, 48))
        d.ellipse([30, 28, 82, 80], fill=(255, 204, 88, 56))

    # 3. Diagonal Hot Dog Icon (drawn on supersampled rotated layer for crisp tilted silhouette!)
    hd = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    hd_d = ImageDraw.Draw(hd)
    bun_back  = (208, 152, 78, 255) if has_dog else (106, 96, 86, 210)
    bun_front = (238, 188, 110, 255) if has_dog else (124, 114, 104, 210)
    bun_rim   = (132, 82, 34, 255) if has_dog else (64, 58, 54, 210)
    dog_col   = (196, 62, 42, 255) if has_dog else (96, 72, 68, 210)
    dog_hi    = (236, 108, 82, 255) if has_dog else (122, 98, 94, 210)
    grill_col = (112, 26, 18, 230) if has_dog else (58, 44, 42, 180)
    must_col  = (255, 216, 48, 255) if has_dog else (138, 128, 86, 190)

    # Back bun pillow
    hd_d.rounded_rectangle([14, 30, 82, 62], radius=14, fill=bun_back, outline=bun_rim, width=2)
    # Grilled frankfurter sausage protruding slightly past both bun ends!
    hd_d.rounded_rectangle([6, 36, 90, 56], radius=10, fill=dog_col, outline=(104, 24, 16, 255), width=2)
    hd_d.rounded_rectangle([12, 39, 84, 44], radius=3, fill=dog_hi)
    # Diagonal grill marks across the sausage
    for gx in (24, 40, 56, 72):
        hd_d.line([(gx, 38), (gx - 4, 50)], fill=grill_col, width=2)
    # Front bun lip cradling the bottom half
    hd_d.rounded_rectangle([16, 48, 80, 68], radius=11, fill=bun_front, outline=bun_rim, width=2)
    # Classic bright yellow mustard zigzag squiggle right along the sausage!
    m_pts = [(16, 46), (23, 40), (31, 49), (39, 40), (47, 49), (55, 40), (63, 49), (71, 40), (79, 46)]
    hd_d.line(m_pts, fill=must_col, width=4, joint="curve")

    hd_rot = hd.rotate(38, resample=Image.BICUBIC)
    im.alpha_composite(hd_rot, (8, 7))

    # 4. Crisp Dark Souls charge count in the bottom-right corner of the frame
    f_num = _load_font(26, serif=True)
    num_s = str(max(0, int(count)))
    nx, ny = (74 if count < 10 else 64), 72
    d.text((nx + 2, ny + 2), num_s, font=f_num, fill=(6, 4, 10, 245))
    d.text((nx, ny), num_s, font=f_num, fill=(252, 244, 224, 255) if has_dog else (150, 142, 146, 220))

    # 5. Subtle Dark Souls item name strip below the frame
    f_lbl = _load_font(13, serif=True)
    d.rectangle([10, 108, 102, 125], fill=(12, 8, 18, 210), outline=(156, 124, 78, 195), width=1)
    d.text((22, 109), "HOT DOG", font=f_lbl, fill=(244, 226, 196, 245))
    return im


def make_fairy_wing_mesh(length=0.28, width=0.11, col=(1.0, 0.88, 0.96)):
    """Detailed sculpted teardrop dragonfly fairy wing with delicate inner vein ribs!"""
    pts_top = []
    pts_bot = []
    segs = 7
    for k in range(segs + 1):
        u = k / segs
        x = u * length
        w = width * (np.sin(u * np.pi) ** 0.72) * (0.45 + 0.75 * u)
        camber = 0.014 * np.sin(u * np.pi)
        pts_top.append((x, w * 0.65, camber))
        pts_bot.append((x, -w * 0.42, camber))
    verts = []
    for k in range(segs):
        t0, t1 = pts_top[k], pts_top[k + 1]
        b0, b1 = pts_bot[k], pts_bot[k + 1]
        for tri in ((b0, t0, t1), (b0, t1, b1), (b0, t1, t0), (b0, b1, t1)):
            for p in tri:
                verts.extend([p[0], p[1], p[2], 0, 0, 1, 0.5, 0.5, col[0], col[1], col[2]])
    vein_col = (1.0, 0.97, 1.0)
    for k in range(segs):
        x0, x1 = (k / segs) * length, ((k + 1) / segs) * length
        y0, y1 = 0.008, 0.008
        for tri in (
            ((x0, -y0, 0.015), (x0, y0, 0.015), (x1, y1, 0.015)),
            ((x0, -y0, 0.015), (x1, y1, 0.015), (x1, -y1, 0.015)),
        ):
            for p in tri:
                verts.extend([p[0], p[1], p[2], 0, 0, 1, 0.5, 0.5, *vein_col])
    return np.array(verts, dtype=np.float32)


def make_heart_drop_mesh():
    """3D low-poly floating pastel-pink Recovery Heart."""
    verts = []
    # Two overlapping octa/diamond lobes + bottom tip for a crisp N64 heart
    for ox in (-0.09, 0.09):
        sub = make_octa_puff(0.13, (0.98, 0.34, 0.62))
        arr = sub.reshape(-1, 11).copy()
        arr[:, 0] += ox
        arr[:, 1] += 0.06
        arr[:, 2] *= 0.65
        verts.append(arr)
    bot = make_octa_puff(0.15, (0.96, 0.28, 0.56)).reshape(-1, 11).copy()
    bot[:, 1] -= 0.04
    bot[:, 2] *= 0.65
    verts.append(bot)
    return np.concatenate(verts, axis=0).astype(np.float32).ravel()


VERTEX_SHADER = """
#version 330
in vec3 in_pos;
in vec3 in_norm;
in vec2 in_uv;
in vec3 in_col;

uniform mat4 u_mvp;
uniform mat4 u_model;
uniform mat4 u_light_vp;

out vec3 v_world_pos;
out vec4 v_light_pos;
out vec3 v_norm;
out vec2 v_uv;
out vec3 v_col;

void main() {
    vec4 wp = u_model * vec4(in_pos, 1.0);
    v_world_pos = wp.xyz;
    v_light_pos = u_light_vp * wp;
    v_norm = normalize(mat3(u_model) * in_norm);
    v_uv = in_uv;
    v_col = in_col;
    gl_Position = u_mvp * vec4(in_pos, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330
in vec3 v_world_pos;
in vec4 v_light_pos;
in vec3 v_norm;
in vec2 v_uv;
in vec3 v_col;

uniform sampler2D u_tex;
uniform int u_use_tex;
uniform sampler2D u_shadow_map;
uniform int u_use_shadow;
uniform vec3 u_cam_pos;
uniform vec3 u_fog_col;
uniform float u_fog_density;
uniform float u_emissive;
uniform float u_alpha;
uniform int u_is_trail;
uniform int u_is_glow;
uniform int u_is_hud;
uniform int u_is_ground;

uniform vec3 u_lights[8];
uniform vec3 u_light_cols[8];
uniform vec3 u_glow_col;

out vec4 f_color;

float g_hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.5);
    return fract(p.x * p.y);
}
float g_noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(
        mix(g_hash21(i), g_hash21(i + vec2(1.0, 0.0)), f.x),
        mix(g_hash21(i + vec2(0.0, 1.0)), g_hash21(i + vec2(1.0, 1.0)), f.x),
        f.y
    );
}
float g_fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 4; i++) {
        v += a * g_noise(p);
        p = p * 2.04 + vec2(13.7, 29.3);
        a *= 0.5;
    }
    return v;
}

void main() {
    if (u_is_hud == 1) {
        vec4 hc = texture(u_tex, v_uv);
        f_color = hc;
        return;
    }
    if (u_is_glow == 1) {
        float d = length(v_uv - vec2(0.5, 0.5)) * 2.0;
        float falloff = pow(max(0.0, 1.0 - d), 2.6);
        if (falloff <= 0.005) discard;
        vec3 g_col = mix(u_glow_col, vec3(1.0, 0.94, 0.96), falloff * 0.65);
        f_color = vec4(g_col, falloff * u_alpha);
        return;
    }
    if (u_is_trail == 1) {
        vec3 trail_dark = vec3(0.15, 0.08, 0.17);
        vec3 trail_pink = vec3(0.95, 0.56, 0.76);
        vec3 t_col = mix(trail_dark, trail_pink, smoothstep(0.0, 1.0, 0.35 * v_uv.x + 0.65 * v_uv.y));
        float a = pow(clamp(v_uv.x, 0.0, 1.0), 1.30) * (0.28 + 0.44 * clamp(v_uv.y, 0.0, 1.0));
        f_color = vec4(t_col, a);
        return;
    }
    if (u_is_trail == 2) {
        vec3 e_dark = vec3(0.46, 0.18, 0.72);
        vec3 e_pink = vec3(1.00, 0.62, 0.92);
        vec3 t_col = mix(e_dark, e_pink, smoothstep(0.0, 1.0, 0.35 * v_uv.x + 0.65 * v_uv.y));
        float a = pow(clamp(v_uv.x, 0.0, 1.0), 1.25) * (0.24 + 0.44 * clamp(v_uv.y, 0.0, 1.0));
        f_color = vec4(t_col, a);
        return;
    }
    if (u_is_trail == 3) {
        // Airy helicopter wind-blade action trail (bright white-cream inner edge -> breezy sky-pastel outer edge)
        vec3 w_in  = vec3(1.00, 0.97, 0.86);
        vec3 w_out = vec3(0.84, 0.92, 1.00);
        vec3 t_col = mix(w_in, w_out, clamp(v_uv.y, 0.0, 1.0));
        float a = pow(clamp(v_uv.x, 0.0, 1.0), 1.15) * (0.18 + 0.58 * sin(clamp(v_uv.y, 0.0, 1.0) * 3.14159));
        f_color = vec4(t_col, a);
        return;
    }
    vec3 base = v_col;
    vec3 N = normalize(v_norm);
    float ground_spec_mult = 1.0;
    if (u_is_ground == 1) {
        // Multi-scale world-space procedural terrain splatting + bump/normal mapping + grass-root AO + wet shoreline!
        vec2 wp = v_world_pos.xz;
        vec3 t_fine = texture(u_tex, wp * 0.28).rgb;
        vec3 t_mid  = texture(u_tex, wp * 0.075 + vec2(0.37, 0.61)).rgb;
        vec3 soil_tex = mix(t_fine, t_mid, 0.36);

        float moss_n = g_fbm(wp * 0.16 + vec2(4.2, -7.1));
        float micro_n = g_noise(wp * 2.8);
        float moss_mask = smoothstep(0.44, 0.72, moss_n + (micro_n - 0.5) * 0.18);

        // Subtle winding dusty-rose footpath leading down the Shadow Forest gauntlet
        float path_center = sin(wp.y * 0.055) * 2.2;
        float path_dist = abs(wp.x - path_center);
        float path_mask = smoothstep(2.6, 0.65, path_dist) * (0.55 + 0.45 * g_noise(wp * 0.45));
        moss_mask *= (1.0 - path_mask * 0.78);

        vec3 loam_col = v_col * soil_tex * vec3(1.04, 0.96, 1.08);
        vec3 moss_col = vec3(0.56, 0.76, 0.66) * (0.72 + 0.46 * t_fine.g);
        vec3 path_col = vec3(0.76, 0.60, 0.72) * (0.76 + 0.44 * t_fine.r);
        base = mix(loam_col, moss_col, moss_mask * 0.72);
        base = mix(base, path_col, path_mask * 0.48);

        // Subtle dark grass-root contact AO in dense mossy beds so grass blades feel physically rooted
        float root_ao = 1.0 - moss_mask * 0.16 * (0.5 + 0.5 * g_noise(wp * 1.4));
        base *= root_ao;

        // Lush scattered fallen pastel-pink, rose-red & pastel-orange petals resting on the forest floor!
        vec2 p_cell = floor(wp * 3.8);
        vec2 p_f = fract(wp * 3.8) - 0.5;
        float p_rnd = g_hash21(p_cell + vec2(19.3, 47.1));
        if (p_rnd > 0.80) {
            vec2 p_off = (vec2(g_hash21(p_cell + 3.1), g_hash21(p_cell + 9.7)) - 0.5) * 0.58;
            float pd = length((p_f - p_off) * vec2(1.0, 1.45));
            float p_mask = smoothstep(0.16, 0.05, pd);
            float pc_pick = fract(p_rnd * 17.3);
            vec3 petal_c = (pc_pick < 0.42) ? vec3(1.00, 0.74, 0.90) :
                           (pc_pick < 0.72) ? vec3(1.00, 0.72, 0.56) :
                                              vec3(0.95, 0.30, 0.46);
            base = mix(base, petal_c, p_mask * 0.88);
        }

        // Wet glossy shoreline darkening & sheen where terrain dips into shimmering pond basins
        float wet = smoothstep(-0.08, -0.45, v_world_pos.y);
        base = mix(base, base * vec3(0.64, 0.58, 0.74), wet * 0.65);
        ground_spec_mult = mix(0.65, 2.40, wet);

        // Procedural bump / normal perturbation from multi-scale soil & pebble heightfield!
        float eps = 0.06;
        float h0 = g_fbm(wp * 1.35) * 0.55 + g_noise(wp * 4.8) * 0.30 + t_fine.r * 0.25;
        float hx = g_fbm((wp + vec2(eps, 0.0)) * 1.35) * 0.55 + g_noise((wp + vec2(eps, 0.0)) * 4.8) * 0.30 + texture(u_tex, (wp + vec2(eps, 0.0)) * 0.28).r * 0.25;
        float hz = g_fbm((wp + vec2(0.0, eps)) * 1.35) * 0.55 + g_noise((wp + vec2(0.0, eps)) * 4.8) * 0.30 + texture(u_tex, (wp + vec2(0.0, eps)) * 0.28).r * 0.25;
        vec3 bump = vec3((h0 - hx) / eps, 0.0, (h0 - hz) / eps) * 0.19;
        N = normalize(N + bump);
    } else if (u_use_tex == 1) {
        vec4 texel = texture(u_tex, v_uv);
        if (texel.a < 0.35) discard;
        base *= texel.rgb;
    }

    vec3 V = normalize(u_cam_pos - v_world_pos);
    vec3 dir_light = normalize(vec3(0.3, 0.9, 0.4));
    // 2048x2048 9-tap PCF soft directional shadows from trees, roses, swords, & characters!
    float sh_fac = 1.0;
    if (u_use_shadow == 1) {
        vec3 sp = v_light_pos.xyz / v_light_pos.w;
        sp = sp * 0.5 + 0.5;
        if (sp.x > 0.01 && sp.x < 0.99 && sp.y > 0.01 && sp.y < 0.99 && sp.z < 1.0) {
            float bias = max(0.0014, 0.0032 * (1.0 - max(dot(N, dir_light), 0.0)));
            float sh = 0.0;
            vec2 texel = vec2(1.0 / 2048.0);
            for (int dx = -1; dx <= 1; dx++) {
                for (int dy = -1; dy <= 1; dy++) {
                    float d = texture(u_shadow_map, sp.xy + vec2(dx, dy) * texel * 1.45).r;
                    sh += (sp.z - bias > d) ? 0.44 : 1.0;
                }
            }
            sh_fac = sh / 9.0;
        }
    }
    float diff = max(dot(N, dir_light), 0.0) * 0.46 * sh_fac;
    float wrap = clamp(dot(N, dir_light) * 0.5 + 0.5, 0.0, 1.0);
    // Melee/Dark Souls metallic Blinn-Phong sheen + twilight aurora Fresnel rim-light!
    vec3 H = normalize(dir_light + V);
    float spec = pow(max(dot(N, H), 0.0), 22.0) * 0.22 * sh_fac * ground_spec_mult;
    float rim = pow(1.0 - max(dot(N, V), 0.0), 2.8) * smoothstep(-0.15, 0.60, N.y) * 0.32;
    vec3 rim_col = vec3(0.96, 0.60, 0.94);
    vec3 lit = base * (vec3(0.30, 0.23, 0.36) + vec3(0.75, 0.68, 0.85) * (diff * 0.82 + wrap * 0.14 * (0.55 + 0.45 * sh_fac)))
             + (base * 0.55 + vec3(0.45)) * spec
             + rim_col * rim;

    for (int i = 0; i < 8; i++) {
        vec3 to_l = u_lights[i] - v_world_pos;
        float dist = length(to_l);
        float atten = 1.0 / (1.0 + 0.14 * dist + 0.07 * dist * dist);
        float ndl = max(dot(N, normalize(to_l)), 0.15);
        lit += base * u_light_cols[i] * ndl * atten;
    }

    lit += base * u_emissive;

    float cam_dist = length(u_cam_pos - v_world_pos);
    float fog_f = 1.0 - exp(-pow(cam_dist * u_fog_density, 2.0));
    fog_f = clamp(fog_f, 0.0, 0.92);
    vec3 final_col = mix(lit, u_fog_col, fog_f);

    f_color = vec4(max(final_col, vec3(0.0)), u_alpha);
}
"""



SKY_VERTEX_SHADER = """
#version 330
in vec2 in_pos;
out vec2 v_uv;
void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.9999, 1.0);
}
"""

SKY_FRAGMENT_SHADER = """
#version 330
in vec2 v_uv;
uniform vec3 u_cam_fwd;
uniform vec3 u_cam_right;
uniform vec3 u_cam_up;
uniform float u_tan_half_fov;
uniform float u_aspect;
uniform float u_time;
uniform vec3 u_fog_col;
out vec4 f_color;

float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float noise2(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 4; i++) {
        v += a * noise2(p);
        p = p * 2.03 + vec2(17.1, 31.7);
        a *= 0.5;
    }
    return v;
}

void main() {
    vec2 ndc = v_uv * 2.0 - 1.0;
    vec3 rd = normalize(u_cam_fwd + ndc.x * u_aspect * u_tan_half_fov * u_cam_right + ndc.y * u_tan_half_fov * u_cam_up);
    float elev = clamp(rd.y, 0.0, 1.0);

    // Deep starry twilight indigo-plum gradient blending into horizon mist
    vec3 zenith_col = vec3(0.045, 0.028, 0.105);
    vec3 mid_col    = vec3(0.115, 0.065, 0.185);
    vec3 col = mix(u_fog_col, mid_col, smoothstep(-0.02, 0.12, rd.y));
    col = mix(col, zenith_col, smoothstep(0.10, 0.38, rd.y));

    if (rd.y > -0.02) {
        // Spherical sky UVs anchored in 3D world space!
        float az = atan(rd.x, -rd.z);
        vec2 sky_uv = vec2(az / 3.14159265, max(0.0, rd.y));

        // Layer 1 & 2: Crisp twinkling stars right above the forest horizon!
        for (int layer = 0; layer < 2; layer++) {
            float scale = (layer == 0) ? 95.0 : 175.0;
            vec2 gv = fract(sky_uv * scale) - 0.5;
            vec2 id = floor(sky_uv * scale);
            float rnd = hash21(id + float(layer) * 73.1);
            if (rnd > (layer == 0 ? 0.945 : 0.962)) {
                vec2 offs = (vec2(hash21(id + 11.3), hash21(id + 29.7)) - 0.5) * 0.50;
                float d = length(gv - offs);
                float tw = 0.58 + 0.42 * sin(u_time * (2.5 + rnd * 5.0) + rnd * 60.0);
                float star = smoothstep(0.22, 0.02, d) * tw;
                vec3 s_col = mix(vec3(1.0, 0.76, 0.94), vec3(0.90, 0.95, 1.0), hash21(id + 5.1));
                col += s_col * star * smoothstep(0.00, 0.08, rd.y) * (layer == 0 ? 1.45 : 1.00);
            }
        }

        // Periodic shooting star streaking across the visible sky band
        float st_cycle = mod(u_time * 0.25, 1.0);
        if (st_cycle < 0.30) {
            float st_u = st_cycle / 0.30;
            vec2 st_head = vec2(-0.40 + st_u * 0.80, 0.22 - st_u * 0.09);
            vec2 st_dir = normalize(vec2(0.80, -0.09));
            vec2 to_st = sky_uv - st_head;
            float along = dot(to_st, st_dir);
            float perp = abs(to_st.x * (-st_dir.y) + to_st.y * st_dir.x);
            if (along < 0.0 && along > -0.14) {
                float tail = (1.0 + along / 0.14);
                float streak = smoothstep(0.0048, 0.0, perp) * tail * sin(st_u * 3.14159);
                col += vec3(1.0, 0.84, 0.96) * streak * 1.5;
            }
        }

        // Vivid Pink / Rose-Violet Aurora Borealis curtains dancing right above the treetops!
        // Seamless 360-deg periodic coordinates (unit circle + integer harmonics) so there is zero seam at +/-pi!
        vec2 hdir = normalize(vec2(rd.x, -rd.z) + vec2(1e-6, 0.0));
        float c1 = cos(u_time * 0.05), s1 = sin(u_time * 0.05);
        vec2 h_rot1 = vec2(hdir.x * c1 - hdir.y * s1, hdir.x * s1 + hdir.y * c1);
        float c2 = cos(-u_time * 0.04), s2 = sin(-u_time * 0.04);
        vec2 h_rot2 = vec2(hdir.x * c2 - hdir.y * s2, hdir.x * s2 + hdir.y * c2);

        float wave1 = sin(az * 3.0 + u_time * 0.32 + fbm(hdir * 2.2 + vec2(u_time * 0.14, -u_time * 0.09)) * 3.4);
        float curtain1 = exp(-pow((rd.y - (0.11 + 0.055 * wave1)) * 12.5, 2.0));
        float rays1 = 0.52 + 0.48 * fbm(h_rot1 * 12.0 + vec2(0.0, rd.y * 4.0 - u_time * 0.15));

        float wave2 = cos(az * 2.0 - u_time * 0.24 + fbm(hdir * 2.8 + vec2(4.0, u_time * 0.11)) * 3.0);
        float curtain2 = exp(-pow((rd.y - (0.19 + 0.065 * wave2)) * 10.5, 2.0));
        float rays2 = 0.50 + 0.50 * fbm(h_rot2 * 9.5 + vec2(3.0, rd.y * 3.5 + u_time * 0.12));

        vec3 aurora_pink   = vec3(1.00, 0.36, 0.76);
        vec3 aurora_peach  = vec3(1.00, 0.68, 0.88);
        vec3 aurora_violet = vec3(0.72, 0.32, 0.98);
        vec3 au_col1 = mix(aurora_pink, aurora_peach, smoothstep(0.06, 0.20, rd.y));
        vec3 au_col2 = mix(aurora_violet, aurora_pink, smoothstep(0.10, 0.26, rd.y));

        float horizon_fade = smoothstep(0.01, 0.09, rd.y);
        col += au_col1 * curtain1 * rays1 * 0.68 * horizon_fade;
        col += au_col2 * curtain2 * rays2 * 0.52 * horizon_fade;
    }

    f_color = vec4(clamp(col, 0.0, 1.0), 1.0);
}
"""

def main():
    t0 = time.time()
    ctx = moderngl.create_standalone_context()
    print(f"OpenGL Renderer: {ctx.info.get('GL_RENDERER', 'unknown')}", flush=True)
    ctx.enable(moderngl.DEPTH_TEST)
    ctx.enable(moderngl.BLEND)
    ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
    prog = ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=FRAGMENT_SHADER)
    sky_prog = ctx.program(vertex_shader=SKY_VERTEX_SHADER, fragment_shader=SKY_FRAGMENT_SHADER)
    sky_quad_vbo = ctx.buffer(np.array([-1.0, -1.0, 1.0, -1.0, 1.0, 1.0, -1.0, -1.0, 1.0, 1.0, -1.0, 1.0], dtype=np.float32).tobytes())
    sky_vao = ctx.vertex_array(sky_prog, [(sky_quad_vbo, "2f", "in_pos")])

    out_fbo = ctx.simple_framebuffer((W, H))
    bloom_fx = BloomPostProcessor(ctx, W, H)
    fbo = bloom_fx.scene_fbo
    fbo.use()

    mesh_vbos = {}
    def upload_mesh(verts: np.ndarray):
        vbo = ctx.buffer(verts.tobytes())
        vao = ctx.vertex_array(prog, [(vbo, "3f 3f 2f 3f", "in_pos", "in_norm", "in_uv", "in_col")])
        mesh_vbos[id(vao)] = vbo
        return vao
    fur_fx = ShellFurRenderer(ctx, mesh_vbos)
    shadow_map = ShadowMapRenderer(ctx, mesh_vbos, size=2048)
    prev_shadow_casters = []
    cur_fur_ctx = {"t": 0.0, "eye": (0.0, 2.0, 5.0), "fog": (0.19, 0.12, 0.25), "record_shadow": False}

    # Textures
    tex_brick = ctx.texture((64, 64), 3, make_dirty_pink_brick_texture().tobytes())
    tex_brick.filter = (moderngl.LINEAR, moderngl.LINEAR)

    tex_forest = ctx.texture((1024, 1024), 3, make_forest_ground_hires(1024, seed=404).tobytes())
    tex_forest.build_mipmaps()
    tex_forest.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    tex_forest.repeat_x = True
    tex_forest.repeat_y = True
    tex_forest.anisotropy = 16.0

    tex_water = ctx.texture((64, 64), 3, make_pink_water_texture().tobytes())
    tex_water.filter = (moderngl.LINEAR, moderngl.LINEAR)

    tex_shield = ctx.texture((64, 64), 3, make_cherry_shield_texture().transpose(Image.FLIP_TOP_BOTTOM).tobytes())
    tex_shield.filter = (moderngl.LINEAR, moderngl.LINEAR)

    tex_hat = ctx.texture((256, 256), 3, make_crochet_hat_hires(256).tobytes())
    tex_hat.build_mipmaps()
    tex_hat.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    tex_hat.repeat_x = True
    tex_hat.repeat_y = True

    # Disappearing Hallway Geometry (no pillars outside!)
    hall_floor = upload_mesh(make_box(4.4, 0.2, 16.0, (1.0, 0.92, 0.95), (2.2, 8.0)))
    hall_ceil = upload_mesh(make_box(4.4, 0.2, 16.0, (0.75, 0.65, 0.78), (2.2, 8.0)))
    hall_wall_l = upload_mesh(make_box(0.3, 3.6, 16.0, (1.0, 0.95, 0.98), (8.0, 1.8)))
    hall_wall_r = upload_mesh(make_box(0.3, 3.6, 16.0, (1.0, 0.95, 0.98), (8.0, 1.8)))
    arch_top = upload_mesh(make_box(4.8, 0.9, 0.6, (0.85, 0.72, 0.80), (2.4, 0.5)))

    sconce_mesh = upload_mesh(make_box(0.16, 0.45, 0.16, (0.18, 0.14, 0.20)))
    flame_mesh = upload_mesh(make_octa_puff(0.18, (1.0, 0.58, 0.35)))

    # Gnarled Shadow Forest Tree Meshes
    trunk_mesh = upload_mesh(make_spooky_trunk(height=7.6, segs=7))
    root_mesh = upload_mesh(make_lathe([(0.16, 0.0), (0.10, 0.65), (0.03, 1.35)], segs=5, color=(0.21, 0.14, 0.20)))
    branch_mesh = upload_mesh(make_lathe([(0.13, 0.0), (0.09, 1.15), (0.055, 2.35), (0.025, 3.10)], segs=5, color=(0.25, 0.17, 0.24)))
    twig_mesh = upload_mesh(make_lathe([(0.055, 0.0), (0.032, 0.85), (0.012, 1.55)], segs=4, color=(0.28, 0.19, 0.26)))
    tex_leaves = ctx.texture((256, 256), 4, make_leaf_card_texture(256, seed=314).tobytes())
    tex_leaves.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_leaves.repeat_x = False
    tex_leaves.repeat_y = False
    leaf_puff_a = upload_mesh(make_leaf_crown_cluster(1.38, (1.00, 0.90, 0.96), seed=101))
    leaf_puff_b = upload_mesh(make_leaf_crown_cluster(1.18, (1.00, 0.94, 0.98), seed=202))
    leaf_puff_c = upload_mesh(make_leaf_crown_cluster(1.28, (0.96, 0.84, 0.98), seed=303))
    leaf_puff_d = upload_mesh(make_leaf_crown_cluster(1.06, (1.00, 0.92, 0.94), seed=404))
    leaf_puffs_all = [leaf_puff_a, leaf_puff_b, leaf_puff_c, leaf_puff_d]

    # RTX 3070 Ti Oblivion/Skyrim Environment FX: Instanced Wind Grass, Volumetric God Rays, & Carrot-Bulb Roses!
    def _is_in_pond(px_q: float, pz_q: float) -> bool:
        pcx = int(np.floor(px_q / POND_CELL))
        pcz = int(np.floor(pz_q / POND_CELL))
        pond = get_pond_in_cell(pcx, pcz)
        if pond is None:
            return False
        return float(np.hypot(px_q - pond[0], pz_q - pond[1])) < (pond[2] + 0.55)

    grass_field = GrassField(ctx, terrain_h, is_pond_fn=_is_in_pond, seed=777)
    god_rays = GodRaySystem(ctx, terrain_h, seed=909)
    water_fx = WaterRenderer(ctx)
    rose_bulb_meshes = build_rose_bulb_meshes(upload_mesh, make_lathe)
    tex_bulb = ctx.texture((256, 256), 3, make_carrot_bulb_texture(256, seed=505).tobytes())
    tex_bulb.build_mipmaps()
    tex_bulb.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    tex_bulb.repeat_x = True
    tex_bulb.repeat_y = True
    tex_petal = ctx.texture((256, 256), 3, make_rose_petal_texture(256, seed=606).tobytes())
    tex_petal.build_mipmaps()
    tex_petal.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    tex_bot_leaf = ctx.texture((256, 256), 3, make_botanical_leaf_texture(256, seed=707).tobytes())
    tex_bot_leaf.build_mipmaps()
    tex_bot_leaf.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    rose_bulb_meshes["bulb_tex"] = tex_bulb
    rose_bulb_meshes["petal_tex"] = tex_petal
    rose_bulb_meshes["leaf_tex"] = tex_bot_leaf
    tree_vine_meshes = build_tree_vine_meshes(upload_mesh, height=7.6, seed=808)
    rose_bulbs = RoseBulbField(terrain_h, is_pond_fn=_is_in_pond, seed=4242)
    tex_bush_leaves = ctx.texture((64, 64), 3, make_pastel_green_bush_texture().tobytes())
    tex_bush_leaves.filter = (moderngl.NEAREST, moderngl.NEAREST)
    tex_bush_leaves.repeat_x = True
    tex_bush_leaves.repeat_y = True
    bush_puff_a = upload_mesh(make_fluffy_puff(1.12, (0.72, 0.96, 0.82), seed=505))
    bush_puff_b = upload_mesh(make_fluffy_puff(0.98, (0.78, 1.00, 0.86), seed=606))
    bush_puff_c = upload_mesh(make_fluffy_puff(0.88, (0.68, 0.92, 0.80), seed=707))

    # --- 3D Low-Poly ZOMBIE Beard Papa Meshes (Silent Hill Corpse Baker!) ---
    bp_coat = upload_mesh(make_lathe([(0.29, 0.00), (0.33, 0.28), (0.26, 0.56), (0.14, 0.62)], segs=8, color=(0.68, 0.71, 0.66)))
    bp_shorts = upload_mesh(make_lathe([(0.26, -0.14), (0.29, 0.02)], segs=8, color=(0.74, 0.64, 0.18)))
    bp_cravat = upload_mesh(make_box(0.11, 0.24, 0.08, (0.78, 0.66, 0.16)))
    bp_boot = upload_mesh(make_box(0.16, 0.15, 0.24, (0.72, 0.60, 0.16)))
    bp_head = upload_mesh(make_octa_puff(0.24, (0.64, 0.72, 0.58)))
    bp_nose = upload_mesh(make_octa_puff(0.085, (0.58, 0.66, 0.52)))
    bp_beard = upload_mesh(make_fluffy_puff(0.26, (0.74, 0.77, 0.70), seed=808))
    bp_hat = upload_mesh(make_lathe([(0.27, 0.00), (0.26, 0.10), (0.22, 0.20), (0.10, 0.27), (0.01, 0.29)], segs=9, color=(0.86, 0.74, 0.16)))
    bp_pom = upload_mesh(make_octa_puff(0.075, (0.16, 0.16, 0.28)))
    bp_arm = upload_mesh(make_lathe([(0.075, 0.0), (0.068, -0.34)], segs=6, color=(0.66, 0.69, 0.64)))
    bp_hand = upload_mesh(make_octa_puff(0.085, (0.62, 0.70, 0.56)))
    bp_eye = upload_mesh(make_box(0.060, 0.055, 0.035, (0.86, 0.98, 0.34)))
    # Cream puff projectile (golden choux pastry + vanilla cream top!)
    cp_shell = upload_mesh(make_fluffy_puff(0.22, (0.92, 0.72, 0.42), seed=909))
    cp_cream = upload_mesh(make_octa_puff(0.16, (1.00, 0.96, 0.88)))

    # --- 3D Low-Poly Eldritch Pink Layer Cake Meshes (Majora Toilet Hand / DS Cramped Casket vibe!) ---
    cake_tier1 = upload_mesh(make_lathe([(0.78, 0.00), (0.76, 0.44), (0.72, 0.46)], segs=10, color=(0.98, 0.66, 0.82)))
    cake_cream1 = upload_mesh(make_lathe([(0.79, 0.41), (0.79, 0.49), (0.62, 0.49)], segs=10, color=(1.00, 0.90, 0.95)))
    cake_tier2 = upload_mesh(make_lathe([(0.60, 0.48), (0.58, 0.86), (0.55, 0.88)], segs=10, color=(0.94, 0.56, 0.76)))
    cake_cream2 = upload_mesh(make_lathe([(0.61, 0.83), (0.61, 0.91), (0.44, 0.91)], segs=10, color=(1.00, 0.92, 0.96)))
    cake_tier3 = upload_mesh(make_lathe([(0.44, 0.90), (0.42, 1.22), (0.02, 1.24)], segs=10, color=(0.98, 0.72, 0.86)))
    # Desaturated corpse gray-pink eldritch arms & splayed claw hands!
    eldritch_uarm = upload_mesh(make_lathe([(0.062, 0.0), (0.050, 0.34)], segs=6, color=(0.70, 0.58, 0.65)))
    eldritch_farm = upload_mesh(make_lathe([(0.050, 0.0), (0.042, 0.32)], segs=6, color=(0.76, 0.64, 0.71)))
    eldritch_palm = upload_mesh(make_box(0.13, 0.14, 0.045, (0.80, 0.66, 0.73)))
    eldritch_finger = upload_mesh(make_box(0.024, 0.11, 0.024, (0.82, 0.68, 0.75)))

    # Gothic Pastel-Pink Black Knight Armor Mr. Teehee (keeping signature Granny Cherry Crochet Hat!)
    tex_armor = ctx.texture((256, 256), 3, make_filigree_armor_texture(256, seed=909).tobytes())
    tex_armor.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_armor.repeat_x = True
    tex_armor.repeat_y = True
    tex_chain = ctx.texture((256, 256), 3, make_chainmail_hires(256).tobytes())
    tex_chain.build_mipmaps()
    tex_chain.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    tex_chain.repeat_x = True
    tex_chain.repeat_y = True
    tex_wood = ctx.texture((256, 256), 3, make_wood_bark_texture(256, seed=313).tobytes())
    tex_wood.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_wood.repeat_x = True
    tex_wood.repeat_y = True
    tex_burlap = ctx.texture((256, 256), 3, make_burlap_sack_texture(256, seed=414).tobytes())
    tex_burlap.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_burlap.repeat_x = True
    tex_burlap.repeat_y = True
    tex_velvet = ctx.texture((256, 256), 3, make_velvet_fur_texture(256, seed=818).tobytes())
    tex_velvet.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_velvet.repeat_x = True
    tex_velvet.repeat_y = True
    tex_reindeer = ctx.texture((256, 256), 3, make_reindeer_coat_texture(256, seed=626).tobytes())
    tex_reindeer.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_reindeer.repeat_x = True
    tex_reindeer.repeat_y = True
    tex_sword = ctx.texture((256, 256), 3, make_scratched_sword_texture(256, seed=727).tobytes())
    tex_sword.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_sword.repeat_x = True
    tex_sword.repeat_y = True
    tex_surreal_eye = ctx.texture((128, 128), 3, make_surreal_iris_texture(128, seed=828).tobytes())
    tex_surreal_eye.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_plush_eye = ctx.texture((128, 128), 3, make_plush_eye_texture(128, seed=929).tobytes())
    tex_plush_eye.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_moon_rock = ctx.texture((512, 512), 3, make_moon_rock_texture(512, seed=1337).tobytes())
    tex_moon_rock.build_mipmaps()
    tex_moon_rock.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    tex_moon_rock.repeat_x = True
    tex_moon_rock.repeat_y = True
    tex_flesh = ctx.texture((256, 256), 3, make_flesh_tendril_texture(256, seed=666).tobytes())
    tex_flesh.build_mipmaps()
    tex_flesh.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    tex_flesh.repeat_x = True
    tex_flesh.repeat_y = True
    tex_bone = ctx.texture((256, 256), 3, make_bone_texture(256, seed=777).tobytes())
    tex_bone.build_mipmaps()
    tex_bone.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    tex_bone.repeat_x = True
    tex_bone.repeat_y = True

    lower_skirt = upload_mesh(make_lathe([
        (0.185, 0.20), (0.165, 0.32), (0.125, 0.44),
    ], segs=10, color=(1.00, 0.88, 0.95), rx_scale=1.14, rz_scale=0.88, uv_u_repeat=3.0))
    upper_torso = upload_mesh(make_lathe([
        (0.112, 0.43), (0.165, 0.54), (0.250, 0.68), (0.195, 0.80), (0.088, 0.85),
    ], segs=10, color=(1.00, 0.90, 0.96), rx_scale=1.22, rz_scale=0.86, uv_u_repeat=2.0))
    dark_belt = upload_mesh(make_lathe([(0.145, 0.40), (0.145, 0.48)], segs=10, color=(0.76, 0.44, 0.64), rx_scale=1.16, rz_scale=0.92))
    gold_buckle = upload_mesh(make_box(0.095, 0.07, 0.055, (1.00, 0.76, 0.90)))
    # Luminous Pastel-Sakura Gothic Knight Armor pieces (spiked collar, layered pauldrons, V-breastplate, curved swaying tassets & faulds!)
    bk_collar_wing = upload_mesh(make_lathe([(0.072, 0.0), (0.048, 0.16), (0.01, 0.30)], segs=4, color=(0.94, 0.68, 0.84)))
    bk_pauldron_top = upload_mesh(make_lathe([(0.14, -0.05), (0.13, 0.05), (0.075, 0.11), (0.01, 0.13)], segs=6, color=(0.98, 0.76, 0.90)))
    bk_pauldron_mid = upload_mesh(make_lathe([(0.12, -0.11), (0.11, -0.02)], segs=6, color=(1.00, 0.64, 0.84)))
    bk_tasset = upload_mesh(make_lathe([
        (0.088, 0.00), (0.102, -0.11), (0.094, -0.24), (0.064, -0.34), (0.016, -0.39),
    ], segs=8, color=(0.94, 0.70, 0.85), rx_scale=0.45, rz_scale=1.22, uv_u_repeat=1.5))
    bk_fauld = upload_mesh(make_lathe([
        (0.095, 0.00), (0.108, -0.12), (0.098, -0.26), (0.068, -0.37), (0.016, -0.43),
    ], segs=8, color=(0.98, 0.84, 0.92), rx_scale=1.15, rz_scale=0.32, uv_u_repeat=1.5))
    bk_chevron = upload_mesh(make_lathe([(0.12, 0.0), (0.065, -0.16), (0.01, -0.25)], segs=4, color=(1.00, 0.66, 0.86)))
    lantern_frame = upload_mesh(make_box(0.09, 0.15, 0.09, (0.64, 0.40, 0.56)))
    lantern_core = upload_mesh(make_octa_puff(0.050, (1.0, 0.84, 0.48)))
    chest_strap = upload_mesh(make_box(0.07, 0.48, 0.30, (0.72, 0.42, 0.60)))

    skin_head = upload_mesh(make_lathe([
        (0.042, -0.145), (0.105, -0.110), (0.145, -0.020), (0.152, 0.060), (0.120, 0.130), (0.020, 0.155),
    ], segs=10, color=(0.98, 0.84, 0.78), rx_scale=0.92, rz_scale=1.04))
    # Sculpted tapered hair lock segments driven by SpringChain secondary motion (replaces flat hair_back brick!)
    # Soft, wavy silky chestnut-rose-plum hair segments (5 flowing locks with gentle wave taper!)
    hair_seg_top = upload_mesh(make_lathe([(0.044, 0.0), (0.048, -0.055), (0.042, -0.11)], segs=8, color=(0.36, 0.22, 0.30), rx_scale=1.28, rz_scale=0.66))
    hair_seg_mid = upload_mesh(make_lathe([(0.042, 0.0), (0.040, -0.055), (0.032, -0.11)], segs=8, color=(0.42, 0.25, 0.34), rx_scale=1.22, rz_scale=0.62))
    hair_seg_tip = upload_mesh(make_lathe([(0.032, 0.0), (0.022, -0.060), (0.004, -0.115)], segs=8, color=(0.48, 0.30, 0.40), rx_scale=1.12, rz_scale=0.58))
    hair_segs_all = (hair_seg_top, hair_seg_mid, hair_seg_tip)
    link_cap = upload_mesh(make_lathe([
        (0.26, -0.025), (0.195, 0.025), (0.185, 0.13), (0.145, 0.205), (0.01, 0.24)
    ], segs=10, color=(1.0, 0.96, 0.98), uv_u_repeat=4.0))

    # Sculpted 2-bone Gothic Sakura-Pink Armored Arms (Melee/Dark Souls tapered bicep + flared vambrace + gauntlets!)
    upper_arm_mesh = upload_mesh(make_lathe([
        (0.074, 0.00), (0.070, -0.07), (0.058, -0.18), (0.062, -0.27),
    ], segs=8, color=(0.96, 0.74, 0.88), rx_scale=1.04, rz_scale=0.96))
    elbow_joint = upload_mesh(make_lathe([
        (0.012, 0.068), (0.062, 0.025), (0.066, -0.015), (0.012, -0.062),
    ], segs=8, color=(1.00, 0.64, 0.84), rx_scale=0.92, rz_scale=1.18))
    forearm_mesh = upload_mesh(make_lathe([
        (0.068, 0.00), (0.074, -0.05), (0.058, -0.17), (0.048, -0.24), (0.062, -0.28),
    ], segs=8, color=(0.90, 0.64, 0.80), rx_scale=1.05, rz_scale=0.98))
    gauntlet_hand = upload_mesh(make_lathe([
        (0.052, 0.03), (0.068, -0.02), (0.064, -0.075), (0.038, -0.115),
    ], segs=8, color=(0.96, 0.66, 0.84), rx_scale=1.08, rz_scale=1.28))
    # Sculpted 2-bone Gothic Armored Legs (Athletic quad swell + winged knee poleyn + fluted shin greave + sabaton boots!)
    thigh_mesh = upload_mesh(make_lathe([
        (0.094, 0.00), (0.098, -0.12), (0.084, -0.28), (0.068, -0.43),
    ], segs=8, color=(0.98, 0.80, 0.92), rx_scale=0.96, rz_scale=1.10, uv_u_repeat=2.0))
    knee_joint = upload_mesh(make_lathe([
        (0.015, 0.088), (0.076, 0.030), (0.082, -0.015), (0.015, -0.078),
    ], segs=8, color=(1.00, 0.72, 0.88), rx_scale=0.95, rz_scale=1.22, uv_u_repeat=2.0))
    shin_boot_mesh = upload_mesh(make_lathe([
        (0.070, 0.00), (0.086, -0.12), (0.078, -0.24), (0.058, -0.37), (0.070, -0.45),
    ], segs=8, color=(0.94, 0.74, 0.88), rx_scale=0.96, rz_scale=1.08, uv_u_repeat=2.0))
    sabaton_boot = upload_mesh(make_lathe([
        (0.055, -0.06), (0.076, 0.02), (0.072, 0.14), (0.052, 0.22), (0.012, 0.26),
    ], segs=8, color=(0.92, 0.68, 0.84), rx_scale=1.05, rz_scale=0.72, uv_u_repeat=2.0))
    # 3D Gothic winged knee-cop & fluted shin greave crest for Mr. Teehee's legs!
    teehee_knee_cop = upload_mesh(make_lathe([
        (0.008, 0.105), (0.062, 0.048), (0.088, 0.00), (0.068, -0.052), (0.010, -0.095),
    ], segs=6, color=(1.00, 0.86, 0.95), rx_scale=1.28, rz_scale=0.58, uv_u_repeat=2.0))
    teehee_greave_ridge = upload_mesh(make_box(0.036, 0.34, 0.048, (1.00, 0.84, 0.94)))
    # Option 4: Glinting knight eyes + expressive brow peeking out under Mr. Teehee's cherry hat!
    teehee_eye = upload_mesh(make_octa_puff(0.018, (0.98, 0.62, 0.88)))
    teehee_eye_glint = upload_mesh(make_octa_puff(0.008, (1.00, 0.96, 1.00)))
    teehee_brow = upload_mesh(make_box(0.044, 0.010, 0.014, (0.28, 0.14, 0.24)))

    shield_body = upload_mesh(make_box(0.44, 0.52, 0.07, (1.0, 0.96, 0.98)))
    hat_cherry = upload_mesh(make_octa_puff(0.055, (0.94, 0.22, 0.42)))
    hat_stem = upload_mesh(make_box(0.02, 0.10, 0.02, (0.42, 0.78, 0.46)))
    scabbard_mesh = upload_mesh(make_box(0.08, 0.68, 0.06, (0.58, 0.36, 0.52)))
    sword_hilt = upload_mesh(make_box(0.18, 0.12, 0.07, (0.94, 0.78, 0.58)))

    gs_blade = upload_mesh(make_black_knight_greatsword())
    gs_guard = upload_mesh(make_box(0.40, 0.08, 0.10, (0.76, 0.52, 0.68)))
    gs_grip = upload_mesh(make_box(0.06, 0.36, 0.06, (0.64, 0.42, 0.58)))
    gs_pommel = upload_mesh(make_octa_puff(0.065, (0.92, 0.64, 0.82)))

    blood_puff = upload_mesh(make_octa_puff(0.080, (0.68, 0.07, 0.16)))
    roll_dust = upload_mesh(make_octa_puff(0.16, (0.88, 0.74, 0.86)))
    soul_orb_p = upload_mesh(make_octa_puff(0.11, (0.82, 0.58, 0.98)))
    soul_orb_b = upload_mesh(make_octa_puff(0.09, (0.62, 0.84, 1.00)))
    spawn_ring = upload_mesh(make_lathe([(0.95, 0.05), (0.80, 0.22), (0.01, 0.05)], segs=12, color=(0.92, 0.42, 0.78)))

    navi_core = upload_mesh(make_lathe([
        (0.005, -0.095), (0.075, -0.06), (0.098, 0.0), (0.075, 0.06), (0.005, 0.095)
    ], segs=12, color=(1.0, 0.90, 0.97)))
    # Soft radial billboard glow quad (no hard sphere edge!)
    glow_quad = upload_mesh(np.array([
        -0.48, -0.48, 0.0,  0, 0, 1,  0, 0,  1, 1, 1,
         0.48, -0.48, 0.0,  0, 0, 1,  1, 0,  1, 1, 1,
         0.48,  0.48, 0.0,  0, 0, 1,  1, 1,  1, 1, 1,
        -0.48, -0.48, 0.0,  0, 0, 1,  0, 0,  1, 1, 1,
         0.48,  0.48, 0.0,  0, 0, 1,  1, 1,  1, 1, 1,
        -0.48,  0.48, 0.0,  0, 0, 1,  0, 1,  1, 1, 1,
    ], dtype=np.float32))
    navi_wing_top = upload_mesh(make_fairy_wing_mesh(0.27, 0.11, (1.0, 0.88, 0.96)))
    navi_wing_bot = upload_mesh(make_fairy_wing_mesh(0.18, 0.08, (1.0, 0.82, 0.94)))
    heart_drop_mesh = upload_mesh(make_heart_drop_mesh())
    ham_bear_meshes = build_ham_bear_meshes(upload_mesh, make_lathe, make_box, make_octa_puff)
    tex_sherpa = ctx.texture((256, 256), 3, make_sherpa_curl_texture(256, seed=515).tobytes())
    tex_sherpa.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_sherpa.repeat_x = True
    tex_sherpa.repeat_y = True
    ham_bear_meshes["sherpa_tex"] = tex_sherpa
    ham_bear_meshes["surreal_eye_tex"] = tex_surreal_eye
    ham_bear_meshes["flesh_tex"] = tex_flesh
    ham_bear_meshes["bone_tex"] = tex_bone
    mr_minion_meshes = build_mr_minion_meshes(upload_mesh, make_lathe, make_box, make_octa_puff)
    mr_minion_meshes["surreal_eye_tex"] = tex_surreal_eye
    minion_demo_actor = {"state": "CRAB_WALK", "u": 0.0, "hit_bone": None}
    candle_wraith_meshes = build_candle_wraith_meshes(upload_mesh, make_lathe, make_box, make_octa_puff)
    tex_statue_stone = ctx.texture((256, 256), 3, make_statue_stone_texture(256, seed=707).tobytes())
    tex_statue_stone.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_statue_stone.repeat_x = True
    tex_statue_stone.repeat_y = True
    candle_wraith_meshes["stone_tex"] = tex_statue_stone
    candle_wraith_meshes["sherpa_tex"] = tex_sherpa
    candle_wraith_meshes["burlap_tex"] = tex_burlap
    candle_wraith_meshes["wood_tex"] = tex_wood
    candle_wraith_meshes["reindeer_tex"] = tex_reindeer
    candle_wraith_meshes["plush_eye_tex"] = tex_plush_eye
    candle_demo_actor = {"state": "CREEP_WALK", "u": 0.0, "hit_bone": None, "combat_time": 0.0, "frenzied": False}
    mr_mole_meshes = build_mr_mole_meshes(upload_mesh, make_lathe, make_box, make_octa_puff)
    mr_mole_meshes["hb_real"] = ham_bear_meshes
    mr_mole_meshes["velvet_tex"] = tex_velvet
    mr_mole_meshes["sword_tex"] = tex_sword
    mole_demo_actor = {"state": "STRUT_WALK", "u": 0.0, "hit_bone": None, "hp": 360, "max_hp": 360, "phase2": False}
    mr_big_meshes = build_mr_big_meshes(upload_mesh, make_lathe, make_box, make_octa_puff)
    mr_big_meshes["plush_eye_tex"] = tex_plush_eye
    big_demo_actor = {"state": "WAVE_WALK", "u": 0.0, "hit_bone": None}
    # Aspect-ratio scale factor so HUD elements stay crisp & unstretched in 16:9 widescreen / 4K!
    _hud_ax = (4.0 / 3.0) / (W / float(H))
    if MOVESET_DEMO:
        _hw = 0.78 * _hud_ax
        hud_quad = upload_mesh(np.array([
            -_hw, 0.77, 0.0,  0, 0, 1,  0, 1,  1, 1, 1,
             _hw, 0.77, 0.0,  0, 0, 1,  1, 1,  1, 1, 1,
             _hw, 0.96, 0.0,  0, 0, 1,  1, 0,  1, 1, 1,
            -_hw, 0.77, 0.0,  0, 0, 1,  0, 1,  1, 1, 1,
             _hw, 0.96, 0.0,  0, 0, 1,  1, 0,  1, 1, 1,
            -_hw, 0.96, 0.0,  0, 0, 1,  0, 0,  1, 1, 1,
        ], dtype=np.float32))
        tex_hud = ctx.texture((760, 96), 4, make_hud_hearts_image(100.0, 100.0, 100.0, 100.0, demo_label="2H SHOULDER REST").tobytes())
    else:
        _hx1 = -0.96 + 0.54 * _hud_ax
        hud_quad = upload_mesh(np.array([
            -0.96, 0.79, 0.0,  0, 0, 1,  0, 1,  1, 1, 1,
            _hx1,  0.79, 0.0,  0, 0, 1,  1, 1,  1, 1, 1,
            _hx1,  0.95, 0.0,  0, 0, 1,  1, 0,  1, 1, 1,
            -0.96, 0.79, 0.0,  0, 0, 1,  0, 1,  1, 1, 1,
            _hx1,  0.95, 0.0,  0, 0, 1,  1, 0,  1, 1, 1,
            -0.96, 0.95, 0.0,  0, 0, 1,  0, 0,  1, 1, 1,
        ], dtype=np.float32))
        tex_hud = ctx.texture((260, 56), 4, make_hud_hearts_image(100.0, 100.0, 100.0, 100.0).tobytes())
    tex_hud.filter = (moderngl.LINEAR, moderngl.LINEAR)

    # Dedicated Combat VFX meshes: metallic parry/block spark streaks, shockwave rings, & low-profile world enemy health bars!
    def _make_unit_quad(col):
        pts = [(-0.5, -0.5, 0.0), (0.5, -0.5, 0.0), (0.5, 0.5, 0.0), (-0.5, 0.5, 0.0)]
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        v = []
        for idx in (0, 1, 2, 0, 2, 3):
            p = pts[idx]
            u = uvs[idx]
            v.extend([p[0], p[1], p[2], 0.0, 0.0, 1.0, u[0], u[1], col[0], col[1], col[2]])
        return np.array(v, dtype=np.float32)

    hpbar_bg = upload_mesh(_make_unit_quad((0.08, 0.05, 0.11)))
    hpbar_trail = upload_mesh(_make_unit_quad((0.96, 0.78, 0.34)))
    hpbar_fill = upload_mesh(_make_unit_quad((0.88, 0.22, 0.38)))
    spark_mesh = upload_mesh(make_box(0.032, 0.24, 0.032, (1.0, 0.94, 0.56)))
    shockwave_mesh = upload_mesh(make_lathe([
        (0.80, 0.03), (1.00, 0.03), (0.98, 0.00), (0.78, 0.00),
    ], segs=22, color=(1.0, 0.78, 0.94)))
    _bw = 0.62 * _hud_ax
    boss_hud_quad = upload_mesh(np.array([
        -_bw, -0.94, 0.0,  0, 0, 1,  0, 1,  1, 1, 1,
         _bw, -0.94, 0.0,  0, 0, 1,  1, 1,  1, 1, 1,
         _bw, -0.78, 0.0,  0, 0, 1,  1, 0,  1, 1, 1,
        -_bw, -0.94, 0.0,  0, 0, 1,  0, 1,  1, 1, 1,
         _bw, -0.78, 0.0,  0, 0, 1,  1, 0,  1, 1, 1,
        -_bw, -0.78, 0.0,  0, 0, 1,  0, 0,  1, 1, 1,
    ], dtype=np.float32))
    tex_boss_hud = ctx.texture((640, 66), 4, make_boss_hud_image("HAM-BEAR, THE TURKEY MAULER", 260.0, 260.0).tobytes())
    tex_boss_hud.filter = (moderngl.LINEAR, moderngl.LINEAR)
    _ex1 = -0.95 + 0.19 * _hud_ax
    estus_hud_quad = upload_mesh(np.array([
        -0.95, -0.94, 0.0,  0, 0, 1,  0, 1,  1, 1, 1,
        _ex1,  -0.94, 0.0,  0, 0, 1,  1, 1,  1, 1, 1,
        _ex1,  -0.66, 0.0,  0, 0, 1,  1, 0,  1, 1, 1,
        -0.95, -0.94, 0.0,  0, 0, 1,  0, 1,  1, 1, 1,
        _ex1,  -0.66, 0.0,  0, 0, 1,  1, 0,  1, 1, 1,
        -0.95, -0.66, 0.0,  0, 0, 1,  0, 0,  1, 1, 1,
    ], dtype=np.float32))
    tex_estus_hud = ctx.texture((112, 128), 4, make_estus_hotdog_hud_image(5).tobytes())
    tex_estus_hud.filter = (moderngl.LINEAR, moderngl.LINEAR)
    last_estus_hud = -1

    # Zombie Crumbin Meshes (rotting corpse-lavender-gray blob, bruised slate-teal belly, sickly zombie eyes & faded mane!)
    uni_upper_body = upload_mesh(make_lathe([
        (0.50, 0.00), (0.49, 0.18), (0.42, 0.34), (0.26, 0.45), (0.01, 0.49)
    ], segs=10, color=(0.50, 0.55, 0.54), rx_scale=1.02, rz_scale=1.02))
    uni_blue_bottom = upload_mesh(make_lathe([
        (0.01, -0.32), (0.32, -0.28), (0.47, -0.14), (0.50, 0.00)
    ], segs=10, color=(0.36, 0.48, 0.52), rx_scale=1.02, rz_scale=1.02))
    uni_neck = upload_mesh(make_lathe([(0.22, 0.0), (0.19, 0.16)], segs=8, color=(0.48, 0.54, 0.52)))
    uni_head = upload_mesh(make_lathe([
        (0.01, -0.18), (0.23, -0.08), (0.23, 0.10), (0.15, 0.20), (0.01, 0.24)
    ], segs=8, color=(0.54, 0.60, 0.56), rx_scale=1.0, rz_scale=1.04))
    uni_horn = upload_mesh(make_lathe([(0.06, 0.0), (0.01, 0.42)], segs=6, color=(0.76, 0.74, 0.64)))
    uni_leg_blue = upload_mesh(make_box(0.14, 0.46, 0.14, (0.38, 0.48, 0.50)))
    uni_eye_spooky = upload_mesh(make_box(0.065, 0.085, 0.045, (0.86, 0.98, 0.36)))
    rainbow_cols = [
        (0.62, 0.44, 0.50), (0.64, 0.58, 0.44), (0.66, 0.68, 0.48),
        (0.46, 0.64, 0.54), (0.44, 0.54, 0.64), (0.54, 0.46, 0.62),
    ]
    mane_puffs = [upload_mesh(make_octa_puff(0.12, c)) for c in rainbow_cols]


    # --- Build mr_stig (Articulated Large Cactus Tube with Beanie, Cords, & Cute Face!) ---
    stig_seg = upload_mesh(make_lathe([
        (0.24, -0.15), (0.26, 0.0), (0.24, 0.15)
    ], segs=10, color=(0.60, 0.80, 0.54)))
    stig_cap = upload_mesh(make_lathe([
        (0.24, 0.0), (0.20, 0.10), (0.01, 0.15)
    ], segs=10, color=(0.60, 0.80, 0.54)))
    stig_pink_cord = upload_mesh(make_lathe([(0.275, -0.03), (0.275, 0.03)], segs=10, color=(0.96, 0.68, 0.78)))
    stig_grey_cord = upload_mesh(make_lathe([(0.275, -0.03), (0.275, 0.03)], segs=10, color=(0.72, 0.72, 0.74)))
    stig_beanie = upload_mesh(make_lathe([
        (0.29, -0.06), (0.29, 0.08), (0.26, 0.22), (0.16, 0.32), (0.01, 0.35)
    ], segs=10, color=(0.66, 0.54, 0.42)))
    stig_eye = upload_mesh(make_box(0.04, 0.04, 0.03, (0.08, 0.08, 0.10)))
    stig_blush = upload_mesh(make_box(0.045, 0.03, 0.03, (0.98, 0.62, 0.72)))
    stig_mouth = upload_mesh(make_box(0.18, 0.032, 0.03, (0.96, 0.96, 0.96)))

    shadow_mesh = upload_mesh(make_lathe([(0.36, 0.0), (0.01, 0.0)], segs=12, color=(0.05, 0.03, 0.07)))
    z_target_tri = upload_mesh(make_lathe([(0.24, 0.18), (0.01, -0.18)], segs=3, color=(1.0, 0.85, 0.30)))

    def draw(vao, model_mat, tex=None, emissive=0.0, alpha=1.0, is_trail=0, is_glow=0, is_hud=0, glow_col=(0.98, 0.42, 0.78), fur=None, is_ground=0):
        mvp = mat4_identity() if is_hud else (proj @ view @ model_mat)
        prog["u_mvp"].write(mvp.T.tobytes())
        prog["u_model"].write(model_mat.T.tobytes())
        prog["u_emissive"].value = emissive
        prog["u_alpha"].value = alpha
        prog["u_is_trail"].value = is_trail
        prog["u_is_glow"].value = is_glow
        prog["u_is_hud"].value = is_hud
        prog["u_is_ground"].value = is_ground
        prog["u_glow_col"].write(np.array(glow_col, dtype=np.float32).tobytes())
        if tex is not None:
            tex.use(0)
            prog["u_tex"].value = 0
            prog["u_use_tex"].value = 1
        else:
            prog["u_use_tex"].value = 0
        vao.render()
        if cur_fur_ctx["record_shadow"] and not is_hud and not is_trail and not is_glow and alpha > 0.72 and vao is not shadow_mesh:
            prev_shadow_casters.append((vao, model_mat, tex))
        if fur is not None and not is_hud:
            fur_fx.render_shells(
                vao, model_mat, proj @ view, fur,
                t=cur_fur_ctx["t"], cam_pos=cur_fur_ctx["eye"],
                fog_col=cur_fur_ctx["fog"], fog_density=prog["u_fog_density"].value,
                emissive=emissive, alpha=alpha,
            )

    ffmpeg_log_path = str(TMP_DIR / "ffmpeg_shadow_forest.log")
    ffmpeg_log = open(ffmpeg_log_path, "wb")
    vcodec_args = ["-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p"]
    if USE_NVENC:
        _probe = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=160x120:d=0.04", "-c:v", "h264_nvenc", "-f", "null", "-"],
            capture_output=True,
        )
        if _probe.returncode == 0:
            vcodec_args = ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "18", "-pix_fmt", "yuv420p"]
            print("FFmpeg Encoder: h264_nvenc (NVIDIA GPU)", flush=True)
        else:
            print("FFmpeg Encoder: libx264 (CPU)", flush=True)
    else:
        print("FFmpeg Encoder: libx264 (CPU, --no-nvenc)", flush=True)
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-stream_loop", "-1", "-i", WAV_PATH,
        "-vf", "vflip",
        *vcodec_args,
        "-c:a", "aac", "-b:a", "192k", "-shortest", OUT_MP4,
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=ffmpeg_log)
    # Double-buffered OpenGL PBOs + background FFmpeg writer thread so GPU renders frame N+1 while frame N streams!
    _pbos = [ctx.buffer(reserve=W * H * 3), ctx.buffer(reserve=W * H * 3)]
    _frame_q = queue.Queue(maxsize=4)
    def _ffmpeg_writer():
        while True:
            chunk = _frame_q.get()
            if chunk is None:
                _frame_q.task_done()
                break
            proc.stdin.write(chunk)
            _frame_q.task_done()
    _writer_t = threading.Thread(target=_ffmpeg_writer, daemon=True)
    _writer_t.start()

    num_frames = int(FPS * DURATION)
    proj = mat4_perspective(52.0, W / H, 0.15, 160.0)
    # Low-Poly 3D Majora's Mask Mr. Teehee Moon meshes
    lp_moon_body = upload_mesh(make_lowpoly_moon_sphere(1.0, lat_segs=16, lon_segs=24))
    lp_moon_socket = upload_mesh(make_octa_puff(0.25, (0.10, 0.05, 0.14)))
    lp_moon_eye_gold = upload_mesh(make_octa_puff(0.19, (1.00, 0.84, 0.32)))
    lp_moon_eye_iris = upload_mesh(make_octa_puff(0.12, (1.00, 0.28, 0.56)))
    lp_moon_eye_pupil = upload_mesh(make_octa_puff(0.058, (0.06, 0.03, 0.09)))
    lp_moon_eye_glint = upload_mesh(make_octa_puff(0.030, (1.00, 0.98, 1.00)))
    lp_moon_brow = upload_mesh(make_box(0.42, 0.11, 0.14, (0.56, 0.48, 0.62)))
    lp_moon_nose = upload_mesh(make_lathe([(0.16, -0.14), (0.12, 0.04), (0.04, 0.16)], segs=5, color=(0.64, 0.56, 0.70)))
    lp_moon_blush = upload_mesh(make_octa_puff(0.16, (1.00, 0.52, 0.72)))
    lp_moon_mouth_bg = upload_mesh(make_box(0.76, 0.28, 0.12, (0.12, 0.05, 0.14)))
    lp_moon_tooth = upload_mesh(make_box(0.11, 0.11, 0.10, (0.96, 0.92, 0.94)))
    torch_positions = [
        (-2.0, 2.2, -3.5), (2.0, 2.2, -3.5),
        (-2.0, 2.2, -8.0), (2.0, 2.2, -8.0),
        (-2.0, 2.2, -12.5), (2.0, 2.2, -12.5),
    ]

    terrain_chunks = {}
    water_discs = {}

    trail_history = []
    WEAPONS = {
        "black_knight_greatsword": {
            "light_dmg": 1,
            "heavy_dmg": 3,
            "light_poise_dmg": 45.0,
            "heavy_poise_dmg": 120.0,
            "reach": 3.65,
            "poke_reach": 4.35,
            "str_grade": "B",
            "dex_grade": "E",
        },
    }
    equipped_weapon = WEAPONS["black_knight_greatsword"]
    player_stats = stats_from_argv(sys.argv)
    print(f"Mr. Teehee Stats: {player_stats.summary(equipped_weapon)}", flush=True)

    blood_puffs = []
    dust_puffs = []
    soul_bursts = []
    heart_drops = []
    registered_heart_cells = set()
    max_hp = player_stats.max_hp
    player_hp = max_hp
    player_hp_trail = max_hp
    last_hud_hp = int(round(max_hp))
    last_hud_trail = int(round(max_hp))
    max_stamina = player_stats.max_stamina
    player_stamina = max_stamina
    stamina_delay = 0.0
    last_hud_stam = int(round(max_stamina))
    invuln_timer = 0.0
    strafe_sign = 1.0
    strafe_timer = 0.0
    dodge_cd = 0.0
    atk_cd = 0.0
    cam_shake = 0.0
    player_hit_flash = 0.0
    just_dodged_side = False
    just_dodged_back = False
    ai_vel_x, ai_vel_z = 0.0, 0.0
    ai_carry_vx, ai_carry_vz = 0.0, 0.0
    ai_prev_px, ai_prev_pz = 0.0, -18.0
    ai_launch_vel = None
    ai_launch_y = 0.0
    ai_launch_bounces = 0
    ai_grab_pos = None
    parry_flash_timer = 0.0
    guard_recoil = 0.0
    land_squash_timer = 0.0
    hair_chains = [
        SpringChain(num_nodes=5, seg_len=0.095, gravity=-11.0, drag=0.86, constraint_iters=4)
        for _ in range(5)
    ]
    spark_puffs = []
    shockwaves = []
    afterimages = []
    sfx_events = []
    slowmo_timer = 0.0
    cam_zoom_punch = 0.0
    boss_hp_trail = 260.0
    last_boss_hp = 260
    last_boss_tr = 260
    prev_slash_sfx = False
    prev_hb_state = "HAM_WALK"
    hb_slam_sfx_fired = False
    p_slam_sfx_fired = False
    rng = np.random.default_rng(777)

    cam_eye_s = np.array([0.0, 2.0, 1.2], dtype=np.float32)
    cam_tgt_s = np.array([0.0, 1.15, -6.5], dtype=np.float32)
    cam_yaw_s = None
    cam_dist_s = 4.85

    # AI & Spawner State (takes over at t = 10.40s!)
    ai_inited = False
    ai_px, ai_pz = -0.6, -19.2
    ai_yaw = np.arctan2(2.2 - (-0.6), -23.0 - (-19.2))
    ai_state = "VERTICAL_SLASH"
    ai_timer = 0.0
    ai_dur = 0.82
    ai_move_dir = np.array([0.0, 0.0], dtype=np.float32)
    ai_start_pos = np.array([ai_px, ai_pz], dtype=np.float32)
    ai_hit_done = False
    combo_next = None
    move_idx = 0
    scripted_opening = []
    DEMO_MOVES = [
        ("LIGHT_HORIZONTAL", "2H R1 COMBO (3-HIT)"),
        ("HEAVY_SLAM_1",     "2H HEAVY SLAM COMBO"),
        ("HEAVY_VERTICAL",   "2H HEAVY UPPERCUT"),
        ("RUNNING_ATTACK",   "2H RUNNING CLEAVE"),
        ("BACKSTEP_ATTACK",  "2H BACKSTEP CRUSH"),
        ("ROLL_TO_SLASH",    "2H ROLLING POKE"),
        ("DODGE_LEFT",       "SIDE-HOP LEFT"),
        ("DODGE_RIGHT",      "SIDE-HOP RIGHT"),
        ("DODGE_BACK",       "BACK-HOP"),
        ("ROLL",             "FORWARD ROLL"),
    ]
    if DEMO_MOVE:
        _matched = [dm for dm in DEMO_MOVES if dm[0] == DEMO_MOVE]
        DEMO_MOVES = _matched if _matched else [(DEMO_MOVE, DEMO_MOVE.replace("_", " "))]
    demo_idx = 0
    demo_pause = 0.40 if DEMO_MOVE else 0.70
    demo_label = "2H SHOULDER REST"
    last_demo_label = ""  # Pure Pro AI from frame 1 — no blind hardcoded whiffs!
    enemies = []
    stigs = []
    # TODO(generic-enemies): Remove legacy enemy lists/spawners/loops (enemies, stigs, beard_papas, layer_cakes)
    # once migrated to the generic combat_actor.ActorSpec system used by Ham-Bear and all future characters.
    beard_papas = []
    cream_puffs = []
    layer_cakes = []
    next_camp_id = 1
    next_camp_z = -24.5
    camp_waypoints = []

    def spawn_beard_papa(px_ref, pz_ref, force_pos=None, camp_id=0):
        base_x, base_z = force_pos if force_pos is not None else (px_ref, pz_ref - 10.0)
        b_near = find_nearest_bush(base_x, base_z, min_dist=0.0, max_dist=10.0)
        if b_near is not None:
            bx, bz = b_near[0], b_near[1]
        else:
            bx, bz = base_x, base_z
        beard_papas.append({
            "x": float(bx), "z": float(bz),
            "y": terrain_h(bx, bz),
            "yaw": float(np.arctan2(px_ref - bx, pz_ref - bz)),
            "hp": 2,
            "poise": 35.0,
            "max_poise": 35.0,
            "state": "HIDE",
            "camp_id": camp_id,
            "timer": 0.0,
            "dur": 0.6,
            "jump_sx": float(bx), "jump_sz": float(bz),
            "jump_tx": float(bx), "jump_tz": float(bz),
            "throws_done": 0,
            "bush_tx": float(bx), "bush_tz": float(bz),
            "hide_cd": 0.0,
            "punch_hit": False,
            "emissive": 0.0,
            "death_roll": 0.0,
            "flinch_pitch": 0.0,
            "knock_vx": 0.0, "knock_vz": 0.0,
            "head_spin": 0.0,
            "head_pitch": 0.0,
            "hunch_pitch": 0.36,
            "twitch_roll": 0.0,
            "trail_rad": 0.0,
            "punches_done": 0,
            "bush_throw_cd": 1.6,
            "peek_timer": 0.0,
            "heli_trail_a": [],
            "heli_trail_b": [],
        })

    def spawn_layer_cake(px_ref, pz_ref, force_pos=None, start_idle=True, camp_id=0):
        lx, lz = force_pos if force_pos is not None else (px_ref + 2.0, pz_ref - 9.0)
        arm_cfgs = []
        for a_i in range(12):
            ang_a = (2.0 * np.pi * a_i / 12.0) + float(rng.uniform(-0.18, 0.18))
            tier_i = a_i % 3
            rad_a = [0.74, 0.56, 0.40][tier_i]
            y_a = [0.24, 0.68, 1.04][tier_i] + float(rng.uniform(-0.08, 0.08))
            ph_a = float(rng.uniform(0.0, 6.28))
            spd_a = float(rng.uniform(2.8, 5.4))
            arm_cfgs.append((ang_a, rad_a, y_a, ph_a, spd_a))
        layer_cakes.append({
            "x": float(lx), "z": float(lz),
            "y": terrain_h(lx, lz),
            "yaw": float(rng.uniform(-np.pi, np.pi)) if start_idle else float(np.arctan2(px_ref - lx, pz_ref - lz)),
            "hp": 5,
            "poise": 110.0,
            "max_poise": 110.0,
            "state": "IDLE" if start_idle else "STUMBLE",
            "camp_id": camp_id,
            "timer": 0.0,
            "dur": 0.0,
            "rock_x": 0.0, "rock_z": 0.0,
            "err_ang": float(rng.uniform(-np.pi, np.pi)),
            "lunge_vx": 0.0, "lunge_vz": 0.0,
            "slam_hit": False,
            "emissive": 0.0,
            "death_roll": 0.0,
            "knock_vx": 0.0, "knock_vz": 0.0,
            "arms": arm_cfgs,
        })

    def spawn_stig(px_ref, pz_ref, force_pos=None, start_idle=False, camp_id=0):
        if force_pos is not None:
            sx, sz = force_pos
        else:
            ang = float(rng.uniform(-np.pi, np.pi))
            dist = float(rng.uniform(11.0, 13.8))
            sx = px_ref + np.cos(ang) * dist
            sz = pz_ref + np.sin(ang) * dist
        stigs.append({
            "x": float(sx), "z": float(sz),
            "y": terrain_h(sx, sz),
            "yaw": float(rng.uniform(-np.pi, np.pi)) if start_idle else float(np.arctan2(px_ref - sx, pz_ref - sz)),
            "hp": 3,
            "poise": 75.0,
            "max_poise": 75.0,
            "stamina": 100.0,
            "max_stamina": 100.0,
            "state": "IDLE" if start_idle else "SLINKY",
            "camp_id": camp_id,
            "timer": 0.0,
            "dur": 1.15,
            "slinky_flip": 0,
            "slinky_sx": float(sx), "slinky_sz": float(sz),
            "roll_vx": 0.0, "roll_vz": 0.0,
            "spin": 0.0,
            "bend": 0.0,
            "head_bob": 0.0,
            "emissive": 0.0,
            "death_roll": 0.0,
            "trail": [],
        })

    def spawn_crumbin(px_ref, pz_ref, force_pos=None, start_idle=False, camp_id=0):
        if force_pos is not None:
            ex, ez = force_pos
            sp_t = 0.0
        else:
            ang = float(rng.uniform(-np.pi, np.pi))
            dist = float(rng.uniform(9.5, 13.5))
            ex = px_ref + np.cos(ang) * dist
            ez = pz_ref + np.sin(ang) * dist
            sp_t = 0.65
        enemies.append({
            "x": float(ex), "z": float(ez),
            "y": terrain_h(ex, ez) + 0.46,
            "yaw": float(rng.uniform(-np.pi, np.pi)) if start_idle else float(np.arctan2(px_ref - ex, pz_ref - ez)),
            "hp": 2,
            "state": "IDLE" if start_idle else ("SPAWN" if sp_t > 0 else "CHASE"),
            "camp_id": camp_id,
            "timer": 0.0,
            "dur": sp_t,
            "death_roll": 0.0,
            "emissive": 0.0,
            "lunge_vx": 0.0, "lunge_vz": 0.0,
            "knock_vx": 0.0, "knock_vz": 0.0,
            "flinch_pitch": 0.0, "flinch_roll": 0.0,
            "head_pitch": 0.0, "attack_pitch": 0.0,
            "dodge_vx": 0.0, "dodge_vz": 0.0,
            "combo_left": 0,
            "was_triple": False,
            "atk_count": 0,
            "dodge_cd": 1.8,
            "poise": 40.0,
            "max_poise": 40.0,
            "stamina": 100.0,
            "max_stamina": 100.0,
            "trail": [],
        })

    # Varied forest encounter templates: (num_crumbins, num_stigs, num_papas, num_cakes)
    CAMP_TEMPLATES = [
        (1, 0, 1, 1),  # Opening showcase: Beard Papa in bush + Eldritch Pink Layer Cake + Crumbin!
        (1, 1, 1, 0),  # Beard Papa ambush + Crumbin + Stig sniper
        (0, 0, 1, 1),  # Bakery nightmare: Beard Papa + Eldritch Layer Cake
        (2, 1, 0, 1),  # Mixed shadow mob with Layer Cake tank
        (1, 0, 2, 0),  # Double Beard Papa bush ambush
        (2, 1, 1, 0),  # Crumbin pack + Stig + Beard Papa
    ]
    def populate_forest_camps(px_ref, pz_ref):
        nonlocal next_camp_id, next_camp_z
        while next_camp_z > pz_ref - 42.0:
            cx = px_ref + float(rng.uniform(-3.8, 3.8))
            cz = next_camp_z
            n_cr, n_st, n_bp, n_ck = CAMP_TEMPLATES[(next_camp_id - 1) % len(CAMP_TEMPLATES)]
            cid = next_camp_id
            camp_waypoints.append((cx, cz, cid))
            for k in range(n_cr):
                ang = (2.0 * np.pi * k / max(1, n_cr)) + float(rng.uniform(-0.4, 0.4))
                rad = float(rng.uniform(1.8, 3.5)) if (n_cr + n_ck) > 1 else 0.0
                spawn_crumbin(px_ref, pz_ref, force_pos=(cx + np.cos(ang) * rad, cz + np.sin(ang) * rad), start_idle=True, camp_id=cid)
            for k in range(n_st):
                ang = float(rng.uniform(-np.pi, np.pi))
                rad = float(rng.uniform(3.2, 5.4))
                spawn_stig(px_ref, pz_ref, force_pos=(cx + np.cos(ang) * rad, cz + np.sin(ang) * rad - 2.0), start_idle=True, camp_id=cid)
            for k in range(n_bp):
                ang = float(rng.uniform(-np.pi, np.pi))
                rad = float(rng.uniform(2.0, 5.0))
                spawn_beard_papa(px_ref, pz_ref, force_pos=(cx + np.cos(ang) * rad, cz + np.sin(ang) * rad), camp_id=cid)
            for k in range(n_ck):
                ang = float(rng.uniform(-0.9, 0.9))
                rad = float(rng.uniform(1.5, 3.2)) if n_cr > 0 else 0.0
                spawn_layer_cake(px_ref, pz_ref, force_pos=(cx + np.sin(ang) * rad, cz - np.cos(ang) * rad), start_idle=True, camp_id=cid)
            next_camp_id += 1
            next_camp_z -= float(rng.uniform(14.5, 19.5))

    generic_enemies = []
    teehee_hitstop = 0.0
    prev_blade_base = None
    prev_blade_tip = None
    estus_flasks = 0
    level_stages = []
    level_stage_idx = 0
    level_stage_t = 0.0
    duel_cam_yaw = None
    if DEMO_LEVEL:
        player_hp = max_hp
        player_hp_trail = max_hp
        estus_flasks = 9
        tex_hud.write(make_hud_hearts_image(player_hp, max_hp, player_stamina, max_stamina, hp_trail=player_hp_trail).tobytes())
        if DURATION >= 240.0:
            # 5-minute full cinema showcase pacing (~30-45s per encounter + ~80s Boss Mr. Mole finale!)
            level_stages = [
                ("STAGE 1/6: MR. MINION", MR_MINION_SPEC, mr_minion_meshes, 75),
                ("STAGE 2/6: MR. BIG", MR_BIG_SPEC, mr_big_meshes, 100),
                ("STAGE 3/6: GIANT STATUE (BAG & STICK)", CANDLE_SACK_SPEC, candle_wraith_meshes, 105),
                ("STAGE 4/6: GIANT STATUE (FLAIL & WREATH)", CANDLE_WHIP_SPEC, candle_wraith_meshes, 115),
                ("STAGE 5/6: HAM BEAR", HAM_BEAR_SPEC, ham_bear_meshes, 140),
                ("FINAL BOSS: MR. MOLE", MR_MOLE_SPEC, mr_mole_meshes, 310),
            ]
        else:
            level_stages = [
                ("STAGE 1/6: MR. MINION", MR_MINION_SPEC, mr_minion_meshes, 45),
                ("STAGE 2/6: MR. BIG", MR_BIG_SPEC, mr_big_meshes, 55),
                ("STAGE 3/6: GIANT STATUE (BAG & STICK)", CANDLE_SACK_SPEC, candle_wraith_meshes, 55),
                ("STAGE 4/6: GIANT STATUE (FLAIL & WREATH)", CANDLE_WHIP_SPEC, candle_wraith_meshes, 60),
                ("STAGE 5/6: HAM BEAR", HAM_BEAR_SPEC, ham_bear_meshes, 75),
                ("FINAL BOSS: MR. MOLE", MR_MOLE_SPEC, mr_mole_meshes, 160),
            ]
        _ls_name, _ls_spec, _ls_meshes, _ls_hp = level_stages[0]
        _hb0 = spawn_actor(_ls_spec, 0.0, -30.0, 0.0, terrain_h, _ls_meshes)
        _hb0["max_hp"] = _ls_hp
        _hb0["hp"] = _ls_hp
        _hb0["hp_trail"] = float(_ls_hp)
        _hb0["allow_death"] = True
        _hb0["idle_wait"] = True
        generic_enemies.append(_hb0)
        print(f"  [0.0s] {_ls_name} spawned (HP {_ls_hp}) at z=-30.0", flush=True)
    elif DEMO_FIGHT:
        player_hp = max_hp
        player_hp_trail = max_hp
        tex_hud.write(make_hud_hearts_image(player_hp, max_hp, player_stamina, max_stamina, hp_trail=player_hp_trail).tobytes())
        if DEMO_FIGHT_BIG:
            _hb0 = spawn_actor(MR_BIG_SPEC, 0.0, -23.0, 0.0, terrain_h, mr_big_meshes)
        elif DEMO_FIGHT_MOLE:
            _hb0 = spawn_actor(MR_MOLE_SPEC, 0.0, -23.0, 0.0, terrain_h, mr_mole_meshes)
        elif DEMO_FIGHT_WHIP:
            _hb0 = spawn_actor(CANDLE_WHIP_SPEC, 0.0, -23.0, 0.0, terrain_h, candle_wraith_meshes)
        elif DEMO_FIGHT_SACK:
            _hb0 = spawn_actor(CANDLE_SACK_SPEC, 0.0, -23.0, 0.0, terrain_h, candle_wraith_meshes)
        elif DEMO_FIGHT_MINION:
            _hb0 = spawn_actor(MR_MINION_SPEC, 0.0, -23.0, 0.0, terrain_h, mr_minion_meshes)
        else:
            _hb0 = spawn_actor(HAM_BEAR_SPEC, 0.0, -23.0, 0.0, terrain_h, ham_bear_meshes)
        if DURATION >= 60.0:
            if _hb0["spec"].is_boss:
                _hb0["max_hp"] = 520
                _hb0["hp"] = 520
                _hb0["hp_trail"] = 520.0
                boss_hp_trail = 520.0
                last_boss_hp = 520
                last_boss_tr = 520
                tex_boss_hud.write(make_boss_hud_image(_hb0["spec"].display_name or "BOSS", 520.0, 520.0).tobytes())
            estus_flasks = 5
        generic_enemies.append(_hb0)
    elif not MOVESET_DEMO:
        populate_forest_camps(ai_px, ai_pz)

    print(f"Rendering {num_frames} frames ({DURATION:.1f}s)...", flush=True)

    dt_p = 1.0 / FPS
    for i in range(num_frames):
        if i > 0 and i % 300 == 0:
            print(f"  Progress: {i}/{num_frames} frames ({100.0 * i / num_frames:.0f}%, {time.time() - t0:.1f}s elapsed)", flush=True)
        t = (i / FPS) + (7.6 if SKIP_INTRO else 0.0)
        if slowmo_timer > 0.0:
            sim_dt = dt_p * 0.35
            slowmo_timer = max(0.0, slowmo_timer - dt_p)
        else:
            sim_dt = dt_p
        if cam_zoom_punch > 0.0:
            cam_zoom_punch = max(0.0, cam_zoom_punch - dt_p * 1.85)

        rag_pitch = 0.0
        rag_roll = 0.0
        rag_flail = 0.0
        show_player = True
        sword_swing_ang = 0.0
        sword_yaw_ang = 0.0
        sword_roll_ang = 0.0
        sword_thrust_z = 0.0
        torso_lean = 0.0
        torso_twist = 0.0
        pelvis_pitch = 0.0
        pelvis_roll = 0.0
        spin_yaw = 0.0
        waist_x_off = 0.0
        waist_z_off = 0.0
        leg_l_ang = 0.0
        leg_r_ang = 0.0
        leg_l_roll = 0.0
        leg_r_roll = 0.0
        knee_l_ang = 0.22
        knee_r_ang = 0.22
        elbow_r_ang = 0.42
        head_pitch = 0.0
        head_yaw = 0.0
        sh_l_z = 0.0
        sh_r_z = 0.0
        sh_l_y = 0.0
        sh_r_y = 0.0
        wrist_pitch = 0.0
        wrist_roll = 0.0
        left_hand_knee = 0.0
        left_hand_release = 0.0
        foot_lunge = False
        sword_in_hand = False
        sword_on_back = True
        show_slash = False
        is_rolling = False
        ground_slam_dust = False

        if t < 4.6:
            show_player = False
            u_f = t / 4.6
            u_ease = 1.0 - (1.0 - u_f) ** 2.2
            px, py, pz = 0.0, 0.62, -2.0 - u_ease * 13.2
            walk_phase = 0.0
            yaw = np.pi
            navi_pos = (0.35 + np.sin(t * 2.4) * 0.35, 1.45 + np.sin(t * 4.2) * 0.18, pz)
            cam_lock_b = smoothstep(0.65, 1.0, u_f)
            base_eye = np.array([0.0, 2.0, pz + 3.2], dtype=np.float32)
            base_tgt = np.array([0.0, 1.15, pz - 4.5], dtype=np.float32)
            lock_eye = np.array([0.0, 2.25, -11.2], dtype=np.float32)
            lock_tgt = np.array([0.0, 1.10, -16.8], dtype=np.float32)
            des_eye = base_eye * (1.0 - cam_lock_b) + lock_eye * cam_lock_b
            des_tgt = base_tgt * (1.0 - cam_lock_b) + lock_tgt * cam_lock_b
        elif t < 6.6:
            u = (t - 4.6) / 2.0
            pz = -15.2
            px = np.sin(u * 4.0) * 0.22
            yaw = np.pi
            walk_phase = 0.0
            if u < 0.40:
                v_u = u / 0.40
                py = 6.4 * (1.0 - v_u * v_u) + 0.28
                rag_pitch = 1.4 + u * 16.0
                rag_roll = u * 11.0
            elif u < 0.72:
                b1 = (u - 0.40) / 0.32
                py = 0.28 + 4.0 * b1 * (1.0 - b1) * 1.15
                rag_pitch = 1.4 + u * 14.0
                rag_roll = u * 9.0
            else:
                b2 = (u - 0.72) / 0.28
                py = 0.28 + 4.0 * b2 * (1.0 - b2) * 0.42
                rag_pitch = 1.57 * (1.0 - b2) + 1.2 * b2
                rag_roll = 0.35 * (1.0 - b2)
            rag_flail = np.sin(t * 26.0) * 1.35
            navi_pos = (0.55 + np.sin(t * 3.0) * 0.12, 1.55 + np.sin(t * 4.2) * 0.14, -15.2)
            des_eye = np.array([0.0, 2.25, -11.2], dtype=np.float32)
            des_tgt = np.array([0.0, 1.10, -16.8], dtype=np.float32)
        elif t < 7.6:
            su = (t - 6.6) / 1.0
            s_smooth = su * su * (3.0 - 2.0 * su)
            px, pz = 0.0, -15.2
            py = 0.28 + (0.62 - 0.28) * s_smooth
            rag_pitch = 1.2 * (1.0 - s_smooth)
            rag_roll = 0.2 * (1.0 - s_smooth)
            walk_phase = 0.0
            yaw = np.pi
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.55 + np.sin(t * 4.5) * 0.14, pz + 0.15)
            des_eye = np.array([0.0, 2.25, -11.2], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 8.25:
            du = (t - 7.6) / 0.65
            px, py, pz = 0.0, 0.62, -15.2
            walk_phase = 0.0
            yaw = np.pi - 0.25 * du
            if du < 0.30:
                # Stage 1: Hand reaches up to hilt on left shoulder
                sword_on_back = True
                sword_in_hand = False
                rag_flail = -2.65 * (du / 0.30)
            elif du < 0.66:
                # Stage 2: Draws massive sword upward past her ear, swinging it over toward her right shoulder!
                pu1 = (du - 0.30) / 0.36
                sword_on_back = False
                sword_in_hand = True
                sword_swing_ang = -1.95 - pu1 * 0.25
                sword_yaw_ang = 0.22 * (1.0 - pu1) + (-0.18) * pu1
                sword_roll_ang = 0.08 * pu1
                elbow_r_ang = 0.42 + 0.18 * pu1
            else:
                # Stage 3: Drops the heavy blade cleanly onto her right-shoulder rest stance (with subtle shoulder settle!)
                pu2 = (du - 0.66) / 0.34
                hs2 = pu2 * pu2 * (3.0 - 2.0 * pu2)
                settle2 = np.sin(max(0.0, (pu2 - 0.72) / 0.28) * np.pi) * 0.08 if pu2 > 0.72 else 0.0
                sword_on_back = False
                sword_in_hand = True
                sword_swing_ang = -2.20 * (1.0 - hs2) + (-1.68 - settle2) * hs2
                sword_yaw_ang = -0.18
                sword_roll_ang = 0.08 + 0.08 * hs2
                elbow_r_ang = 0.60 + 0.18 * hs2
                torso_twist = -0.14 * hs2
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.55 + np.sin(t * 4.5) * 0.14, pz + 0.15)
            des_eye = np.array([px - 0.8, 2.25, pz + 4.0], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 9.45:
            cu = (t - 8.25) / 1.20
            px = -0.6 * cu
            pz = -15.2 + (-19.2 - (-15.2)) * cu
            py = terrain_h(px, pz) + 0.62
            walk_phase = (t - 8.25) * 7.5
            yaw = np.arctan2(2.2 - px, -23.0 - pz)
            sword_in_hand = True
            sword_on_back = False
            # Hold exact DS1 right-shoulder rest stance seamlessly into APPROACH!
            sword_swing_ang = -1.68 + np.sin(walk_phase) * 0.045
            sword_yaw_ang = -0.18
            sword_roll_ang = 0.16
            elbow_r_ang = 0.78
            torso_twist = -0.14
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, py + 1.05 + np.sin(t * 4.5) * 0.14, pz + 0.15)
            cam_ang = 0.25 + cu * 0.35
            des_eye = np.array([px - np.sin(cam_ang) * 4.2, py + 1.85, pz + np.cos(cam_ang) * 4.2], dtype=np.float32)
            des_tgt = np.array([px, py + 0.65, pz], dtype=np.float32)
        else:
            # --- AUTONOMOUS AI COMBAT LOOP + ENEMY SPAWNER ---
            sword_in_hand = True
            sword_on_back = False
            walk_phase = 0.0

            # Populate standing enemy camps ahead as Mr. Teehee explores the endless forest!
            if not MOVESET_DEMO and not DEMO_FIGHT:
                populate_forest_camps(ai_px, ai_pz)
            aggro_camps = set(e["camp_id"] for e in enemies if e["state"] not in ("IDLE", "DYING", "DEAD"))
            aggro_camps.update(s["camp_id"] for s in stigs if s["state"] not in ("IDLE", "DYING", "DEAD"))
            aggro_camps.update(bp["camp_id"] for bp in beard_papas if bp["state"] not in ("HIDE", "DYING", "DEAD"))
            aggro_camps.update(ck["camp_id"] for ck in layer_cakes if ck["state"] not in ("IDLE", "DYING", "DEAD"))

            # Update Enemies
            new_enemies = []
            for e in enemies:
                e["timer"] += dt_p
                if e["dodge_cd"] > 0.0:
                    e["dodge_cd"] = max(0.0, e["dodge_cd"] - dt_p)
                dx_p, dz_p = ai_px - e["x"], ai_pz - e["z"]
                dist_p = float(np.hypot(dx_p, dz_p)) + 1e-6
                gh = terrain_h(e["x"], e["z"])
                if e["state"] == "IDLE":
                    e["y"] = gh + 0.46 + abs(np.sin(t * 2.1 + e["x"] * 0.9)) * 0.08
                    e["flinch_roll"] = np.sin(t * 1.4 + e["z"]) * 0.06
                    e["head_pitch"] = 0.0
                    e["attack_pitch"] = 0.0
                    e["emissive"] = 0.0
                    if dist_p < 10.5 or (e["camp_id"] in aggro_camps and dist_p < 13.5):
                        e["state"] = "CHASE"
                        e["timer"] = 0.0
                elif e["state"] == "SPAWN":
                    u_sp = min(1.0, e["timer"] / max(0.01, e["dur"]))
                    e["y"] = gh - 0.6 * (1.0 - u_sp) + 0.46 * u_sp
                    e["emissive"] = 0.6 * (1.0 - u_sp)
                    if e["timer"] >= e["dur"]:
                        e["state"] = "CHASE"
                        e["timer"] = 0.0
                elif e["state"] == "CHASE":
                    e["head_pitch"] = 0.0
                    e["attack_pitch"] = 0.0
                    e["yaw"] = float(np.arctan2(dx_p, dz_p))
                    # Clumsy "learning to walk" ramp: starts slow (0.45) & wobbles, accelerates up to 1.95!
                    walk_ramp = min(1.0, (e["timer"] / 1.65) ** 1.4)
                    spd = 0.36 + 1.02 * walk_ramp
                    if dist_p > 1.9:
                        e["x"] += (dx_p / dist_p) * spd * dt_p
                        e["z"] += (dz_p / dist_p) * spd * dt_p
                    wobble_f = 3.2 + 1.4 * walk_ramp
                    e["flinch_roll"] = np.sin(t * wobble_f + e["x"] * 0.7) * (0.18 - 0.08 * walk_ramp)
                    e["y"] = terrain_h(e["x"], e["z"]) + 0.46 + abs(np.sin(t * wobble_f + e["x"])) * (0.28 + 0.24 * walk_ramp)
                    # Regenerate Crumbin stamina while chasing (prevents combo/dodge spam!)
                    e["stamina"] = min(e["max_stamina"], e["stamina"] + 24.0 * dt_p)
                    if ai_state in ("LIGHT_HORIZONTAL", "LIGHT_COMBO_2", "LIGHT_COMBO_3", "HEAVY_SLAM_1", "HEAVY_SLAM_2", "HEAVY_VERTICAL", "HEAVY_HORIZONTAL") and ai_timer < 0.08 and dist_p < 2.95 and e["timer"] > 0.35 and e["dodge_cd"] <= 0.0 and e["stamina"] >= 35.0:
                        e["stamina"] -= 35.0
                        e["state"] = "DODGE"
                        e["timer"] = 0.0
                        e["dur"] = 0.34
                        e["dodge_cd"] = 4.5
                        e["flinch_roll"] = 0.0
                        sgn_d = 1.0 if rng.random() < 0.5 else -1.0
                        e["dodge_vx"] = (-dz_p / dist_p) * sgn_d * 5.0 - (dx_p / dist_p) * 2.0
                        e["dodge_vz"] = (dx_p / dist_p) * sgn_d * 5.0 - (dz_p / dist_p) * 2.0
                    elif dist_p < 4.05 and e["timer"] > 0.70 and e["stamina"] >= 34.0:
                        e["state"] = "WINDUP"
                        e["timer"] = 0.0
                        e["flinch_roll"] = 0.0
                        e["atk_count"] += 1
                        if e["atk_count"] % 2 == 0 and e["stamina"] >= 78.0:
                            e["combo_left"] = 3
                            e["was_triple"] = True
                            e["dur"] = 0.58
                            e["stamina"] -= 78.0
                        else:
                            e["combo_left"] = 1
                            e["was_triple"] = False
                            e["dur"] = 0.50
                            e["stamina"] -= 34.0
                elif e["state"] == "DODGE":
                    du_e = min(1.0, e["timer"] / max(0.01, e["dur"]))
                    e["x"] += e["dodge_vx"] * dt_p * (1.0 - 0.35 * du_e)
                    e["z"] += e["dodge_vz"] * dt_p * (1.0 - 0.35 * du_e)
                    e["y"] = terrain_h(e["x"], e["z"]) + 0.46 + np.sin(du_e * np.pi) * 0.68
                    e["flinch_roll"] = np.sin(du_e * np.pi) * 0.35
                    e["emissive"] = 0.45 * np.sin(du_e * np.pi)
                    if e["timer"] >= e["dur"]:
                        e["state"] = "WINDUP"
                        e["timer"] = 0.0
                        e["dur"] = 0.32
                        e["combo_left"] = 3
                        e["flinch_roll"] = 0.0
                        e["emissive"] = 0.0
                        e["poise"] = e["max_poise"]
                elif e["state"] == "WINDUP":
                    wu = min(1.0, e["timer"] / max(0.01, e["dur"]))
                    e["yaw"] = float(np.arctan2(dx_p, dz_p))
                    e["y"] = gh + 0.46
                    # Rear head & body back like a coiled spring before the explosive lunge!
                    e["head_pitch"] = -0.38 * wu
                    e["attack_pitch"] = -0.22 * wu
                    e["emissive"] = 0.45 + 0.35 * np.sin(t * 36.0)
                    if e["timer"] >= e["dur"]:
                        e["state"] = "LUNGE"
                        e["timer"] = 0.0
                        e["dur"] = 0.16
                        e["combo_left"] = max(0, e["combo_left"] - 1)
                        e["lunge_vx"] = (dx_p / dist_p) * 12.2
                        e["lunge_vz"] = (dz_p / dist_p) * 12.2
                elif e["state"] == "COMBO_PAUSE":
                    # Crisp post-lunge skid & snap-pivot pause (keeps total combo timing ~same, makes burst explosive!)
                    pu_c = min(1.0, e["timer"] / max(0.01, e["dur"]))
                    e["yaw"] = float(np.arctan2(dx_p, dz_p))
                    e["y"] = gh + 0.46
                    e["head_pitch"] = 0.36 * (1.0 - pu_c * 0.5) - 0.20 * pu_c
                    e["attack_pitch"] = 0.18 * (1.0 - pu_c)
                    e["emissive"] = 0.55
                    if e["timer"] >= e["dur"]:
                        e["state"] = "LUNGE"
                        e["timer"] = 0.0
                        e["dur"] = 0.16
                        e["combo_left"] = max(0, e["combo_left"] - 1)
                        e["lunge_vx"] = (dx_p / dist_p) * 12.2
                        e["lunge_vz"] = (dz_p / dist_p) * 12.2
                elif e["state"] == "LUNGE":
                    lu = min(1.0, e["timer"] / e["dur"])
                    # Explosive front-loaded acceleration!
                    burst_f = 1.35 * (1.0 - 0.55 * lu)
                    if dist_p > 1.38:
                        e["x"] += e["lunge_vx"] * dt_p * burst_f
                        e["z"] += e["lunge_vz"] * dt_p * burst_f
                    if dist_p < 1.90 and invuln_timer <= 0.0 and ai_state not in ("DODGE_LEFT", "DODGE_RIGHT", "DODGE_BACK", "ROLL", "FLINCH"):
                        player_hp = max(1, player_hp - 3)
                        invuln_timer = 0.45
                        player_hit_flash = 0.36
                        just_dodged_side = False
                        just_dodged_back = False
                        ai_state = "FLINCH"
                        ai_timer = 0.0
                        ai_dur = 0.34
                        ai_start_pos = np.array([ai_px, ai_pz], dtype=np.float32)
                        kx_p, kz_p = ai_px - e["x"], ai_pz - e["z"]
                        kd_p = float(np.hypot(kx_p, kz_p)) + 1e-6
                        ai_move_dir = np.array([kx_p / kd_p, kz_p / kd_p], dtype=np.float32)
                        for _ in range(5):
                            blood_puffs.append({
                                "pos": np.array([ai_px + float(rng.uniform(-0.2, 0.2)), terrain_h(ai_px, ai_pz) + 0.8, ai_pz + float(rng.uniform(-0.2, 0.2))], dtype=np.float32),
                                "vel": np.array([float(rng.uniform(-1.3, 1.3)), float(rng.uniform(0.7, 1.8)), float(rng.uniform(-1.3, 1.3))], dtype=np.float32),
                                "age": 0.0, "life": 0.40,
                            })
                    # Drop & angle head forward sharply like a charging horn-spear!
                    e["head_pitch"] = 0.54
                    e["attack_pitch"] = 0.28
                    e["y"] = terrain_h(e["x"], e["z"]) + 0.46 + np.sin(lu * np.pi) * 0.40
                    e["emissive"] = 0.38
                    if e["timer"] >= e["dur"]:
                        if e["combo_left"] > 0:
                            e["state"] = "COMBO_PAUSE"
                            e["timer"] = 0.0
                            e["dur"] = 0.22
                        else:
                            e["state"] = "RECOVER"
                            e["timer"] = 0.0
                            e["dur"] = 1.20 if e["was_triple"] else 0.48
                            e["head_pitch"] = 0.0
                            e["attack_pitch"] = 0.0
                            e["emissive"] = 0.0
                elif e["state"] == "RECOVER":
                    e["stamina"] = min(e["max_stamina"], e["stamina"] + 26.0 * dt_p)
                    # Exhausted post-combo recovery window — prime punish time!
                    e["y"] = gh + 0.46
                    e["flinch_pitch"] = 0.22 * np.sin((e["timer"] / max(0.01, e["dur"])) * np.pi)
                    e["emissive"] = 0.0
                    if e["timer"] >= e["dur"]:
                        e["state"] = "CHASE"
                        e["timer"] = 0.0
                        e["flinch_pitch"] = 0.0
                elif e["state"] == "FLINCH":
                    fu = min(1.0, e["timer"] / max(0.01, e["dur"]))
                    damp = (1.0 - fu) ** 1.6
                    e["x"] += e["knock_vx"] * dt_p * damp
                    e["z"] += e["knock_vz"] * dt_p * damp
                    e["y"] = terrain_h(e["x"], e["z"]) + 0.46 + np.sin(fu * np.pi) * 0.18
                    e["head_pitch"] = 0.0
                    e["attack_pitch"] = 0.0
                    e["flinch_pitch"] = -np.sin(fu * np.pi) * 0.58
                    e["flinch_roll"] = np.sin(fu * np.pi) * 0.34
                    e["emissive"] = 0.95 * (1.0 - fu)
                    if e["timer"] >= e["dur"]:
                        e["state"] = "CHASE"
                        e["timer"] = 0.0
                        e["flinch_pitch"] = 0.0
                        e["flinch_roll"] = 0.0
                        e["emissive"] = 0.0
                        e["poise"] = e["max_poise"]
                elif e["state"] == "DYING":
                    du = min(1.0, e["timer"] / 1.55)
                    e["y"] = max(gh + 0.26, gh + 0.46 - du * 0.22)
                    e["death_roll"] = min(1.57, du * 2.5)
                    e["emissive"] = 0.85 if int(t * 24) % 2 == 0 else 0.25
                    if e["timer"] >= 1.55:
                        e["state"] = "DEAD"
                        soul_bursts.append({"x": e["x"], "y": e["y"], "z": e["z"], "t0": t})
                        heart_drops.append({"x": e["x"], "z": e["z"], "t0": t, "respawn_at": 0.0, "respawnable": True})
                if e["state"] != "DEAD":
                    new_enemies.append(e)
            enemies = new_enemies


            # Stigs now spawn naturally in standing forest camps!

            new_stigs = []
            for s in stigs:
                s["timer"] += dt_p
                dx_s, dz_s = ai_px - s["x"], ai_pz - s["z"]
                dist_s = float(np.hypot(dx_s, dz_s)) + 1e-6
                gh_s = terrain_h(s["x"], s["z"])
                if s["state"] == "IDLE":
                    s["y"] = gh_s
                    s["bend"] = np.sin(t * 1.3 + s["x"]) * 0.08
                    s["head_bob"] = 0.0
                    s["emissive"] = 0.0
                    if dist_s < 15.5 or (s["camp_id"] in aggro_camps and dist_s < 18.0):
                        s["yaw"] = float(np.arctan2(ai_px - s["x"], ai_pz - s["z"]))
                        s["timer"] = 0.0
                        if dist_s > 4.2 and s["stamina"] >= 50.0:
                            # Primarily open with the signature 2-bob wind-up CHARGE -> Bonewheel roll!
                            s["stamina"] -= 50.0
                            s["state"] = "CHARGE"
                            s["dur"] = 1.65
                        else:
                            s["state"] = "SLINKY"
                            s["dur"] = 1.05
                            s["slinky_sx"], s["slinky_sz"] = s["x"], s["z"]
                elif s["state"] == "SLINKY":
                    su = min(1.0, s["timer"] / max(0.01, s["dur"]))
                    if su < 0.55:
                        u_a = su / 0.55
                        s["bend"] = np.pi * u_a
                    else:
                        u_b = (su - 0.55) / 0.45
                        s["bend"] = np.pi * (1.0 - u_b)
                    s["x"] = s["slinky_sx"] + np.sin(s["yaw"]) * (1.30 * su)
                    s["z"] = s["slinky_sz"] + np.cos(s["yaw"]) * (1.30 * su)
                    s["y"] = terrain_h(s["x"], s["z"])
                    if s["timer"] >= s["dur"]:
                        s["slinky_flip"] = 1 - s["slinky_flip"]
                        s["slinky_sx"], s["slinky_sz"] = s["x"], s["z"]
                        s["yaw"] = float(np.arctan2(ai_px - s["x"], ai_pz - s["z"]))
                        s["timer"] = 0.0
                        s["bend"] = 0.0
                        s["stamina"] = min(s["max_stamina"], s["stamina"] + 45.0)
                        if 3.8 < dist_s < 18.0 and s["stamina"] >= 50.0:
                            s["stamina"] -= 50.0
                            s["state"] = "CHARGE"
                            s["dur"] = 1.65
                elif s["state"] == "CHARGE":
                    s["yaw"] = float(np.arctan2(dx_s, dz_s))
                    cu = min(1.0, s["timer"] / max(0.01, s["dur"]))
                    s["y"] = gh_s
                    if cu < 0.32:
                        b1 = cu / 0.32
                        s["head_bob"] = np.sin(b1 * np.pi) * 0.95
                        s["bend"] = np.sin(b1 * np.pi) * 0.45
                        s["emissive"] = 0.25 * np.sin(b1 * np.pi)
                    elif cu < 0.64:
                        b2 = (cu - 0.32) / 0.32
                        s["head_bob"] = np.sin(b2 * np.pi) * 1.10
                        s["bend"] = np.sin(b2 * np.pi) * 0.55
                        s["emissive"] = 0.35 * np.sin(b2 * np.pi)
                    else:
                        b3 = (cu - 0.64) / 0.36
                        s["head_bob"] = 0.0
                        s["bend"] = (b3 ** 1.8) * (2.0 * np.pi)
                        s["emissive"] = 0.45 + 0.45 * b3
                    if s["timer"] >= s["dur"]:
                        s["state"] = "ROLL"
                        s["timer"] = 0.0
                        s["dur"] = 1.35
                        s["bend"] = 2.0 * np.pi
                        s["roll_vx"] = (dx_s / dist_s) * 7.8
                        s["roll_vz"] = (dz_s / dist_s) * 7.8
                elif s["state"] == "ROLL":
                    s["x"] += s["roll_vx"] * dt_p
                    s["z"] += s["roll_vz"] * dt_p
                    s["y"] = terrain_h(s["x"], s["z"])
                    s["spin"] += 22.0 * dt_p
                    s["emissive"] = 0.55
                    if dist_s < 1.55 and ai_state not in ("DODGE_LEFT", "DODGE_RIGHT", "DODGE_BACK", "ROLL"):
                        push_x = (s["roll_vx"] / 7.8) * 11.2 * dt_p
                        push_z = (s["roll_vz"] / 7.8) * 11.2 * dt_p
                        ai_px += push_x
                        ai_pz += push_z
                        ai_start_pos[0] += push_x
                        ai_start_pos[1] += push_z
                        if invuln_timer <= 0.0:
                            player_hp = max(1, player_hp - 2)
                            invuln_timer = 0.24
                            player_hit_flash = 0.30
                            just_dodged_side = False
                            just_dodged_back = False
                            ai_state = "FLINCH"
                            ai_timer = 0.0
                            ai_dur = 0.26
                            ai_start_pos = np.array([ai_px, ai_pz], dtype=np.float32)
                            ai_move_dir = np.array([s["roll_vx"] / 9.6, s["roll_vz"] / 9.6], dtype=np.float32)
                            for _ in range(4):
                                blood_puffs.append({
                                    "pos": np.array([ai_px + float(rng.uniform(-0.2, 0.2)), terrain_h(ai_px, ai_pz) + 0.8, ai_pz + float(rng.uniform(-0.2, 0.2))], dtype=np.float32),
                                    "vel": np.array([float(rng.uniform(-1.4, 1.4)), float(rng.uniform(0.8, 2.0)), float(rng.uniform(-1.4, 1.4))], dtype=np.float32),
                                    "age": 0.0, "life": 0.38,
                                })
                    if s["timer"] >= s["dur"]:
                        s["state"] = "UNCOIL"
                        s["timer"] = 0.0
                        s["dur"] = 1.05
                        s["emissive"] = 0.0
                elif s["state"] == "FLINCH":
                    fu_s = min(1.0, s["timer"] / max(0.01, s["dur"]))
                    s["y"] = gh_s
                    s["head_bob"] = -np.sin(fu_s * np.pi) * 0.65
                    s["bend"] = -np.sin(fu_s * np.pi) * 0.30
                    s["emissive"] = 0.95 * (1.0 - fu_s)
                    if s["timer"] >= s["dur"]:
                        s["state"] = "SLINKY"
                        s["timer"] = 0.0
                        s["dur"] = 1.15
                        s["head_bob"] = 0.0
                        s["bend"] = 0.0
                        s["poise"] = s["max_poise"]
                        s["slinky_sx"], s["slinky_sz"] = s["x"], s["z"]
                elif s["state"] == "UNCOIL":
                    s["stamina"] = min(s["max_stamina"], s["stamina"] + 24.0 * dt_p)
                    uu = min(1.0, s["timer"] / max(0.01, s["dur"]))
                    s["bend"] = 2.0 * np.pi * (1.0 - uu)
                    s["y"] = gh_s
                    if s["timer"] >= s["dur"]:
                        s["state"] = "SLINKY"
                        s["timer"] = 0.0
                        s["dur"] = 1.15
                        s["slinky_sx"], s["slinky_sz"] = s["x"], s["z"]
                        s["yaw"] = float(np.arctan2(ai_px - s["x"], ai_pz - s["z"]))
                elif s["state"] == "DYING":
                    du = min(1.0, s["timer"] / 1.45)
                    s["y"] = gh_s
                    s["death_roll"] = min(1.57, du * 2.4)
                    s["emissive"] = 0.85 if int(t * 24) % 2 == 0 else 0.25
                    if s["timer"] >= 1.45:
                        s["state"] = "DEAD"
                        soul_bursts.append({"x": s["x"], "y": s["y"] + 0.8, "z": s["z"], "t0": t})
                        heart_drops.append({"x": s["x"], "z": s["z"], "t0": t, "respawn_at": 0.0, "respawnable": True})
                if s["state"] != "DEAD":
                    new_stigs.append(s)
            stigs = new_stigs

            # --- Update Zombie Beard Papas (Bush Peek & Throw -> Explosive Hop Out -> Silent Hill Stutter -> Punch -> Scuttle Back -> 2nd Punch -> Telegraphed Helicopter Retreat + Double Cream Puff!) ---
            def throw_cream_puff(bp, spread=0.0, dist_b=6.0, dx_b=0.0, dz_b=1.0):
                tx_cp = ai_px + (-dz_b / dist_b) * spread * dist_b
                tz_cp = ai_pz + (dx_b / dist_b) * spread * dist_b
                flight_t = float(np.clip(dist_b / 8.6, 0.52, 1.35))
                start_y = bp["y"] + 0.78
                end_y = terrain_h(tx_cp, tz_cp) + 0.65
                grav_cp = 11.5
                vy0 = (end_y - start_y + 0.5 * grav_cp * flight_t * flight_t) / flight_t
                cream_puffs.append({
                    "x": float(bp["x"]), "y": float(start_y), "z": float(bp["z"]),
                    "vx": float((tx_cp - bp["x"]) / flight_t),
                    "vy": float(vy0),
                    "vz": float((tz_cp - bp["z"]) / flight_t),
                    "age": 0.0, "life": flight_t + 0.35,
                })

            new_papas = []
            for bp in beard_papas:
                bp["timer"] += dt_p
                if bp["hide_cd"] > 0.0:
                    bp["hide_cd"] = max(0.0, bp["hide_cd"] - dt_p)
                if bp["bush_throw_cd"] > 0.0:
                    bp["bush_throw_cd"] = max(0.0, bp["bush_throw_cd"] - dt_p)
                dx_b, dz_b = ai_px - bp["x"], ai_pz - bp["z"]
                dist_b = float(np.hypot(dx_b, dz_b)) + 1e-6
                gh_b = terrain_h(bp["x"], bp["z"])

                if bp["state"] == "HIDE":
                    # Stays hidden in the bush: occasionally pops head up for a moment, goes back down, and throws a cream puff from inside the bush!
                    bp["yaw"] = float(np.arctan2(dx_b, dz_b))
                    bp["head_spin"] *= 0.80
                    bp["head_pitch"] *= 0.80
                    bp["hunch_pitch"] = 0.22
                    bp["twitch_roll"] = np.sin(t * 2.5 + bp["x"]) * 0.08
                    bp["trail_rad"] = 0.0
                    bp["emissive"] = 0.0
                    bp["peek_timer"] = (bp["peek_timer"] + dt_p) % 3.2
                    # Pop head up between 0.0..0.85s, duck back down 0.85..3.2s
                    if bp["peek_timer"] < 0.85:
                        pu_pk = np.sin((bp["peek_timer"] / 0.85) * np.pi)
                        bp["y"] = gh_b - 0.16 + pu_pk * 0.34
                    else:
                        bp["y"] = gh_b - 0.20 + np.sin(t * 2.4 + bp["x"]) * 0.03
                        # Right after ducking back down, lob a cream puff from inside the bush!
                        if bp["hide_cd"] <= 0.0 and bp["bush_throw_cd"] <= 0.0 and 4.5 <= dist_b <= 13.5:
                            throw_cream_puff(bp, spread=0.0, dist_b=dist_b, dx_b=dx_b, dz_b=dz_b)
                            bp["bush_throw_cd"] = 2.8
                    # If the player gets close enough (< 5.2u), EXPLOSIVELY HOP OUT of the bush!
                    if bp["hide_cd"] <= 0.0 and dist_b < 5.2:
                        bp["state"] = "EXPLOSIVE_HOP"
                        bp["timer"] = 0.0
                        bp["dur"] = 0.56
                        bp["punches_done"] = 0
                        bp["jump_sx"], bp["jump_sz"] = bp["x"], bp["z"]
                        # Hop slightly toward/beside player (not too high!)
                        bp["jump_tx"] = bp["x"] + (dx_b / dist_b) * 1.35
                        bp["jump_tz"] = bp["z"] + (dz_b / dist_b) * 1.35

                elif bp["state"] == "EXPLOSIVE_HOP":
                    # Explosive low-to-medium hop out of the bush with all limbs splayed outward!
                    hu = min(1.0, bp["timer"] / max(0.01, bp["dur"]))
                    bp["yaw"] = float(np.arctan2(dx_b, dz_b))
                    bp["x"] = bp["jump_sx"] + (bp["jump_tx"] - bp["jump_sx"]) * hu
                    bp["z"] = bp["jump_sz"] + (bp["jump_tz"] - bp["jump_sz"]) * hu
                    bp["y"] = terrain_h(bp["x"], bp["z"]) + 0.16 + 4.0 * hu * (1.0 - hu) * 1.55
                    bp["hunch_pitch"] = 0.15
                    bp["twitch_roll"] = np.sin(hu * np.pi * 3.0) * 0.20
                    bp["emissive"] = 0.32 * np.sin(hu * np.pi)
                    if bp["timer"] >= bp["dur"]:
                        bp["state"] = "ZOMBIE_SHAMBLE"
                        bp["timer"] = 0.0
                        bp["dur"] = 3.2
                        bp["emissive"] = 0.0

                elif bp["state"] == "ZOMBIE_SHAMBLE":
                    # Silent Hill stuttering zombie movement: sudden jerky bursts + twitchy freezes + hunched posture!
                    bp["yaw"] = float(np.arctan2(dx_b, dz_b))
                    stutter_wave = np.sin(t * 7.5 + bp["x"] * 2.1) + 0.6 * np.sin(t * 17.0)
                    is_burst = (stutter_wave > 0.15)
                    spd_z = 2.85 if is_burst else 0.25
                    # Erratic sideways jerk during Silent Hill stutter
                    jerk_s = np.sin(t * 14.0 + bp["z"]) * 0.35 if is_burst else 0.0
                    bp["x"] += ((dx_b / dist_b) * spd_z + (-dz_b / dist_b) * jerk_s) * dt_p
                    bp["z"] += ((dz_b / dist_b) * spd_z + (dx_b / dist_b) * jerk_s) * dt_p
                    bp["y"] = terrain_h(bp["x"], bp["z"]) + 0.16 + (abs(np.sin(t * 12.0)) * 0.10 if is_burst else 0.0)
                    bp["hunch_pitch"] = 0.42 + (0.12 if is_burst else 0.0)
                    bp["twitch_roll"] = (np.sin(t * 23.0) * 0.24 if is_burst else np.sin(t * 38.0) * 0.14)
                    bp["head_spin"] *= 0.80
                    bp["head_pitch"] = 0.15
                    bp["emissive"] = 0.0
                    if dist_b < 2.30:
                        bp["state"] = "PUNCH"
                        bp["timer"] = 0.0
                        bp["dur"] = 0.58
                        bp["punch_hit"] = False
                    elif bp["timer"] >= bp["dur"]:
                        # If unable to close in, telegraph Helicopter Retreat!
                        bp["state"] = "HELI_WINDUP"
                        bp["timer"] = 0.0
                        bp["dur"] = 0.95

                elif bp["state"] == "PUNCH":
                    pu = min(1.0, bp["timer"] / max(0.01, bp["dur"]))
                    bp["yaw"] = float(np.arctan2(dx_b, dz_b))
                    bp["y"] = gh_b + 0.16
                    bp["hunch_pitch"] = 0.45
                    bp["twitch_roll"] = np.sin(t * 28.0) * 0.12
                    if 0.38 <= pu <= 0.72:
                        bp["emissive"] = 0.58
                        if dist_b > 1.35:
                            bp["x"] += (dx_b / dist_b) * 3.8 * dt_p
                            bp["z"] += (dz_b / dist_b) * 3.8 * dt_p
                        if not bp["punch_hit"] and dist_b < 2.05 and invuln_timer <= 0.0 and ai_state not in ("DODGE_LEFT", "DODGE_RIGHT", "DODGE_BACK", "ROLL", "FLINCH"):
                            bp["punch_hit"] = True
                            player_hp = max(1, player_hp - 2)
                            invuln_timer = 0.45
                            player_hit_flash = 0.34
                            ai_state = "FLINCH"
                            ai_timer = 0.0
                            ai_dur = 0.32
                            ai_start_pos = np.array([ai_px, ai_pz], dtype=np.float32)
                            ai_move_dir = np.array([-dx_b / dist_b, -dz_b / dist_b], dtype=np.float32)
                    else:
                        bp["emissive"] = 0.24 if pu < 0.38 else 0.0
                    if bp["timer"] >= bp["dur"]:
                        bp["emissive"] = 0.0
                        bp["punches_done"] += 1
                        if bp["punches_done"] == 1:
                            # After 1st punch, scuttle backwards a little before going in for 2nd punch!
                            bp["state"] = "SCUTTLE_BACK"
                            bp["timer"] = 0.0
                            bp["dur"] = 0.76
                        else:
                            # Survived 2nd punch -> telegraph violent Helicopter Head-Spin Retreat!
                            bp["state"] = "HELI_WINDUP"
                            bp["timer"] = 0.0
                            bp["dur"] = 0.95

                elif bp["state"] == "SCUTTLE_BACK":
                    # Creepy rapid backwards zombie scuttle away from player!
                    bp["yaw"] = float(np.arctan2(dx_b, dz_b))
                    bp["x"] -= (dx_b / dist_b) * 3.10 * dt_p
                    bp["z"] -= (dz_b / dist_b) * 3.10 * dt_p
                    bp["y"] = terrain_h(bp["x"], bp["z"]) + 0.14 + abs(np.sin(t * 16.0)) * 0.12
                    bp["hunch_pitch"] = 0.48
                    bp["twitch_roll"] = np.sin(t * 24.0) * 0.26
                    bp["emissive"] = 0.0
                    if bp["timer"] >= bp["dur"]:
                        # Go back in for the 2nd single punch!
                        bp["state"] = "ZOMBIE_SHAMBLE"
                        bp["timer"] = 0.0
                        bp["dur"] = 2.6

                elif bp["state"] == "HELI_WINDUP":
                    # Telegraph: head slowly tilts upward and accelerates spin with growing air-vortex action trails!
                    wu_h = min(1.0, bp["timer"] / max(0.01, bp["dur"]))
                    bp["yaw"] = float(np.arctan2(dx_b, dz_b))
                    bp["y"] = gh_b + 0.16
                    bp["hunch_pitch"] = 0.36 * (1.0 - wu_h)
                    bp["head_pitch"] = -0.88 * (wu_h ** 1.2)  # Head points progressively upward!
                    bp["twitch_roll"] = np.sin(t * (12.0 + 30.0 * wu_h)) * 0.10 * wu_h
                    spin_spd = 3.0 + 42.0 * (wu_h ** 2.1)
                    bp["head_spin"] += dt_p * spin_spd
                    bp["trail_rad"] = 0.32 + 0.82 * wu_h
                    bp["emissive"] = 0.15 + 0.35 * wu_h
                    if bp["timer"] >= bp["dur"]:
                        # Pick a cherry bush behind/away from Mr. Teehee to helicopter-retreat into!
                        nb = find_nearest_bush(bp["x"], bp["z"], avoid_pos=(ai_px, ai_pz), min_dist=2.5, max_dist=14.0)
                        bp["jump_sx"], bp["jump_sz"] = bp["x"], bp["z"]
                        if nb is not None:
                            bp["jump_tx"], bp["jump_tz"] = nb[0], nb[1]
                        else:
                            bp["jump_tx"] = bp["x"] - (dx_b / dist_b) * 6.5
                            bp["jump_tz"] = bp["z"] - (dz_b / dist_b) * 6.5
                        bp["state"] = "HELI_RETREAT"
                        bp["timer"] = 0.0
                        bp["dur"] = 1.38
                        bp["throws_done"] = 0

                elif bp["state"] == "HELI_RETREAT":
                    # Explosive helicopter retreat arc back into a bush, throwing TWO cream puffs as he jumps back!
                    ru_h = min(1.0, bp["timer"] / max(0.01, bp["dur"]))
                    bp["yaw"] = float(np.arctan2(dx_b, dz_b))
                    bp["x"] = bp["jump_sx"] + (bp["jump_tx"] - bp["jump_sx"]) * ru_h
                    bp["z"] = bp["jump_sz"] + (bp["jump_tz"] - bp["jump_sz"]) * ru_h
                    bp["y"] = terrain_h(bp["x"], bp["z"]) + 0.16 + 4.0 * ru_h * (1.0 - ru_h) * 3.65
                    bp["hunch_pitch"] = 0.05
                    bp["head_pitch"] = -0.88 * (1.0 - 0.5 * ru_h)
                    bp["head_spin"] += dt_p * 44.0
                    bp["trail_rad"] = 1.15 * (1.0 - 0.25 * ru_h)
                    bp["emissive"] = 0.36 * np.sin(ru_h * np.pi)
                    if (bp["throws_done"] == 0 and ru_h >= 0.22) or (bp["throws_done"] == 1 and ru_h >= 0.46):
                        bp["throws_done"] += 1
                        throw_cream_puff(bp, spread=(-0.15 if bp["throws_done"] == 1 else 0.15), dist_b=dist_b, dx_b=dx_b, dz_b=dz_b)
                    if bp["timer"] >= bp["dur"]:
                        bp["state"] = "HIDE"
                        bp["timer"] = 0.0
                        bp["hide_cd"] = 2.6
                        bp["bush_throw_cd"] = 1.8
                        bp["peek_timer"] = 0.0
                        bp["punches_done"] = 0
                        bp["trail_rad"] = 0.0
                        bp["emissive"] = 0.0

                elif bp["state"] == "FLINCH":
                    fu = min(1.0, bp["timer"] / max(0.01, bp["dur"]))
                    damp = (1.0 - fu) ** 1.6
                    bp["x"] += bp["knock_vx"] * dt_p * damp
                    bp["z"] += bp["knock_vz"] * dt_p * damp
                    bp["y"] = terrain_h(bp["x"], bp["z"]) + 0.16 + np.sin(fu * np.pi) * 0.20
                    bp["flinch_pitch"] = -np.sin(fu * np.pi) * 0.55
                    bp["head_spin"] *= 0.75
                    bp["trail_rad"] = 0.0
                    bp["emissive"] = 0.90 * (1.0 - fu)
                    if bp["timer"] >= bp["dur"]:
                        bp["flinch_pitch"] = 0.0
                        bp["emissive"] = 0.0
                        bp["poise"] = bp["max_poise"]
                        if bp["punches_done"] >= 2:
                            bp["state"] = "HELI_WINDUP"
                            bp["timer"] = 0.0
                            bp["dur"] = 0.95
                        else:
                            bp["state"] = "ZOMBIE_SHAMBLE"
                            bp["timer"] = 0.0
                            bp["dur"] = 2.6

                elif bp["state"] == "DYING":
                    du = min(1.0, bp["timer"] / 1.35)
                    bp["y"] = gh_b + 0.16
                    bp["death_roll"] = min(1.57, du * 2.5)
                    bp["trail_rad"] = 0.0
                    bp["emissive"] = 0.85 if int(t * 24) % 2 == 0 else 0.25
                    if bp["timer"] >= 1.35:
                        bp["state"] = "DEAD"
                        soul_bursts.append({"x": bp["x"], "y": bp["y"] + 0.6, "z": bp["z"], "t0": t})
                        heart_drops.append({"x": bp["x"], "z": bp["z"], "t0": t, "respawn_at": 0.0, "respawnable": True})
                if bp["state"] != "DEAD":
                    new_papas.append(bp)
            beard_papas = new_papas

            # --- Update Flying Cream Puff Projectiles ---
            new_cps = []
            for cp in cream_puffs:
                cp["age"] += dt_p
                cp["vy"] -= 11.5 * dt_p
                cp["x"] += cp["vx"] * dt_p
                cp["y"] += cp["vy"] * dt_p
                cp["z"] += cp["vz"] * dt_p
                gh_cp = terrain_h(cp["x"], cp["z"])
                d_pl = float(np.hypot(cp["x"] - ai_px, cp["z"] - ai_pz))
                hit_pl = (d_pl < 1.05 and abs(cp["y"] - (terrain_h(ai_px, ai_pz) + 0.75)) < 1.05)
                if hit_pl and invuln_timer <= 0.0 and ai_state not in ("DODGE_LEFT", "DODGE_RIGHT", "DODGE_BACK", "ROLL", "FLINCH"):
                    player_hp = max(1, player_hp - 2)
                    invuln_timer = 0.45
                    player_hit_flash = 0.34
                    ai_state = "FLINCH"
                    ai_timer = 0.0
                    ai_dur = 0.30
                    ai_start_pos = np.array([ai_px, ai_pz], dtype=np.float32)
                    cvl = float(np.hypot(cp["vx"], cp["vz"])) + 1e-6
                    ai_move_dir = np.array([cp["vx"] / cvl, cp["vz"] / cvl], dtype=np.float32)
                    for _ in range(5):
                        dust_puffs.append({
                            "pos": np.array([cp["x"], cp["y"], cp["z"]], dtype=np.float32),
                            "vel": np.array([float(rng.uniform(-1.8, 1.8)), float(rng.uniform(0.8, 2.2)), float(rng.uniform(-1.8, 1.8))], dtype=np.float32),
                            "age": 0.0, "life": 0.48,
                        })
                elif cp["y"] <= gh_cp + 0.14 or cp["age"] >= cp["life"]:
                    for _ in range(4):
                        dust_puffs.append({
                            "pos": np.array([cp["x"], gh_cp + 0.16, cp["z"]], dtype=np.float32),
                            "vel": np.array([float(rng.uniform(-1.4, 1.4)), float(rng.uniform(0.6, 1.8)), float(rng.uniform(-1.4, 1.4))], dtype=np.float32),
                            "age": 0.0, "life": 0.45,
                        })
                else:
                    new_cps.append(cp)
            cream_puffs = new_cps

            # --- Update Eldritch Pink Layer Cakes (Slow Erratic Wiggling/Rocking + Heavy Claw Slam!) ---
            new_cakes = []
            for ck in layer_cakes:
                ck["timer"] += dt_p
                dx_c, dz_c = ai_px - ck["x"], ai_pz - ck["z"]
                dist_c = float(np.hypot(dx_c, dz_c)) + 1e-6
                gh_c = terrain_h(ck["x"], ck["z"])
                if ck["state"] == "IDLE":
                    ck["y"] = gh_c
                    ck["rock_x"] = np.sin(t * 2.2 + ck["x"]) * 0.06
                    ck["rock_z"] = np.cos(t * 1.9 + ck["z"]) * 0.06
                    ck["emissive"] = 0.0
                    if dist_c < 12.5 or (ck["camp_id"] in aggro_camps and dist_c < 15.0):
                        ck["state"] = "STUMBLE"
                        ck["timer"] = 0.0
                elif ck["state"] == "STUMBLE":
                    des_y_c = float(np.arctan2(dx_c, dz_c))
                    wob_ang = np.sin(t * 2.3 + ck["x"] * 0.6) * 0.55 + np.cos(t * 3.9 + ck["z"] * 0.8) * 0.32
                    move_ang = des_y_c + wob_ang
                    ck["yaw"] += ((des_y_c - ck["yaw"] + np.pi) % (2.0 * np.pi) - np.pi) * 0.08
                    spd_c = 0.72 + 0.42 * abs(np.sin(t * 2.7 + ck["x"]))
                    if dist_c > 2.05:
                        ck["x"] += np.sin(move_ang) * spd_c * dt_p
                        ck["z"] += np.cos(move_ang) * spd_c * dt_p
                    ck["y"] = terrain_h(ck["x"], ck["z"]) + abs(np.sin(t * 4.2 + ck["x"])) * 0.09
                    ck["rock_x"] = np.sin(t * 4.4 + ck["x"]) * 0.24 + np.cos(t * 7.1) * 0.10
                    ck["rock_z"] = np.cos(t * 3.8 + ck["z"]) * 0.26 + np.sin(t * 6.5) * 0.11
                    ck["emissive"] = 0.0
                    if dist_c < 2.95 and ck["timer"] > 1.15:
                        ck["state"] = "WINDUP"
                        ck["timer"] = 0.0
                        ck["dur"] = 0.72
                elif ck["state"] == "WINDUP":
                    wu_c = min(1.0, ck["timer"] / max(0.01, ck["dur"]))
                    ck["yaw"] = float(np.arctan2(dx_c, dz_c))
                    ck["y"] = gh_c
                    ck["rock_x"] = -0.38 * wu_c + np.sin(t * 32.0) * 0.08
                    ck["rock_z"] = np.cos(t * 28.0) * 0.12
                    ck["emissive"] = 0.35 + 0.30 * np.sin(t * 30.0)
                    if ck["timer"] >= ck["dur"]:
                        ck["state"] = "SLAM_GRAB"
                        ck["timer"] = 0.0
                        ck["dur"] = 0.30
                        ck["slam_hit"] = False
                        ck["lunge_vx"] = (dx_c / dist_c) * 6.8
                        ck["lunge_vz"] = (dz_c / dist_c) * 6.8
                elif ck["state"] == "SLAM_GRAB":
                    su_c = min(1.0, ck["timer"] / max(0.01, ck["dur"]))
                    if dist_c > 1.45:
                        ck["x"] += ck["lunge_vx"] * dt_p * (1.0 - 0.5 * su_c)
                        ck["z"] += ck["lunge_vz"] * dt_p * (1.0 - 0.5 * su_c)
                    ck["y"] = terrain_h(ck["x"], ck["z"]) + np.sin(su_c * np.pi) * 0.22
                    ck["rock_x"] = 0.48 * np.sin(su_c * np.pi)
                    ck["rock_z"] = np.sin(t * 26.0) * 0.18
                    ck["emissive"] = 0.55
                    if not ck["slam_hit"] and dist_c < 2.35 and invuln_timer <= 0.0 and ai_state not in ("DODGE_LEFT", "DODGE_RIGHT", "DODGE_BACK", "ROLL", "FLINCH"):
                        ck["slam_hit"] = True
                        player_hp = max(1, player_hp - 4)
                        invuln_timer = 0.55
                        player_hit_flash = 0.42
                        cam_shake = max(cam_shake, 0.28)
                        ai_state = "FLINCH"
                        ai_timer = 0.0
                        ai_dur = 0.40
                        ai_start_pos = np.array([ai_px, ai_pz], dtype=np.float32)
                        ai_move_dir = np.array([-dx_c / dist_c, -dz_c / dist_c], dtype=np.float32)
                        for _ in range(7):
                            blood_puffs.append({
                                "pos": np.array([ai_px, terrain_h(ai_px, ai_pz) + 0.85, ai_pz], dtype=np.float32),
                                "vel": np.array([float(rng.uniform(-1.6, 1.6)), float(rng.uniform(0.8, 2.2)), float(rng.uniform(-1.6, 1.6))], dtype=np.float32),
                                "age": 0.0, "life": 0.46,
                            })
                    if ck["timer"] >= ck["dur"]:
                        ck["state"] = "RECOVER"
                        ck["timer"] = 0.0
                        ck["dur"] = 1.25
                        ck["emissive"] = 0.0
                elif ck["state"] == "RECOVER":
                    ru_c = min(1.0, ck["timer"] / max(0.01, ck["dur"]))
                    ck["y"] = gh_c
                    ck["rock_x"] = 0.26 * (1.0 - ru_c) * np.cos(t * 6.0)
                    ck["rock_z"] = 0.22 * (1.0 - ru_c) * np.sin(t * 5.0)
                    ck["emissive"] = 0.0
                    if ck["timer"] >= ck["dur"]:
                        ck["state"] = "STUMBLE"
                        ck["timer"] = 0.0
                elif ck["state"] == "FLINCH":
                    fu = min(1.0, ck["timer"] / max(0.01, ck["dur"]))
                    damp = (1.0 - fu) ** 1.6
                    ck["x"] += ck["knock_vx"] * dt_p * damp
                    ck["z"] += ck["knock_vz"] * dt_p * damp
                    ck["y"] = terrain_h(ck["x"], ck["z"])
                    ck["rock_x"] = -np.sin(fu * np.pi) * 0.45
                    ck["rock_z"] = np.sin(fu * np.pi) * 0.35
                    ck["emissive"] = 0.85 * (1.0 - fu)
                    if ck["timer"] >= ck["dur"]:
                        ck["state"] = "STUMBLE"
                        ck["timer"] = 0.0
                        ck["poise"] = ck["max_poise"]
                        ck["emissive"] = 0.0
                elif ck["state"] == "DYING":
                    du = min(1.0, ck["timer"] / 1.65)
                    ck["y"] = gh_c
                    ck["death_roll"] = min(1.57, du * 2.2)
                    ck["emissive"] = 0.85 if int(t * 24) % 2 == 0 else 0.25
                    if ck["timer"] >= 1.65:
                        ck["state"] = "DEAD"
                        soul_bursts.append({"x": ck["x"], "y": ck["y"] + 0.9, "z": ck["z"], "t0": t})
                        heart_drops.append({"x": ck["x"], "z": ck["z"], "t0": t, "respawn_at": 0.0, "respawnable": True})
                if ck["state"] != "DEAD":
                    new_cakes.append(ck)
            layer_cakes = new_cakes

            # --- Generic Articulated Enemy / Boss FSM (Ham-Bear & all future characters!) ---
            _player_is_attacking = ai_state in (
                "LIGHT_HORIZONTAL", "LIGHT_COMBO_2", "LIGHT_COMBO_3",
                "HEAVY_SLAM_1", "HEAVY_SLAM_2", "HEAVY_VERTICAL", "HEAVY_HORIZONTAL",
                "BACKSTEP_ATTACK", "ROLL_TO_SLASH", "RUNNING_ATTACK",
            )
            for ge in generic_enemies:
                if ge.get("dying", False):
                    ge["death_t"] = ge.get("death_t", 0.0) + dt_p
                    continue
                if ge.get("idle_wait", False):
                    _d_iw = float(np.hypot(ai_px - ge["x"], ai_pz - ge["z"]))
                    if _d_iw > 11.5:
                        # Eerie standing patrol wait in the misty clearing until Mr. Teehee approaches!
                        ge["yaw"] = float(np.arctan2(ai_px - ge["x"], ai_pz - ge["z"]))
                        ge["pose"], _py_iw, _, _ = ge["spec"].eval_pose(ge["spec"].walk_state, 0.0, t * 1.4, t)
                        ge["y"] = terrain_h(ge["x"], ge["z"]) + _py_iw * ge["spec"].rig.height_scale
                        continue
                    ge["idle_wait"] = False
                step_actor_fsm(ge, ai_px, ai_pz, sim_dt, t, terrain_h, rng, target_attacking=_player_is_attacking)
                _hb_st = ge["state"]
                if _hb_st != prev_hb_state:
                    hb_slam_sfx_fired = False
                    if _hb_st == "SLINKY_KICK":
                        sfx_events.append(("slinky_stretch", i / FPS + 0.28))
                    prev_hb_state = _hb_st
                if _hb_st == "TURKEY_HOOK_3" and ge["u"] >= 0.50 and not hb_slam_sfx_fired:
                    hb_slam_sfx_fired = True
                    sfx_events.append(("slam", i / FPS))
                    _sx_h = ge["x"] + float(np.sin(ge["yaw"])) * 1.15
                    _sz_h = ge["z"] + float(np.cos(ge["yaw"])) * 1.15
                    shockwaves.append({
                        "pos": np.array([_sx_h, terrain_h(_sx_h, _sz_h) + 0.06, _sz_h], dtype=np.float32),
                        "age": 0.0, "life": 0.42, "max_r": 2.9, "col": (1.0, 0.55, 0.78),
                    })
                if _hb_st in ("HAM_DASH", "SLINKY_KICK") and (i % 2 == 0) and ge["pose"] is not None:
                    _gj = eval_skeleton(ge["pose"], ge["spec"].rig, ge["x"], ge["y"], ge["z"], ge["yaw"], terrain_h_fn=terrain_h)
                    afterimages.append({
                        "kind": "bear", "joints": _gj, "pose": ge["pose"], "t": t,
                        "age": 0.0, "life": 0.24,
                    })
                    if len(afterimages) > 10:
                        afterimages.pop(0)

            # TODO(generic-enemies): Remove legacy enemy pools (living, aggro_stigs, aggro_papas, aggro_cakes) once migrated.
            living = [e for e in enemies if e["state"] in ("SPAWN", "CHASE", "DODGE", "WINDUP", "COMBO_PAUSE", "LUNGE", "RECOVER", "FLINCH")]
            aggro_stigs = [s for s in stigs if s["state"] in ("SLINKY", "CHARGE", "ROLL", "RECOVER", "FLINCH")]
            aggro_papas = [bp for bp in beard_papas if bp["state"] in ("EXPLOSIVE_HOP", "ZOMBIE_SHAMBLE", "PUNCH", "SCUTTLE_BACK", "HELI_WINDUP", "HELI_RETREAT", "FLINCH")]
            aggro_cakes = [ck for ck in layer_cakes if ck["state"] in ("STUMBLE", "WINDUP", "SLAM_GRAB", "RECOVER", "FLINCH")]
            combat_pool = living + aggro_stigs + aggro_papas + aggro_cakes + [ge for ge in generic_enemies if not ge.get("dying", False)]
            target_e = min(combat_pool, key=lambda e: np.hypot(e["x"] - ai_px, e["z"] - ai_pz)) if combat_pool else None

            STAMINA_COSTS = {
                "DODGE_LEFT": 24.0, "DODGE_RIGHT": 24.0, "DODGE_BACK": 24.0, "ROLL": 28.0,
                "LIGHT_HORIZONTAL": 24.0, "LIGHT_COMBO_2": 22.0, "LIGHT_COMBO_3": 24.0,
                "HEAVY_SLAM_1": 38.0, "HEAVY_SLAM_2": 36.0, "BACKSTEP_ATTACK": 28.0,
                "HEAVY_VERTICAL": 46.0, "HEAVY_HORIZONTAL": 46.0, "ROLL_TO_SLASH": 40.0, "RUNNING_ATTACK": 34.0,
            }
            ALL_ATTACK_STATES = (
                "LIGHT_HORIZONTAL", "LIGHT_COMBO_2", "LIGHT_COMBO_3",
                "HEAVY_SLAM_1", "HEAVY_SLAM_2", "HEAVY_VERTICAL", "HEAVY_HORIZONTAL",
                "BACKSTEP_ATTACK", "ROLL_TO_SLASH", "RUNNING_ATTACK",
            )
            HEAVY_ATTACK_STATES = ("HEAVY_VERTICAL", "HEAVY_HORIZONTAL", "HEAVY_SLAM_1", "HEAVY_SLAM_2", "ROLL_TO_SLASH")

            def start_ai_move(m_name):
                nonlocal ai_state, ai_timer, ai_dur, ai_start_pos, ai_move_dir, ai_yaw, ai_hit_done, combo_next, player_stamina, stamina_delay, ai_carry_vx, ai_carry_vz, guard_recoil
                cost = STAMINA_COSTS.get(m_name, 0.0)
                player_stamina = max(0.0, player_stamina - cost)
                if cost > 0.0:
                    stamina_delay = 0.45
                # Melee-style Momentum Carryover: preserve horizontal velocity into attacks & 2H guard!
                if m_name in ALL_ATTACK_STATES or m_name == "GUARD":
                    ai_carry_vx = float(np.clip(ai_vel_x * 0.68, -3.4, 3.4))
                    ai_carry_vz = float(np.clip(ai_vel_z * 0.68, -3.4, 3.4))
                else:
                    ai_carry_vx, ai_carry_vz = 0.0, 0.0
                ai_state = m_name
                ai_timer = 0.0
                ai_hit_done = False
                combo_next = None
                guard_recoil = 0.0
                ai_start_pos = np.array([ai_px, ai_pz], dtype=np.float32)
                if target_e is not None:
                    ai_yaw = float(np.arctan2(target_e["x"] - ai_px, target_e["z"] - ai_pz))
                fx, fz = np.sin(ai_yaw), np.cos(ai_yaw)
                lx, lz = -fz, fx
                rx, rz = fz, -fx
                if m_name == "LIGHT_HORIZONTAL":
                    ai_dur = 1.28  # Primary R1-1: Wide Diagonal-Downward Ring (Right -> Left)
                    ai_move_dir = np.array([fx, fz], dtype=np.float32)
                elif m_name == "LIGHT_COMBO_2":
                    ai_dur = 1.22  # Primary R1-2: Reverse Wide Diagonal Ring off dirt (Left -> Right)
                    ai_move_dir = np.array([fx, fz], dtype=np.float32)
                elif m_name == "LIGHT_COMBO_3":
                    ai_dur = 1.32  # Primary R1-3: Finisher Wide Diagonal Ring (Right -> Left)
                    ai_move_dir = np.array([fx, fz], dtype=np.float32)
                elif m_name == "HEAVY_SLAM_1":
                    ai_dur = 1.38  # Heavy Vertical Slam off shoulder -> Deep Rounded Forward Lunge!
                    ai_move_dir = np.array([fx, fz], dtype=np.float32)
                elif m_name == "HEAVY_SLAM_2":
                    ai_dur = 1.54  # Optional Heavy Combo 2: Continuous Overlapping-Action DS2 Spring!
                    ai_move_dir = np.array([fx, fz], dtype=np.float32)
                elif m_name in ("HEAVY_VERTICAL", "HEAVY_HORIZONTAL"):
                    ai_dur = 2.45  # Legendary DS1 BKGS 360-Spin -> Flat Dirt-Drag -> Wide Uppercut Launcher!
                    ai_move_dir = np.array([fx, fz], dtype=np.float32)
                elif m_name == "BACKSTEP_ATTACK":
                    ai_dur = 1.68  # Authentic DS1 Split-Stride Backstep -> Held-Lunge Ground-Crush Slam!
                    ai_move_dir = np.array([fx, fz], dtype=np.float32)
                elif m_name == "RUNNING_ATTACK":
                    ai_dur = 1.68  # DS2 2H Sprinting Accelerating Drop-Spin Anchor -> Explosive 360 Whip-Around Cleave!
                    ai_move_dir = np.array([fx, fz], dtype=np.float32)
                elif m_name == "DODGE_LEFT":
                    ai_dur = 0.56
                    ai_move_dir = np.array([lx, lz], dtype=np.float32)
                elif m_name == "DODGE_RIGHT":
                    ai_dur = 0.56
                    ai_move_dir = np.array([rx, rz], dtype=np.float32)
                elif m_name == "DODGE_BACK":
                    ai_dur = 0.58
                    ai_move_dir = np.array([-fx, -fz], dtype=np.float32)
                elif m_name == "ROLL":
                    ai_dur = 0.62
                    ai_move_dir = np.array([fx, fz], dtype=np.float32)
                elif m_name == "ROLL_TO_SLASH":
                    ai_dur = 1.62  # DS2 2H Rolling Side-Bend Lean-Back Anchor -> Explosive Dead-Horizontal Lance Poke!
                    ai_move_dir = np.array([fx, fz], dtype=np.float32)
                elif m_name == "GUARD":
                    ai_dur = 0.58  # Dark Souls 2H Greatsword diagonal block (first 0.16s = just-guard parry!)
                    ai_move_dir = np.array([-fx, -fz], dtype=np.float32)
                elif m_name == "GUARD_BREAK":
                    ai_dur = 0.85  # Staggered wide open when stamina drains to 0 on a block!
                    ai_move_dir = np.array([-fx, -fz], dtype=np.float32)

            def _heval(u, keys):
                """C1 cubic-Hermite keyframe evaluator: keys = [(t, val, slope), ...] with monotonic t."""
                if u <= keys[0][0]:
                    return keys[0][1]
                if u >= keys[-1][0]:
                    return keys[-1][1]
                for ki in range(len(keys) - 1):
                    t0, v0, m0 = keys[ki]
                    t1, v1, m1 = keys[ki + 1]
                    if u <= t1:
                        h = t1 - t0
                        s = (u - t0) / h
                        s2 = s * s
                        s3 = s2 * s
                        return (2.0*s3 - 3.0*s2 + 1.0)*v0 + (s3 - 2.0*s2 + s)*h*m0 + (-2.0*s3 + 3.0*s2)*v1 + (s3 - s2)*h*m1
                return keys[-1][1]

            def should_chain_combo(next_m):
                """Return True at combo branch point if player/AI opts to press attack again instead of recovering to shoulder."""
                if MOVESET_DEMO:
                    return True
                if target_e is None or target_e["state"] in ("DYING", "DEAD"):
                    return False
                d_t = float(np.hypot(target_e["x"] - ai_px, target_e["z"] - ai_pz))
                need_st = STAMINA_COSTS.get(next_m, 24.0)
                return (d_t <= 3.65 and player_stamina >= need_st and not any_imminent and (not mob_pressure or rng.random() < 0.45))

            if not ai_inited:
                ai_inited = True
                ai_state = "APPROACH"
                ai_timer = 0.0

            if invuln_timer > 0.0:
                invuln_timer = max(0.0, invuln_timer - dt_p)
            if dodge_cd > 0.0:
                dodge_cd = max(0.0, dodge_cd - dt_p)
            if atk_cd > 0.0:
                atk_cd = max(0.0, atk_cd - dt_p)
            if cam_shake > 0.0:
                cam_shake = max(0.0, cam_shake - dt_p * 3.5)
            if stamina_delay > 0.0:
                stamina_delay = max(0.0, stamina_delay - dt_p)
            elif ai_state in ("APPROACH", "DISENGAGE"):
                player_stamina = min(max_stamina, player_stamina + player_stats.stamina_regen * dt_p)
            if player_hit_flash > 0.0:
                player_hit_flash = max(0.0, player_hit_flash - dt_p)
            strafe_timer += dt_p
            if strafe_timer > 2.2:
                strafe_timer = 0.0
                strafe_sign = -strafe_sign

            # Pick up nearby heart drops; despawn uncollected hearts after 8.5s so they don't litter the woods!
            HEART_LIFETIME = 8.5
            kept_hearts = []
            for hd in heart_drops:
                if np.hypot(hd["x"] - ai_px, hd["z"] - ai_pz) < 1.20:
                    player_hp = min(max_hp, player_hp + 2)
                elif t - hd["t0"] < HEART_LIFETIME:
                    kept_hearts.append(hd)
            heart_drops = kept_hearts

            if teehee_hitstop > 0.0:
                teehee_hitstop = max(0.0, teehee_hitstop - dt_p)
            else:
                ai_timer += sim_dt

            # --- Multi-Enemy Personal-Space Repulsion Steering (prevents walking into any bystander) ---
            all_hostiles = combat_pool
            def compute_repulsion(px, pz, radius=3.1):
                rx, rz = 0.0, 0.0
                for h in all_hostiles:
                    dx_h, dz_h = px - h["x"], pz - h["z"]
                    dh = float(np.hypot(dx_h, dz_h)) + 1e-6
                    if dh < radius:
                        w = ((radius - dh) / radius) ** 1.6
                        if dh < 2.2:
                            w *= 2.2
                        rx += (dx_h / dh) * w
                        rz += (dz_h / dh) * w
                return rx, rz

            # --- Situational Crowd & Danger Assessment ---
            nearby_mob = [h for h in all_hostiles if np.hypot(h["x"] - ai_px, h["z"] - ai_pz) < 6.2]
            active_stigs = [s for s in stigs if s["state"] in ("CHARGE", "ROLL", "SLINKY") and np.hypot(s["x"] - ai_px, s["z"] - ai_pz) < 9.5]
            mob_pressure = (len(nearby_mob) >= 2) or (len(active_stigs) > 0)

            def is_safe_to_commit(cand):
                # Never commit to a slow greatsword swing if a Stig is rolling/charging nearby
                for s in stigs:
                    if s is not cand and s["state"] in ("CHARGE", "ROLL") and np.hypot(s["x"] - ai_px, s["z"] - ai_pz) < 7.2:
                        return False
                # Check if any OTHER non-recovering enemy is close enough to punish our swing
                for h in all_hostiles:
                    if h is cand:
                        continue
                    if h["state"] in ("RECOVER", "FLINCH", "DYING", "DEAD"):
                        continue
                    d_me = float(np.hypot(h["x"] - ai_px, h["z"] - ai_pz))
                    d_cand = float(np.hypot(h["x"] - cand["x"], h["z"] - cand["z"]))
                    if d_me < 3.45 or d_cand < 2.85:
                        return False
                return True

            # Prefer targeting a vulnerable (RECOVER / FLINCH) enemy if one is in striking range & safe!
            if living:
                vuln_cands = [
                    e for e in living
                    if e["state"] in ("RECOVER", "FLINCH")
                    and np.hypot(e["x"] - ai_px, e["z"] - ai_pz) < 4.5
                    and is_safe_to_commit(e)
                ]
                if vuln_cands:
                    target_e = min(vuln_cands, key=lambda e: np.hypot(e["x"] - ai_px, e["z"] - ai_pz))

            if ai_state in ("APPROACH", "DISENGAGE"):
                active_hearts = [h for h in heart_drops if t >= h.get("respawn_at", 0.0)]
                nearest_hd = min(active_hearts, key=lambda h: np.hypot(h["x"] - ai_px, h["z"] - ai_pz)) if active_hearts else None
                heart_range = 24.0 if player_hp <= 6 else 10.5
                seeking_heart = (nearest_hd is not None and player_hp <= max_hp - 1 and np.hypot(nearest_hd["x"] - ai_px, nearest_hd["z"] - ai_pz) < heart_range)
                if target_e is not None:
                    dx_e, dz_e = target_e["x"] - ai_px, target_e["z"] - ai_pz
                    dist_e = float(np.hypot(dx_e, dz_e)) + 1e-6
                    ai_yaw = float(np.arctan2(dx_e, dz_e))

                    # 1) Precision Threat Evaluation (Walk out of the way first; only dodge when walking won't clear it!)
                    urgent_threats = []
                    for e in living:
                        de_t = float(np.hypot(e["x"] - ai_px, e["z"] - ai_pz))
                        if (e["state"] == "LUNGE" and de_t < 2.85) or (e["state"] == "WINDUP" and e["timer"] > 0.26 and de_t < 2.95):
                            urgent_threats.append(e)
                    for s in stigs:
                        ds_t = float(np.hypot(s["x"] - ai_px, s["z"] - ai_pz))
                        if s["state"] == "ROLL" and ds_t < 4.00:
                            rv_l = float(np.hypot(s["roll_vx"], s["roll_vz"])) + 1e-6
                            dot_toward = ((ai_px - s["x"]) * s["roll_vx"] + (ai_pz - s["z"]) * s["roll_vz"]) / (ds_t * rv_l + 1e-6)
                            if dot_toward > 0.55:
                                urgent_threats.append(s)
                    for ck in aggro_cakes:
                        dc_t = float(np.hypot(ck["x"] - ai_px, ck["z"] - ai_pz))
                        if (ck["state"] == "SLAM_GRAB" and dc_t < 3.10) or (ck["state"] == "WINDUP" and ck["timer"] > 0.42 and dc_t < 3.05):
                            urgent_threats.append(ck)
                    for bp in aggro_papas:
                        db_t = float(np.hypot(bp["x"] - ai_px, bp["z"] - ai_pz))
                        if bp["state"] == "PUNCH" and bp["timer"] > 0.16 and db_t < 2.65:
                            urgent_threats.append(bp)
                    # Generic Combat Intent threat check (works for Ham-Bear & ANY future character automatically!)
                    for ge in combat_pool:
                        if "phase" in ge:
                            dg_t = float(np.hypot(ge["x"] - ai_px, ge["z"] - ai_pz))
                            if ge["phase"] in ("ACTIVE", "WINDUP") and ge.get("time_to_hit", 9.9) <= 0.26 and dg_t < ge.get("threat_range", 3.4):
                                urgent_threats.append(ge)
                    for cp in cream_puffs:
                        dcp = float(np.hypot(cp["x"] - ai_px, cp["z"] - ai_pz))
                        if dcp < 2.50 and cp["y"] < terrain_h(ai_px, ai_pz) + 2.4:
                            urgent_threats.append(cp)

                    early_threats = [
                        e for e in living
                        if e["state"] in ("WINDUP", "COMBO_PAUSE", "LUNGE") and np.hypot(e["x"] - ai_px, e["z"] - ai_pz) < 4.7
                    ] + [
                        s for s in stigs
                        if s["state"] in ("CHARGE", "ROLL") and np.hypot(s["x"] - ai_px, s["z"] - ai_pz) < 6.8
                    ] + [
                        ge for ge in combat_pool
                        if "phase" in ge and ge["phase"] in ("WINDUP", "ACTIVE")
                        and np.hypot(ge["x"] - ai_px, ge["z"] - ai_pz) < ge.get("threat_range", 3.4) + 1.1
                    ]
                    any_imminent = len(early_threats) > 0
                    close_enemies = [e for e in living if np.hypot(e["x"] - ai_px, e["z"] - ai_pz) < 2.5]
                    recovering_stamina = (player_stamina < 42.0)
                    safe_commit = is_safe_to_commit(target_e)
                    rep_x, rep_z = compute_repulsion(ai_px, ai_pz, radius=3.2)

                    if urgent_threats and dodge_cd <= 0.0 and player_stamina >= 12.0:
                        te = min(urgent_threats, key=lambda x: np.hypot(x["x"] - ai_px, x["z"] - ai_pz))
                        d_te = float(np.hypot(te["x"] - ai_px, te["z"] - ai_pz))
                        te_unblockable = bool(te.get("is_unblockable", False))
                        te_tth = float(te.get("time_to_hit", 9.9))
                        dodge_cd = 0.36
                        # Mix in Dark Souls 2H Greatsword GUARD / Just-Guard Parry — never block unblockable grabs, and time GUARD within the 0.16s parry window!
                        if (not te_unblockable) and te in generic_enemies and ((te_tth <= 0.15 and rng.random() < 0.52) or player_stamina < 24.0):
                            just_dodged_side = False
                            just_dodged_back = False
                            start_ai_move("GUARD")
                        elif (not te_unblockable) and player_stamina < 24.0:
                            start_ai_move("GUARD")
                        elif te in stigs:
                            rvx, rvz = te.get("roll_vx", dx_e), te.get("roll_vz", dz_e)
                            r_len = float(np.hypot(rvx, rvz)) + 1e-6
                            perp_l = (-rvz / r_len, rvx / r_len)
                            fx_t, fz_t = np.sin(ai_yaw), np.cos(ai_yaw)
                            lx_t, lz_t = -fz_t, fx_t
                            d_move = "DODGE_LEFT" if (perp_l[0] * lx_t + perp_l[1] * lz_t) >= 0 else "DODGE_RIGHT"
                            just_dodged_side = True
                            start_ai_move(d_move)
                        elif len(close_enemies) >= 2 or d_te < 1.90:
                            just_dodged_side = False
                            just_dodged_back = True
                            start_ai_move("DODGE_BACK")
                        else:
                            fx_t, fz_t = np.sin(ai_yaw), np.cos(ai_yaw)
                            lx_t, lz_t = -fz_t, fx_t
                            other_e = [e for e in living if e is not te]
                            if other_e:
                                oe = min(other_e, key=lambda o: np.hypot(o["x"] - ai_px, o["z"] - ai_pz))
                                dot_l = (oe["x"] - ai_px) * lx_t + (oe["z"] - ai_pz) * lz_t
                                d_move = "DODGE_RIGHT" if dot_l > 0 else "DODGE_LEFT"
                            else:
                                d_move = "DODGE_LEFT" if strafe_sign > 0 else "DODGE_RIGHT"
                            just_dodged_side = True
                            start_ai_move(d_move)
                    elif ai_state == "DISENGAGE":
                        # Hit-and-run: cleanly step/circle OUT of danger zone after a strike while stamina recovers!
                        just_dodged_side = False
                        just_dodged_back = False
                        # Move away from the centroid of nearby enemies + circle wide
                        if nearby_mob:
                            cx = float(np.mean([h["x"] for h in nearby_mob]))
                            cz = float(np.mean([h["z"] for h in nearby_mob]))
                        else:
                            cx, cz = target_e["x"], target_e["z"]
                        ax, az = ai_px - cx, ai_pz - cz
                        ad = float(np.hypot(ax, az)) + 1e-6
                        anx, anz = ax / ad, az / ad
                        sx_d, sz_d = -anz * strafe_sign, anx * strafe_sign
                        mvx = anx * 0.78 + sx_d * 0.62 + rep_x * 1.25
                        mvz = anz * 0.78 + sz_d * 0.62 + rep_z * 1.25
                        mvl = float(np.hypot(mvx, mvz)) + 1e-6
                        ai_px += (mvx / mvl) * 3.55 * dt_p
                        ai_pz += (mvz / mvl) * 3.55 * dt_p
                        walk_phase = t * 7.8
                        if ai_timer >= ai_dur and dist_e >= (3.55 if mob_pressure else 3.05):
                            ai_state = "APPROACH"
                            ai_timer = 0.0
                        elif ai_timer >= ai_dur + 0.45:
                            ai_state = "APPROACH"
                            ai_timer = 0.0
                    elif early_threats and not urgent_threats:
                        # Walk/strafe out of the attack line naturally + respect personal space of all enemies!
                        just_dodged_side = False
                        just_dodged_back = False
                        et = min(early_threats, key=lambda x: np.hypot(x["x"] - ai_px, x["z"] - ai_pz))
                        ex_t, ez_t = et["x"] - ai_px, et["z"] - ai_pz
                        ed_t = float(np.hypot(ex_t, ez_t)) + 1e-6
                        nx_t, nz_t = ex_t / ed_t, ez_t / ed_t
                        sx_t, sz_t = -nz_t * strafe_sign, nx_t * strafe_sign
                        mvx = -nx_t * 0.45 + sx_t * 0.89 + rep_x * 1.20
                        mvz = -nz_t * 0.45 + sz_t * 0.89 + rep_z * 1.20
                        mvl = float(np.hypot(mvx, mvz)) + 1e-6
                        ai_px += (mvx / mvl) * 3.5 * dt_p
                        ai_pz += (mvz / mvl) * 3.5 * dt_p
                        walk_phase = t * 8.2
                    elif just_dodged_back and safe_commit and 2.10 <= dist_e <= 4.10 and not any_imminent and atk_cd <= 0.0 and player_stamina >= 30.0:
                        just_dodged_back = False
                        start_ai_move("BACKSTEP_ATTACK")
                    elif just_dodged_side and safe_commit and 1.85 <= dist_e <= 3.40 and not any_imminent and atk_cd <= 0.0 and player_stamina >= 30.0:
                        just_dodged_side = False
                        start_ai_move("LIGHT_HORIZONTAL")
                    elif seeking_heart and not urgent_threats:
                        just_dodged_side = False
                        just_dodged_back = False
                        hx, hz = nearest_hd["x"] - ai_px, nearest_hd["z"] - ai_pz
                        hd_d = float(np.hypot(hx, hz)) + 1e-6
                        mvx = (hx / hd_d) + rep_x * 1.15
                        mvz = (hz / hd_d) + rep_z * 1.15
                        mvl = float(np.hypot(mvx, mvz)) + 1e-6
                        ai_yaw = float(np.arctan2(mvx, mvz))
                        ai_px += (mvx / mvl) * 4.3 * dt_p
                        ai_pz += (mvz / mvl) * 4.3 * dt_p
                        walk_phase = t * 8.4
                    elif not recovering_stamina and safe_commit and (target_e.get("phase") == "RECOVER" or target_e["state"] in ("FLINCH", "RECOVER")) and 1.85 <= dist_e <= 3.60 and not any_imminent and atk_cd <= 0.0 and player_stamina >= (30.0 if mob_pressure else 38.0):
                        # Punish open enemy! Primary R1 combo in a mob, Heavy Slam or 360 Uppercut when isolated!
                        just_dodged_side = False
                        just_dodged_back = False
                        if mob_pressure:
                            start_ai_move("LIGHT_HORIZONTAL")
                        else:
                            start_ai_move(str(rng.choice(["LIGHT_HORIZONTAL", "HEAVY_SLAM_1", "HEAVY_VERTICAL"])))
                    elif not recovering_stamina and safe_commit and (target_e.get("phase") in ("NEUTRAL", "RECOVER") or target_e["state"] in ("RECOVER", "FLINCH", "SLINKY", "ZOMBIE_SHAMBLE", "SCUTTLE_BACK")) and 4.15 <= dist_e <= 5.85 and not any_imminent and atk_cd <= 0.0 and player_stamina >= 38.0:
                        # Authentic DS1 Running Attack to sprint in and cleave open/mid-range enemies!
                        just_dodged_side = False
                        just_dodged_back = False
                        start_ai_move("RUNNING_ATTACK")
                    elif not recovering_stamina and safe_commit and (target_e.get("phase") in ("NEUTRAL", "RECOVER") or target_e["state"] in ("RECOVER", "FLINCH")) and 3.40 <= dist_e <= 4.55 and not any_imminent and atk_cd <= 0.0 and player_stamina >= 40.0:
                        # Authentic DS1 Rolling Thrust Poke to gap-close and pierce recovering enemies!
                        just_dodged_side = False
                        just_dodged_back = False
                        start_ai_move("ROLL_TO_SLASH")
                    elif not mob_pressure and not recovering_stamina and safe_commit and 1.90 <= dist_e <= 3.45 and (target_e.get("phase") == "NEUTRAL" or (target_e["state"] in ("CHASE", "SLINKY", "STUMBLE", "ZOMBIE_SHAMBLE", "SCUTTLE_BACK", "HELI_WINDUP") and target_e["timer"] < 0.45)) and not any_imminent and atk_cd <= 0.0 and player_stamina >= 32.0:
                        # ONLY play proactively when the coast is clear (1v1 duel, no mob pressure)!
                        just_dodged_side = False
                        just_dodged_back = False
                        start_ai_move(str(rng.choice(["LIGHT_HORIZONTAL", "LIGHT_HORIZONTAL", "HEAVY_SLAM_1"])))
                    else:
                        # Calculated Reactive Footsies + Multi-Enemy Repulsion (never walk into enemies!)
                        just_dodged_side = False
                        just_dodged_back = False
                        nx_e, nz_e = dx_e / dist_e, dz_e / dist_e
                        sx_e, sz_e = -nz_e * strafe_sign, nx_e * strafe_sign
                        if mob_pressure:
                            # Cautious outer perimeter around the mob, waiting to bait an attack & punish
                            ideal_min = 3.75 if recovering_stamina else 3.25
                            ideal_max = 4.75 if recovering_stamina else 4.25
                        else:
                            # Composed 1v1 spacing just outside Crumbin lunge range
                            ideal_min = 3.55 if recovering_stamina else 2.85
                            ideal_max = 4.45 if recovering_stamina else 3.55
                        if dist_e > ideal_max:
                            mvx = nx_e * 0.72 + sx_e * 0.58 + rep_x * 1.45
                            mvz = nz_e * 0.72 + sz_e * 0.58 + rep_z * 1.45
                            spd = 3.35
                        elif dist_e < ideal_min:
                            # Back out crisply (faster than chasing Crumbin) + curve away from any bystanders!
                            mvx = -nx_e * 0.68 + sx_e * 0.73 + rep_x * 1.55
                            mvz = -nz_e * 0.68 + sz_e * 0.73 + rep_z * 1.55
                            spd = 3.35
                        else:
                            # Composed circling while reading the enemy and letting stamina regenerate
                            mvx = sx_e * 0.96 + rep_x * 1.50
                            mvz = sz_e * 0.96 + rep_z * 1.50
                            spd = 2.65
                        mvl = float(np.hypot(mvx, mvz)) + 1e-6
                        ai_px += (mvx / mvl) * spd * dt_p
                        ai_pz += (mvz / mvl) * spd * dt_p
                        walk_phase = t * 7.4
                elif MOVESET_DEMO:
                    # Moveset Demo Mode: continuous open-clearing showcase (no teleporting so camera stays silky smooth!)
                    ai_yaw = float(np.pi)
                    player_stamina = max_stamina
                    demo_pause -= dt_p
                    if demo_pause <= 0.0:
                        m_name, m_lbl = DEMO_MOVES[demo_idx % len(DEMO_MOVES)]
                        demo_idx += 1
                        demo_label = m_lbl
                        start_ai_move(m_name)
                        # Extra beat after ROLL_TO_SLASH right before the jump showcase begins
                        demo_pause = 0.85 if m_name == "ROLL_TO_SLASH" else 0.62
                    else:
                        demo_label = "2H SHOULDER REST"
                    walk_phase = 0.0
                else:
                    # Coast is clear! Explore deeper into the starry forest toward the next standing camp!
                    if seeking_heart:
                        hx, hz = nearest_hd["x"] - ai_px, nearest_hd["z"] - ai_pz
                        hd_d = float(np.hypot(hx, hz)) + 1e-6
                        ai_yaw = float(np.arctan2(hx, hz))
                        ai_px += (hx / hd_d) * 4.2 * dt_p
                        ai_pz += (hz / hd_d) * 4.2 * dt_p
                    else:
                        idle_pool = [e for e in enemies if e["state"] == "IDLE"] + [s for s in stigs if s["state"] == "IDLE"] + [bp for bp in beard_papas if bp["state"] == "HIDE"] + [ck for ck in layer_cakes if ck["state"] == "IDLE"]
                        if idle_pool:
                            nxt = min(idle_pool, key=lambda h: np.hypot(h["x"] - ai_px, h["z"] - ai_pz))
                            gx, gz = nxt["x"] - ai_px, nxt["z"] - ai_pz
                        else:
                            gx, gz = np.sin(t * 0.25) * 2.0, -10.0
                        des_y = float(np.arctan2(gx, gz))
                        dy_w = (des_y - ai_yaw + np.pi) % (2.0 * np.pi) - np.pi
                        ai_yaw += dy_w * 0.14
                        ai_px += np.sin(ai_yaw) * 3.85 * dt_p
                        ai_pz += np.cos(ai_yaw) * 3.85 * dt_p
                    walk_phase = t * 7.8
                # Living Dark Souls / Sakurai 2H Combat Stance (staggered athletic guard, gaze lock-on, strafe banking & landing squash!)
                land_squash_timer = max(0.0, land_squash_timer - dt_p)
                _sq = float(np.sin(min(1.0, land_squash_timer / 0.22) * np.pi)) if land_squash_timer > 0.0 else 0.0
                _in_combat = (target_e is not None) and (not MOVESET_DEMO)
                _walk_s = float(np.sin(walk_phase)) if walk_phase > 0 else 0.0
                _walk_c = float(np.cos(walk_phase)) if walk_phase > 0 else 0.0
                _breath = float(np.sin(t * 2.8))
                if _in_combat:
                    foot_lunge = True
                    py_off = 0.530 + abs(_walk_s) * 0.028 - _sq * 0.085
                    w_bob_s = (_walk_s * 0.075 + float(np.sin(walk_phase * 2.0)) * 0.028) if walk_phase > 0 else (_breath * 0.035)
                    sword_swing_ang = -1.68 + w_bob_s - _sq * 0.12
                    sword_yaw_ang = -0.20 + _walk_c * 0.045
                    sword_roll_ang = 0.18 + _walk_s * 0.035
                    elbow_r_ang = 0.78 - w_bob_s * 0.25
                    torso_lean = 0.22 + float(np.sin(walk_phase * 2.0)) * 0.045 + _sq * 0.15
                    pelvis_pitch = -0.13 - _sq * 0.06
                    torso_twist = -0.28 + (_walk_c * 0.11 if walk_phase > 0 else _breath * 0.04)
                    # Velocity-driven lateral strafe banking!
                    _rx_b, _rz_b = float(np.cos(ai_yaw)), float(-np.sin(ai_yaw))
                    _lat_v = float(np.clip(ai_vel_x * _rx_b + ai_vel_z * _rz_b, -3.5, 3.5))
                    rag_roll = float(np.clip(-_lat_v * 0.045, -0.16, 0.16)) + _walk_s * 0.045
                    sh_r_y = -0.028 - w_bob_s * 0.35 - _sq * 0.02
                    sh_l_y = 0.012 + w_bob_s * 0.15
                    # Active head/gaze lock-on to opponent!
                    _des_gaze = float(np.arctan2(target_e["x"] - ai_px, target_e["z"] - ai_pz))
                    _dy_gaze = (_des_gaze - ai_yaw + np.pi) % (2.0 * np.pi) - np.pi
                    head_yaw = float(np.clip(-torso_twist * 0.80 + _dy_gaze * 0.65, -0.58, 0.58))
                    head_pitch = -0.14 - _sq * 0.08
                    # Staggered Melee/Dark Souls athletic footwork (left foot forward, right foot braced back + outward hip splay!)
                    leg_l_roll = -0.095
                    leg_r_roll = 0.095
                    if walk_phase > 0:
                        leg_l_ang = -0.22 - _walk_s * 0.44
                        leg_r_ang = 0.24 + _walk_s * 0.44
                        knee_l_ang = 0.36 + max(0.0, _walk_s) * 0.52 + _sq * 0.30
                        knee_r_ang = 0.36 + max(0.0, -_walk_s) * 0.52 + _sq * 0.30
                    else:
                        leg_l_ang = -0.26 - _sq * 0.10
                        leg_r_ang = 0.28 + _sq * 0.10
                        knee_l_ang = 0.44 + _sq * 0.32
                        knee_r_ang = 0.46 + _sq * 0.32
                else:
                    py_off = 0.60 + abs(_walk_s) * 0.025
                    w_bob_s = (_walk_s * 0.075 + float(np.sin(walk_phase * 2.0)) * 0.028) if walk_phase > 0 else (_breath * 0.035)
                    sword_swing_ang = -1.68 + w_bob_s
                    sword_yaw_ang = -0.18 + _walk_c * 0.045
                    sword_roll_ang = 0.16 + _walk_s * 0.035
                    elbow_r_ang = 0.78 - w_bob_s * 0.25
                    torso_lean = 0.06 + _breath * 0.02
                    pelvis_pitch = -0.03
                    torso_twist = -0.18 + (_walk_c * 0.12 if walk_phase > 0 else _breath * 0.04)
                    rag_roll = _walk_s * 0.03
                    sh_r_y = -0.025 - w_bob_s * 0.35
                    sh_l_y = 0.01 + w_bob_s * 0.15
                    head_pitch = 0.0
            else:
                u_m = min(1.0, ai_timer / max(0.01, ai_dur))
                py_off = 0.62
                # Dark Souls Lock-On Windup Tracking: smoothly track target during windup (including ROLL_TO_SLASH post-roll coil!) without shifting world position!
                if target_e is not None and ai_state in ALL_ATTACK_STATES:
                    _can_track_p = (
                        (ai_state == "ROLL_TO_SLASH" and 0.34 <= u_m < 0.56)
                        or (ai_state in ("HEAVY_VERTICAL", "HEAVY_HORIZONTAL") and u_m < 0.44)
                        or (ai_state not in ("ROLL_TO_SLASH", "HEAVY_VERTICAL", "HEAVY_HORIZONTAL") and u_m < 0.34)
                    )
                    if _can_track_p:
                        des_y = float(np.arctan2(target_e["x"] - ai_px, target_e["z"] - ai_pz))
                        diff_y = (des_y - ai_yaw + np.pi) % (2.0 * np.pi) - np.pi
                        _cur_d = float((ai_px - ai_start_pos[0]) * ai_move_dir[0] + (ai_pz - ai_start_pos[1]) * ai_move_dir[1])
                        ai_yaw += diff_y * (0.32 if ai_state == "ROLL_TO_SLASH" else 0.28)
                        ai_move_dir = np.array([np.sin(ai_yaw), np.cos(ai_yaw)], dtype=np.float32)
                        ai_start_pos = np.array([ai_px - ai_move_dir[0] * _cur_d, ai_pz - ai_move_dir[1] * _cur_d], dtype=np.float32)
                REST_SWING, REST_YAW, REST_ROLL, REST_ELBOW, REST_TWIST = -1.68, -0.18, 0.16, 0.78, -0.14
                if ai_state in ("HEAVY_VERTICAL", "HEAVY_HORIZONTAL"):
                    # LEGENDARY DARK SOULS 1 2H BKGS HEAVY ATTACK (exact gravity-driven weight!):
                    # 1a) 360-deg Spin + Overhead Flourish (no slow-down!) -> 1b) Fast Gravity Slam-Drop onto Dirt (y=+0.02!)
                    # -> 1c) Slow Heavy Ground-Scrape Drag -> 2) Violent Wide Uppercut Whip -> 3) Exhausted Lunge + Knee Brace -> 4) Heave!
                    sp_end, dr_end, w_end, s_end, h_end = 0.27, 0.37, 0.51, 0.67, 0.86
                    foot_lunge = True
                    SW_DROP, SY_DROP, SR_DROP = 1.62, -2.08, 1.18   # flat parallel dirt-drag (base ~0.40y, tip ~0.09y, ~10 deg!)
                    SW_DRAG, SY_DRAG, SR_DRAG = 1.54, -1.82, 1.20   # dragging flat forward along dirt, ready to whip!
                    SW_E, SY_E, SR_E = -1.72, 0.22, -0.35
                    if u_m < sp_end:
                        # Phase 1a: Iconic 360-deg body spin while whipping heavy blade around her head (keeps momentum into the drop!)
                        sp_u = u_m / sp_end
                        sp_lin = sp_u ** 1.05                       # NO slow-down at end — carries momentum straight into gravity drop!
                        arc_sp = np.sin(sp_u * np.pi)
                        spin_yaw = -2.0 * np.pi * sp_lin            # full 360-deg clockwise spin!
                        lunge_d = -0.18 * sp_lin
                        sword_swing_ang = REST_SWING * (1.0 - sp_lin) + 0.55 * sp_lin - 0.55 * arc_sp
                        sword_yaw_ang = REST_YAW + (-1.15 - REST_YAW) * sp_lin
                        sword_roll_ang = REST_ROLL + (0.85 - REST_ROLL) * sp_lin
                        pelvis_pitch = -0.18 * sp_lin
                        pelvis_roll = -0.16 * arc_sp
                        waist_z_off = 0.025 * sp_lin
                        torso_lean = 0.14 * sp_lin - 0.24 * arc_sp
                        torso_twist = REST_TWIST + (-0.48 - REST_TWIST) * sp_lin
                        rag_roll = -0.18 * sp_lin
                        sh_l_z, sh_r_z = 0.06 * sp_lin, -0.09 * sp_lin
                        sh_l_y, sh_r_y = 0.04 * arc_sp, 0.055 * arc_sp
                        wrist_pitch = -0.10 * arc_sp
                        leg_l_ang = 0.42 * np.sin(sp_u * 2.0 * np.pi) + 0.22 * sp_lin
                        leg_r_ang = -0.42 * np.sin(sp_u * 2.0 * np.pi) - 0.28 * sp_lin
                        knee_l_ang = 0.22 + 0.48 * arc_sp + 0.35 * sp_lin
                        knee_r_ang = 0.22 + 0.55 * arc_sp + 0.42 * sp_lin
                        elbow_r_ang = REST_ELBOW + (0.24 - REST_ELBOW) * sp_lin
                        py_off = 0.62 - 0.10 * sp_lin + 0.05 * arc_sp
                    elif u_m < dr_end:
                        # Phase 1b: FAST GRAVITY DROP! Side-bends abs right (-0.62), twists hard (-1.18), left shoulder forward (+0.16), right shoulder dropped low & back (-0.18, -0.10)!
                        du_d = (u_m - sp_end) / (dr_end - sp_end)
                        drop_u = du_d ** 1.45                       # accelerates under gravity (zero hovering!)
                        lunge_d = -0.18 - 0.16 * drop_u             # drops to -0.34
                        sword_swing_ang = 0.55 + (SW_DROP - 0.55) * drop_u
                        sword_yaw_ang = -1.15 + (SY_DROP - (-1.15)) * drop_u
                        sword_roll_ang = 0.85 + (SR_DROP - 0.85) * drop_u
                        pelvis_pitch = -0.18 - 0.24 * drop_u        # -0.42 deep deadlift crouch!
                        pelvis_roll = -0.22 * drop_u
                        waist_z_off, waist_x_off = 0.025 + 0.035 * drop_u, 0.05 * drop_u
                        torso_lean = 0.14 + 0.58 * drop_u           # +0.72 deep low crouch!
                        torso_twist = -0.48 + (-1.18 - (-0.48)) * drop_u  # -1.18 deep side rotation!
                        rag_roll = -0.18 - 0.44 * drop_u            # -0.62 deep right-side ab crunch getting blade flat on ground!
                        sh_l_z = 0.06 + 0.10 * drop_u               # +0.16 left shoulder reaches FAR forward!
                        sh_r_z = -0.09 - 0.09 * drop_u              # -0.18 right shoulder drops FAR back!
                        sh_l_y = 0.025 * drop_u                     # left shoulder stays up
                        sh_r_y = -0.10 * drop_u                     # right shoulder drops WAY LOW toward dirt!
                        wrist_pitch = 0.18 * drop_u                 # flattens blade parallel to the ground!
                        leg_l_ang = 0.22 + 0.36 * drop_u
                        leg_r_ang = -0.28 - 0.36 * drop_u
                        knee_l_ang = 0.57 + 0.54 * drop_u
                        knee_r_ang = 0.64 + 0.62 * drop_u
                        elbow_r_ang = 0.24 - 0.16 * drop_u          # 0.08 fully extended low arm!
                        py_off = 0.52 - 0.22 * drop_u               # drops super low to 0.30!
                        if du_d > 0.72:
                            ground_slam_dust = True
                            cam_shake = max(cam_shake, 0.11)        # ground-impact thud!
                    elif u_m < w_end:
                        # Phase 1c: SLOW, HEAVY PARALLEL GROUND-SCRAPE DRAG! Blade drags flat along the dirt kicking up dust!
                        dg_u = (u_m - dr_end) / (w_end - dr_end)
                        dg_ease = dg_u ** 1.35                      # heavy slow start straining to drag iron along the ground!
                        lunge_d = -0.34 + 0.26 * dg_ease            # slowly drags forward (-0.34 -> -0.08)
                        sword_swing_ang = SW_DROP + (SW_DRAG - SW_DROP) * dg_ease
                        sword_yaw_ang = SY_DROP + (SY_DRAG - SY_DROP) * dg_ease
                        sword_roll_ang = SR_DROP + (SR_DRAG - SR_DROP) * dg_ease
                        pelvis_pitch = -0.42 - 0.04 * dg_ease       # -0.46 ultra-low coil
                        pelvis_roll = -0.22 + 0.04 * dg_ease
                        waist_z_off, waist_x_off = 0.06, 0.05
                        torso_lean = 0.72 + 0.04 * dg_ease          # +0.76 deep low drag
                        torso_twist = -1.18 + 0.14 * dg_ease        # -1.04 coiled side rotation
                        rag_roll = -0.62 + 0.06 * dg_ease           # -0.56 holding right-side ab crunch!
                        sh_l_z, sh_r_z = 0.16, -0.18                # left shoulder forward, right dropped back!
                        sh_l_y, sh_r_y = 0.025, -0.10               # right shoulder dropped low!
                        wrist_pitch = 0.18 - 0.04 * dg_ease         # +0.14 flat parallel along the dirt!
                        leg_l_ang, leg_r_ang = 0.58 + 0.04 * dg_ease, -0.64 - 0.04 * dg_ease
                        knee_l_ang, knee_r_ang = 1.11, 1.26 + 0.04 * dg_ease
                        elbow_r_ang = 0.08
                        py_off = 0.30 + 0.04 * dg_ease              # 0.30 -> 0.34 ultra-low parallel scrape!
                        ground_slam_dust = True                     # continuous dirt-scrape puffs!
                    elif u_m < s_end:
                        # Phase 2: VIOLENT WIDE EXTENDED-ARM UPPERCUT WHIP straight off the dirt!
                        sw_u = (u_m - w_end) / (s_end - w_end)
                        accel = sw_u ** 1.90
                        arc_u = np.sin(sw_u * np.pi)
                        lunge_d = -0.08 + (1.0 - (1.0 - sw_u) ** 2.6) * 1.24
                        sword_swing_ang = SW_DRAG + (SW_E - SW_DRAG) * accel
                        sword_yaw_ang = SY_DRAG + (SY_E - SY_DRAG) * accel
                        sword_roll_ang = SR_DRAG + (SR_E - SR_DRAG) * accel
                        sword_thrust_z = 0.16 * arc_u               # pushes hands OUTWARD during mid-whip for huge outer arc!
                        pelvis_pitch = -0.46 + 0.84 * arc_u + 0.18 * accel  # hips snap forward mid-launch, settle to -0.28!
                        pelvis_roll = -0.18 + 0.54 * accel                  # +0.36 hip follow-through
                        waist_z_off = 0.06 * (1.0 - sw_u) - 0.055 * arc_u + 0.05 * accel
                        waist_x_off = 0.05 - 0.10 * accel                   # -0.05
                        torso_lean = 0.76 - arc_u * 1.08 - 0.14 * accel     # arches back mid-launch, folds into deep +0.62 brake!
                        torso_twist = -1.04 + accel * 2.36                  # explosive 135-deg uncoil (+1.32)!
                        rag_roll = -0.56 + 0.42 * arc_u + 0.22 * accel      # unwinds out of right side-bend into -0.34!
                        sh_l_z = 0.16 - 0.22 * accel                        # left shoulder snaps back (-0.06)
                        sh_r_z = -0.18 + 0.26 * accel                       # right shoulder drives forward (+0.08)
                        sh_l_y = 0.025 - 0.065 * accel                      # -0.04
                        sh_r_y = -0.10 + 0.12 * arc_u + 0.045 * accel       # lifts through launch -> -0.055
                        wrist_pitch = 0.14 - 0.29 * accel                   # -0.15 heavy downward droop behind back!
                        wrist_roll = -0.14 * accel
                        leg_l_ang, leg_r_ang = 0.62 + sw_u * 0.48, -0.68 - sw_u * 0.57
                        knee_l_ang, knee_r_ang = 1.11 - sw_u * 0.67, 1.30 + sw_u * 0.15
                        # Keep elbow extended straight/wide through 70% of the whip, then bend late to catch blade behind back!
                        elb_late = max(0.0, (sw_u - 0.55) / 0.45) ** 1.6
                        elbow_r_ang = 0.08 + 0.84 * elb_late                # 0.08 wide whip -> 0.92 behind-back catch!
                        py_off = 0.34 + arc_u * 0.30 + 0.01 * accel         # launches up then drops deep to 0.35!
                        if sw_u > 0.78:
                            left_hand_knee = (sw_u - 0.78) / 0.22           # left hand drops toward front knee!
                        show_slash = True
                        if sw_u < 0.35:
                            ground_slam_dust = True
                        if sw_u > 0.28:
                            cam_shake = max(cam_shake, 0.32)
                    elif u_m < h_end:
                        # Phase 3: DS1 HEAVY MOMENTUM-BRAKE HOLD (~0.49s!) — blade hanging low & heavy behind her back, left hand braced on front lunged knee!
                        du_h = (u_m - s_end) / (h_end - s_end)
                        quiv = np.exp(-du_h * 6.5) * np.sin(du_h * 22.0) * 0.06
                        lunge_d = 1.16 + (1.0 - np.exp(-du_h * 5.5)) * 0.08
                        sword_swing_ang = SW_E + quiv
                        sword_yaw_ang = SY_E + quiv * 0.4
                        sword_roll_ang = SR_E
                        pelvis_pitch = -0.28 + quiv * 0.3
                        pelvis_roll = 0.36
                        waist_z_off, waist_x_off = 0.05, -0.05
                        torso_lean = 0.62 + quiv * 0.4
                        torso_twist = 1.32 + quiv * 0.3
                        rag_roll = -0.34
                        sh_l_z, sh_r_z = -0.06, 0.08
                        sh_l_y, sh_r_y = -0.04, -0.055
                        wrist_pitch = -0.15 + quiv * 0.8
                        wrist_roll = -0.14
                        left_hand_knee = 1.0                                # left hand resting firmly on front lunged knee!
                        leg_l_ang, leg_r_ang = 1.10, -1.25
                        knee_l_ang, knee_r_ang = 0.44, 1.45
                        elbow_r_ang = 0.92
                        py_off = 0.35
                    else:
                        # Phase 4: Push off front knee, re-grip hilt, and heave massive blade back onto right shoulder!
                        ru = (u_m - h_end) / (1.0 - h_end)
                        hs = ru * ru * (3.0 - 2.0 * ru)
                        settle = np.sin(max(0.0, (ru - 0.75) / 0.25) * np.pi) * 0.08 if ru > 0.75 else 0.0
                        lunge_d = 1.24 * (1.0 - hs * 0.22)
                        sword_swing_ang = SW_E * (1.0 - hs) + (REST_SWING - settle) * hs
                        sword_yaw_ang = SY_E * (1.0 - hs) + REST_YAW * hs
                        sword_roll_ang = SR_E * (1.0 - hs) + REST_ROLL * hs
                        pelvis_pitch, pelvis_roll = -0.28 * (1.0 - hs), 0.36 * (1.0 - hs)
                        waist_z_off, waist_x_off = 0.05 * (1.0 - hs), -0.05 * (1.0 - hs)
                        torso_lean = 0.62 * (1.0 - hs)
                        torso_twist = 1.32 * (1.0 - hs) + REST_TWIST * hs
                        rag_roll = -0.34 * (1.0 - hs)
                        sh_l_z, sh_r_z = -0.06 * (1.0 - hs), 0.08 * (1.0 - hs)
                        sh_l_y, sh_r_y = -0.04 * (1.0 - hs), -0.055 * (1.0 - hs)
                        wrist_pitch, wrist_roll = -0.15 * (1.0 - hs), -0.14 * (1.0 - hs)
                        left_hand_knee = max(0.0, 1.0 - ru * 2.4)           # left hand smoothly re-grips hilt early in heave!
                        leg_l_ang, leg_r_ang = 1.10 * (1.0 - hs), -1.25 * (1.0 - hs)
                        knee_l_ang, knee_r_ang = 0.44 * (1.0 - hs) + 0.22 * hs, 1.45 * (1.0 - hs) + 0.22 * hs
                        elbow_r_ang = 0.92 * (1.0 - hs) + REST_ELBOW * hs
                        py_off = 0.35 * (1.0 - hs) + 0.62 * hs
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * lunge_d)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * lunge_d)
                elif ai_state == "HEAVY_SLAM_1":
                    # NEW 2-PART HEAVY VERTICAL COMBO (Hit 1):
                    # Explodes off shoulder diagonally from Left -> Right across body into Deep Rounded Forward Lunge!
                    # Left shoulder & left hip drive FAR FORWARD (+0.74 twist, sh_l_z=+0.16, sh_r_z=-0.14);
                    # Blade lands cleanly ON the dirt in front (sw=0.74 -> base_y=+0.54, tip_y=+0.08, tip_z=+1.47 — ZERO ground clipping!)
                    w_end, s_end, h_end = 0.28, 0.46, 0.74
                    foot_lunge = True
                    SW_SLAM = 0.74
                    if u_m < w_end:
                        cu = (u_m / w_end) ** 1.65
                        _chg_v = float(np.clip((u_m / w_end - 0.55) / 0.45, 0.0, 1.0)) * float(np.sin(t * 72.0)) * 0.035
                        lunge_d = -0.22 * cu
                        sword_swing_ang = REST_SWING + (-0.32 - REST_SWING) * cu + _chg_v
                        sword_yaw_ang = REST_YAW + (0.22 - REST_YAW) * cu
                        sword_roll_ang = REST_ROLL + (-0.16 - REST_ROLL) * cu
                        pelvis_pitch = 0.28 * cu
                        pelvis_roll = -0.14 * cu
                        waist_z_off = -0.05 * cu
                        torso_lean = -0.44 * cu + _chg_v * 0.5
                        torso_twist = REST_TWIST + (-0.35 - REST_TWIST) * cu + _chg_v
                        rag_roll = -0.16 * cu
                        sh_l_z, sh_r_z = -0.10 * cu, 0.10 * cu
                        sh_l_y, sh_r_y = 0.08 * cu, 0.06 * cu
                        wrist_pitch = -0.22 * cu
                        leg_l_ang, leg_r_ang = 0.38 * cu, -0.44 * cu
                        knee_l_ang, knee_r_ang = 0.22 + 0.52 * cu, 0.22 + 0.68 * cu
                        elbow_r_ang = REST_ELBOW + (0.52 - REST_ELBOW) * cu
                        py_off = 0.62 - 0.14 * cu
                    elif u_m < s_end:
                        sw_u = (u_m - w_end) / (s_end - w_end)
                        # Sakurai kinetic-chain whip lag: hips/torso fire FIRST (sw_u**1.85), heavy blade lags behind (sw_u**2.75)!
                        hips_acc = sw_u ** 1.85
                        accel = sw_u ** 2.75
                        lunge_d = -0.22 + (1.0 - (1.0 - sw_u) ** 2.7) * 1.12
                        sword_swing_ang = -0.32 + (SW_SLAM - (-0.32)) * accel
                        sword_yaw_ang = 0.22 + (-0.22 - 0.22) * accel
                        sword_roll_ang = -0.16 + (0.18 - (-0.16)) * accel
                        sword_thrust_z = 0.12 * accel
                        pelvis_pitch = 0.28 - 0.76 * hips_acc
                        pelvis_roll = -0.14 + 0.32 * hips_acc
                        waist_z_off = -0.05 + 0.14 * hips_acc
                        torso_lean = -0.44 + hips_acc * 1.52
                        torso_twist = -0.35 + hips_acc * 1.09
                        rag_roll = -0.16 + hips_acc * 0.32
                        sh_l_z = -0.10 + 0.26 * hips_acc
                        sh_r_z = 0.10 - 0.24 * hips_acc
                        sh_l_y = 0.08 - 0.12 * hips_acc
                        sh_r_y = 0.06 - 0.14 * hips_acc
                        wrist_pitch = -0.22 + 0.32 * accel
                        leg_l_ang, leg_r_ang = 0.38 + sw_u * 0.68, -0.44 - sw_u * 0.80
                        knee_l_ang, knee_r_ang = 0.74 - sw_u * 0.30, 0.90 + sw_u * 0.54
                        elbow_r_ang = 0.52 - accel * 0.44
                        py_off = 0.48 - hips_acc * 0.14
                        show_slash = True
                        if sw_u > 0.60:
                            ground_slam_dust = True
                            cam_shake = max(cam_shake, 0.22)
                    elif u_m < h_end:
                        du_h = (u_m - s_end) / (h_end - s_end)
                        quiv = np.exp(-du_h * 6.5) * np.sin(du_h * 32.0) * 0.065
                        lunge_d = 0.90 + (1.0 - np.exp(-du_h * 6.0)) * 0.06
                        sword_swing_ang = SW_SLAM + quiv
                        sword_yaw_ang, sword_roll_ang = -0.22, 0.18
                        sword_thrust_z = 0.12
                        pelvis_pitch, pelvis_roll = -0.48 + quiv * 0.35, 0.18
                        waist_z_off = 0.09
                        torso_lean = 1.08 + quiv * 0.65
                        torso_twist, rag_roll = 0.74, 0.16
                        # Captain Falcon-style damped knee & back-leg recoil shockwave on ground impact!
                        leg_l_ang, leg_r_ang = 1.06 + quiv * 1.4, -1.24 - quiv * 0.8
                        knee_l_ang, knee_r_ang = 0.44 + abs(quiv) * 1.8, 1.44 + quiv * 1.2
                        sh_l_z, sh_r_z = 0.16, -0.14
                        sh_l_y, sh_r_y = -0.04, -0.08
                        wrist_pitch = 0.10 + quiv * 0.6
                        leg_l_ang, leg_r_ang = 1.06, -1.24
                        knee_l_ang, knee_r_ang = 0.44, 1.44
                        elbow_r_ang = 0.08
                        py_off = 0.34
                        if du_h < 0.22:
                            ground_slam_dust = True
                        if (u_m + dt_p / max(0.01, ai_dur)) >= h_end and should_chain_combo("HEAVY_SLAM_2"):
                            ai_px = float(ai_start_pos[0] + ai_move_dir[0] * lunge_d)
                            ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * lunge_d)
                            start_ai_move("HEAVY_SLAM_2")
                            if MOVESET_DEMO:
                                demo_label = "2H HEAVY SLAM -> WHIP-BACK"
                            lunge_d = 0.0
                    else:
                        # Optional stop (no 2nd button press): heave cleanly back up onto right shoulder!
                        ru = (u_m - h_end) / (1.0 - h_end)
                        hs = ru * ru * (3.0 - 2.0 * ru)
                        settle = np.sin(max(0.0, (ru - 0.75) / 0.25) * np.pi) * 0.08 if ru > 0.75 else 0.0
                        lunge_d = 0.96 * (1.0 - hs * 0.20)
                        sword_swing_ang = SW_SLAM * (1.0 - hs) + (REST_SWING - settle) * hs
                        sword_yaw_ang = -0.22 * (1.0 - hs) + REST_YAW * hs
                        sword_roll_ang = 0.18 * (1.0 - hs) + REST_ROLL * hs
                        sword_thrust_z = 0.12 * (1.0 - hs)
                        pelvis_pitch, pelvis_roll = -0.48 * (1.0 - hs), 0.18 * (1.0 - hs)
                        waist_z_off = 0.09 * (1.0 - hs)
                        torso_lean = 1.08 * (1.0 - hs)
                        torso_twist = 0.74 * (1.0 - hs) + REST_TWIST * hs
                        rag_roll = 0.16 * (1.0 - hs)
                        sh_l_z, sh_r_z = 0.16 * (1.0 - hs), -0.14 * (1.0 - hs)
                        sh_l_y, sh_r_y = -0.04 * (1.0 - hs), -0.08 * (1.0 - hs)
                        wrist_pitch = 0.10 * (1.0 - hs)
                        leg_l_ang, leg_r_ang = 1.06 * (1.0 - hs), -1.24 * (1.0 - hs)
                        knee_l_ang, knee_r_ang = 0.44 * (1.0 - hs) + 0.22 * hs, 1.44 * (1.0 - hs) + 0.22 * hs
                        elbow_r_ang = 0.08 * (1.0 - hs) + REST_ELBOW * hs
                        py_off = 0.34 * (1.0 - hs) + 0.62 * hs
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * lunge_d)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * lunge_d)
                elif ai_state == "HEAVY_SLAM_2":
                    # NEW 2-PART HEAVY VERTICAL COMBO (Hit 2 — Continuous C1 Overlapping-Action DS2 Spring):
                    # Zero brick-wall stops & zero frozen holds! Hips/legs lead (apex 0.30, catch 0.56),
                    # torso & counter-twist lag ~0.04 behind (apex 0.34, catch 0.60), and the heavy blade
                    # whips overhead & lags into the behind-back catch at 0.63 — pulling her body organically into the crouch!
                    foot_lunge = True
                    # 1) LEGS & HIPS (LEAD: explosive launch -> grounded apex at u=0.22 -> deep catch at u=0.48 -> fluid uncoil to 1.00)
                    py_off       = _heval(u_m, [(0.00, 0.34, 0.0), (0.09, 0.31, 0.0), (0.22, 0.70, 0.0), (0.48, 0.38, 0.0), (1.00, 0.62, 0.0)])
                    pelvis_pitch = _heval(u_m, [(0.00,-0.48, 0.0), (0.09,-0.54, 0.0), (0.22, 0.30, 0.0), (0.48,-0.44, 0.0), (1.00, 0.00, 0.0)])
                    pelvis_roll  = _heval(u_m, [(0.00, 0.18, 0.0), (0.10, 0.18, 0.0), (0.24,-0.15,-1.0), (0.50,-0.20, 0.0), (1.00, 0.00, 0.0)])
                    leg_l_ang    = _heval(u_m, [(0.00, 1.06, 0.0), (0.09, 1.06, 0.0), (0.22,-0.22, 0.0), (0.48,-0.62, 0.0), (1.00, 0.00, 0.0)])
                    leg_r_ang    = _heval(u_m, [(0.00,-1.24, 0.0), (0.09,-1.24, 0.0), (0.22, 0.28, 0.0), (0.48, 0.54, 0.0), (1.00, 0.00, 0.0)])
                    knee_l_ang   = _heval(u_m, [(0.00, 0.44, 0.0), (0.09, 0.50, 0.0), (0.22, 0.22, 0.0), (0.48, 1.16, 0.0), (1.00, 0.22, 0.0)])
                    knee_r_ang   = _heval(u_m, [(0.00, 1.44, 0.0), (0.09, 1.48, 0.0), (0.22, 0.20, 0.0), (0.48, 1.12, 0.0), (1.00, 0.22, 0.0)])
                    lunge_d      = _heval(u_m, [(0.00, 0.00, 0.0), (0.09,-0.08, 0.0), (0.25, 0.58, 0.3), (0.50, 0.46, 0.0), (1.00, 0.46, 0.0)])
                    # 2) TORSO & SHOULDERS (LAG ~0.03-0.04 behind hips: apex at u=0.25, deep brace catch at u=0.52)
                    torso_lean   = _heval(u_m, [(0.00, 1.08, 0.0), (0.10, 1.13, 0.0), (0.25,-0.40, 0.0), (0.52, 0.52, 0.0), (1.00, 0.00, 0.0)])
                    waist_z_off  = _heval(u_m, [(0.00, 0.09, 0.0), (0.10, 0.09, 0.0), (0.25,-0.05, 0.0), (0.52, 0.07, 0.0), (1.00, 0.00, 0.0)])
                    torso_twist  = _heval(u_m, [(0.00, 0.74, 0.0), (0.10, 0.72,-0.6), (0.25,-0.26,-5.0), (0.52,-0.66, 0.0), (1.00, REST_TWIST, 0.0)])
                    rag_roll     = _heval(u_m, [(0.00, 0.16, 0.0), (0.10, 0.16, 0.0), (0.25,-0.13,-0.8), (0.52,-0.16, 0.0), (1.00, 0.00, 0.0)])
                    sh_l_z       = _heval(u_m, [(0.00, 0.16, 0.0), (0.10, 0.16, 0.0), (0.25,-0.08,-0.8), (0.52,-0.15, 0.0), (1.00, 0.00, 0.0)])
                    sh_r_z       = _heval(u_m, [(0.00,-0.14, 0.0), (0.10,-0.14, 0.0), (0.25, 0.08, 0.8), (0.52, 0.14, 0.0), (1.00, 0.00, 0.0)])
                    sh_l_y       = _heval(u_m, [(0.00,-0.04, 0.0), (0.10,-0.04, 0.0), (0.24, 0.07, 0.0), (0.52,-0.07, 0.0), (1.00, 0.00, 0.0)])
                    sh_r_y       = _heval(u_m, [(0.00,-0.08, 0.0), (0.10,-0.08, 0.0), (0.24, 0.08, 0.0), (0.52,-0.09, 0.0), (1.00, 0.00, 0.0)])
                    # 3) SWORD & ARMS (VIOLENT WHIP-CRACK 0.10->0.26, LAGS INTO HEAVY CATCH at u=0.55 -> deliberate lift to shoulder!)
                    sword_swing_ang = _heval(u_m, [(0.00, 0.74, 0.0), (0.10, 0.68,-2.0), (0.26,-1.48,-5.5), (0.55,-1.74, 0.0), (1.00, REST_SWING, 0.0)])
                    sword_yaw_ang   = _heval(u_m, [(0.00,-0.22, 0.0), (0.10,-0.22, 0.0), (0.26,-0.16,-0.2), (0.55,-0.26, 0.0), (1.00, REST_YAW, 0.0)])
                    sword_roll_ang  = _heval(u_m, [(0.00, 0.18, 0.0), (0.10, 0.18, 0.0), (0.26, 0.16, 0.1), (0.55, 0.24, 0.0), (1.00, REST_ROLL, 0.0)])
                    elbow_r_ang     = _heval(u_m, [(0.00, 0.08, 0.0), (0.10, 0.08, 0.0), (0.26, 0.18, 1.8), (0.55, 0.80, 1.0), (1.00, REST_ELBOW, 0.0)])
                    wrist_pitch     = _heval(u_m, [(0.00, 0.10, 0.0), (0.10, 0.12, 0.0), (0.26,-0.08,-0.4), (0.55,-0.10, 0.0), (1.00, 0.00, 0.0)])
                    sword_thrust_z  = _heval(u_m, [(0.00, 0.12, 0.0), (0.10, 0.12, 0.0), (0.24, 0.00, 0.0), (1.00, 0.00, 0.0)])
                    if u_m < 0.16:
                        ground_slam_dust = True
                    if 0.10 < u_m < 0.36:
                        show_slash = True
                    if 0.14 < u_m < 0.28:
                        cam_shake = max(cam_shake, 0.26)
                    elif 0.46 < u_m < 0.56:
                        cam_shake = max(cam_shake, 0.10)
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * lunge_d)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * lunge_d)
                elif ai_state == "LIGHT_HORIZONTAL":
                    # NEW PRIMARY R1 3-PART COMBO (Hit 1):
                    # Whips off right shoulder in a WIDE up-and-down diagonal ring (Right -> Left), lifting HIGH across the front
                    # then driving diagonally down to kiss the left dirt (+0.18y, ZERO ground clipping)!
                    w_end, s_end, h_end = 0.25, 0.49, 0.72
                    foot_lunge = True
                    yaw_coil, yaw_end = -2.18, 2.25
                    if u_m < w_end:
                        cu = (u_m / w_end) ** 1.55
                        step_d = -0.10 * cu
                        sword_yaw_ang = REST_YAW + (yaw_coil - REST_YAW) * cu
                        sword_swing_ang = REST_SWING + (0.55 - REST_SWING) * cu
                        sword_roll_ang = REST_ROLL + (1.50 - REST_ROLL) * cu
                        pelvis_pitch, pelvis_roll = -0.30 * cu, -0.32 * cu
                        waist_z_off, waist_x_off = 0.045 * cu, 0.05 * cu
                        torso_twist = REST_TWIST + (-1.18 - REST_TWIST) * cu
                        torso_lean = 0.44 * cu
                        rag_roll = 0.36 * cu
                        sh_l_z, sh_r_z = 0.12 * cu, -0.14 * cu
                        sh_l_y, sh_r_y = -0.015 * cu, 0.025 * cu
                        wrist_pitch, wrist_roll = -0.18 * cu, 0.18 * cu
                        leg_l_ang, leg_r_ang = 0.52 * cu, -0.52 * cu
                        knee_l_ang, knee_r_ang = 0.22 + 0.44 * cu, 0.22 + 0.70 * cu
                        elbow_r_ang = REST_ELBOW + (0.28 - REST_ELBOW) * cu
                        py_off = 0.62 - 0.14 * cu
                    elif u_m < s_end:
                        sw_u = (u_m - w_end) / (s_end - w_end)
                        accel = sw_u ** 2.00
                        lead_u = sw_u ** 1.40                   # hips fire ahead of chest!
                        arc_w = np.sin(sw_u * np.pi)
                        step_d = -0.10 + (1.0 - (1.0 - sw_u) ** 2.6) * 0.82
                        sword_yaw_ang = yaw_coil + accel * (yaw_end - yaw_coil)
                        sword_swing_ang = 0.55 - 0.32 * arc_w + 0.41 * sw_u  # lifts UP while rotating -> drives down to +0.96 (+0.18y)!
                        sword_roll_ang = 1.50 - sw_u * 0.38     # +1.12
                        sword_thrust_z = 0.15 * arc_w           # extends blade out in a WIDE ring around her!
                        pelvis_pitch = -0.30 - 0.16 * accel     # -0.46
                        pelvis_roll = -0.32 + 0.76 * lead_u     # +0.44
                        waist_z_off = 0.045 + 0.025 * accel     # +0.07
                        waist_x_off = 0.05 - 0.11 * lead_u      # -0.06
                        torso_twist = -1.18 + accel * 2.54      # +1.36
                        torso_lean = 0.44 + sw_u * 0.36         # +0.80
                        rag_roll = 0.36 - sw_u * 0.84           # -0.48 deep side-bend!
                        sh_l_z = 0.12 - 0.26 * accel            # -0.14
                        sh_r_z = -0.14 + 0.28 * accel           # +0.14
                        sh_l_y = -0.015 - 0.025 * accel         # -0.04
                        sh_r_y = 0.025 - 0.085 * accel          # -0.06
                        wrist_pitch = -0.18 + 0.30 * accel      # +0.12 tip kisses dirt cleanly!
                        wrist_roll = 0.18 - 0.36 * accel        # -0.18
                        leg_l_ang, leg_r_ang = 0.52 + sw_u * 0.44, -0.52 - sw_u * 0.58
                        knee_l_ang, knee_r_ang = 0.66 - sw_u * 0.24, 0.92 + sw_u * 0.44
                        elbow_r_ang = 0.28 - accel * 0.20       # 0.08 wide extended outer ring!
                        py_off = 0.48 - sw_u * 0.12 + 0.10 * arc_w  # rises on wave -> drops to 0.36!
                        show_slash = True
                        if sw_u > 0.65:
                            ground_slam_dust = True
                            cam_shake = max(cam_shake, 0.12)
                    elif u_m < h_end:
                        du_h = (u_m - s_end) / (h_end - s_end)
                        quiv = np.exp(-du_h * 7.0) * np.sin(du_h * 24.0) * 0.055
                        step_d = 0.72 + (1.0 - np.exp(-du_h * 6.0)) * 0.05
                        sword_yaw_ang = yaw_end + quiv
                        sword_swing_ang = 0.96 + quiv * 0.5
                        sword_roll_ang = 1.12
                        pelvis_pitch, pelvis_roll = -0.46, 0.44
                        waist_z_off, waist_x_off = 0.07, -0.06
                        torso_twist = 1.36 + quiv * 0.5
                        torso_lean, rag_roll = 0.80, -0.48
                        sh_l_z, sh_r_z = -0.14, 0.14
                        sh_l_y, sh_r_y = -0.04, -0.06
                        wrist_pitch, wrist_roll = 0.12 + quiv, -0.18
                        leg_l_ang, leg_r_ang = 0.96, -1.10
                        knee_l_ang, knee_r_ang = 0.42, 1.36
                        elbow_r_ang = 0.08
                        py_off = 0.36
                        if du_h < 0.22:
                            ground_slam_dust = True
                        if (u_m + dt_p / max(0.01, ai_dur)) >= h_end and should_chain_combo("LIGHT_COMBO_2"):
                            ai_px = float(ai_start_pos[0] + ai_move_dir[0] * step_d)
                            ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * step_d)
                            start_ai_move("LIGHT_COMBO_2")
                            if MOVESET_DEMO:
                                demo_label = "2H R1 COMBO (HIT 2)"
                            step_d = 0.0
                    else:
                        ru = (u_m - h_end) / (1.0 - h_end)
                        # Snappy two-beat heavy greatsword shoulder hoist: yanks up by ru=0.74 -> heavy pauldron-dip settle!
                        _hoist_u = min(1.0, ru / 0.74)
                        hs = _hoist_u * _hoist_u * (3.0 - 2.0 * _hoist_u)
                        settle = float(np.sin(max(0.0, (ru - 0.72) / 0.28) * np.pi)) * 0.11 if ru > 0.72 else 0.0
                        step_d = 0.77 * (1.0 - hs * 0.18)
                        sword_yaw_ang = yaw_end * (1.0 - hs) + REST_YAW * hs
                        sword_swing_ang = 0.96 * (1.0 - hs) + (REST_SWING - settle) * hs
                        sword_roll_ang = 1.12 * (1.0 - hs) + REST_ROLL * hs
                        pelvis_pitch, pelvis_roll = -0.46 * (1.0 - hs), 0.44 * (1.0 - hs)
                        waist_z_off, waist_x_off = 0.07 * (1.0 - hs), -0.06 * (1.0 - hs)
                        torso_twist = 1.36 * (1.0 - hs) + REST_TWIST * hs
                        torso_lean = 0.80 * (1.0 - hs) + settle * 0.35
                        rag_roll = -0.48 * (1.0 - hs)
                        sh_l_z, sh_r_z = -0.14 * (1.0 - hs), 0.14 * (1.0 - hs)
                        sh_l_y, sh_r_y = -0.04 * (1.0 - hs), -0.06 * (1.0 - hs) - settle * 0.45
                        wrist_pitch, wrist_roll = 0.12 * (1.0 - hs), -0.18 * (1.0 - hs)
                        leg_l_ang, leg_r_ang = 0.96 * (1.0 - hs), -1.10 * (1.0 - hs)
                        knee_l_ang, knee_r_ang = 0.42 * (1.0 - hs) + 0.22 * hs, 1.36 * (1.0 - hs) + 0.22 * hs
                        elbow_r_ang = 0.08 * (1.0 - hs) + REST_ELBOW * hs
                        py_off = 0.36 * (1.0 - hs) + 0.62 * hs
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * step_d)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * step_d)
                elif ai_state == "LIGHT_COMBO_2":
                    # NEW PRIMARY R1 3-PART COMBO (Hit 2):
                    # Lifts UP off the left dirt while rotating in a WIDE reverse diagonal wave (Left -> Right) -> drives down to kiss right dirt!
                    w_end, s_end, h_end = 0.15, 0.46, 0.72
                    foot_lunge = True
                    if u_m < w_end:
                        cu = u_m / w_end
                        step_d = -0.06 * cu
                        sword_yaw_ang = 2.25 + 0.07 * cu
                        sword_swing_ang = 0.96 - 0.10 * cu
                        sword_roll_ang = 1.12
                        pelvis_pitch, pelvis_roll = -0.46, 0.44
                        waist_z_off, waist_x_off = 0.07, -0.06
                        torso_twist = 1.36 + 0.04 * cu
                        torso_lean, rag_roll = 0.80 - 0.04 * cu, -0.48
                        sh_l_z, sh_r_z = -0.14, 0.14
                        sh_l_y, sh_r_y = -0.04, -0.06
                        wrist_pitch, wrist_roll = 0.12 - 0.14 * cu, -0.18
                        leg_l_ang, leg_r_ang = 0.96, -1.10
                        knee_l_ang, knee_r_ang = 0.42, 1.36
                        elbow_r_ang = 0.08
                        py_off = 0.36 + 0.04 * cu
                        ground_slam_dust = True
                    elif u_m < s_end:
                        # EXPLOSIVE UP-AND-DOWN REVERSE WIDE RING (Left -> Right), ZERO ground clipping!
                        sw_u = (u_m - w_end) / (s_end - w_end)
                        accel = sw_u ** 1.95
                        lead_u = sw_u ** 1.40
                        arc_w = np.sin(sw_u * np.pi)
                        step_d = -0.06 + (1.0 - (1.0 - sw_u) ** 2.6) * 0.78
                        sword_yaw_ang = 2.32 + (-2.22 - 2.32) * accel   # HUGE 260-deg reverse wide ring!
                        sword_swing_ang = 0.86 - 0.56 * arc_w + 0.18 * sw_u  # lifts UP high (~0.40) mid-spin -> drives down to +1.04 (+0.22y)!
                        sword_roll_ang = 1.12 + 0.38 * accel            # +1.50
                        sword_thrust_z = 0.16 * arc_w                   # pushed far out in a wide ring!
                        pelvis_pitch = -0.46 + 0.16 * arc_w
                        pelvis_roll = 0.44 - 0.88 * lead_u              # -0.44 reverse hip whip!
                        waist_z_off = 0.07
                        waist_x_off = -0.06 + 0.12 * lead_u             # +0.06
                        torso_twist = 1.40 + (-1.28 - 1.40) * accel     # -1.28 full reverse twist!
                        torso_lean = 0.76 - 0.18 * arc_w + 0.04 * sw_u  # +0.80
                        rag_roll = -0.48 + 0.96 * sw_u                  # +0.48 REVERSE ab side-bend!
                        sh_l_z = -0.14 + 0.29 * accel                   # +0.15 left shoulder forward!
                        sh_r_z = 0.14 - 0.29 * accel                    # -0.15 right shoulder back!
                        sh_l_y = -0.04 - 0.01 * accel                   # -0.05
                        sh_r_y = -0.06 - 0.01 * accel                   # -0.07
                        wrist_pitch = -0.02 - 0.22 * arc_w + 0.14 * sw_u  # +0.12 tip kisses right dirt!
                        wrist_roll = -0.18 + 0.36 * accel               # +0.18
                        leg_l_ang = 0.96 + (-1.06 - 0.96) * sw_u        # left leg lunges forward (-1.06)!
                        leg_r_ang = -1.10 + (0.94 - (-1.10)) * sw_u     # right leg braces back (+0.94)!
                        knee_l_ang = 0.42 + 0.92 * sw_u                 # 1.34
                        knee_r_ang = 1.36 - 0.92 * sw_u                 # 0.44
                        elbow_r_ang = 0.08
                        py_off = 0.40 + 0.14 * arc_w - 0.04 * sw_u      # rises on wave -> drops to 0.36!
                        show_slash = True
                        if sw_u > 0.65:
                            ground_slam_dust = True
                            cam_shake = max(cam_shake, 0.13)
                    elif u_m < h_end:
                        du_h = (u_m - s_end) / (h_end - s_end)
                        quiv = np.exp(-du_h * 7.0) * np.sin(du_h * 24.0) * 0.055
                        step_d = 0.72 + (1.0 - np.exp(-du_h * 6.0)) * 0.05
                        sword_yaw_ang = -2.22 - quiv
                        sword_swing_ang = 1.04 + quiv * 0.5
                        sword_roll_ang = 1.50
                        pelvis_pitch, pelvis_roll = -0.46, -0.44
                        waist_z_off, waist_x_off = 0.07, 0.06
                        torso_twist = -1.28 - quiv * 0.5
                        torso_lean, rag_roll = 0.80, 0.48
                        sh_l_z, sh_r_z = 0.15, -0.15
                        sh_l_y, sh_r_y = -0.05, -0.07
                        wrist_pitch, wrist_roll = 0.12 + quiv, 0.18
                        leg_l_ang, leg_r_ang = -1.06, 0.94
                        knee_l_ang, knee_r_ang = 1.34, 0.44
                        elbow_r_ang = 0.08
                        py_off = 0.36
                        if du_h < 0.22:
                            ground_slam_dust = True
                        if (u_m + dt_p / max(0.01, ai_dur)) >= h_end and should_chain_combo("LIGHT_COMBO_3"):
                            ai_px = float(ai_start_pos[0] + ai_move_dir[0] * step_d)
                            ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * step_d)
                            start_ai_move("LIGHT_COMBO_3")
                            if MOVESET_DEMO:
                                demo_label = "2H R1 COMBO (HIT 3)"
                            step_d = 0.0
                    else:
                        ru = (u_m - h_end) / (1.0 - h_end)
                        hs = ru * ru * (3.0 - 2.0 * ru)
                        settle = np.sin(max(0.0, (ru - 0.75) / 0.25) * np.pi) * 0.08 if ru > 0.75 else 0.0
                        step_d = 0.77 * (1.0 - hs * 0.18)
                        sword_yaw_ang = -2.22 * (1.0 - hs) + REST_YAW * hs
                        sword_swing_ang = 1.04 * (1.0 - hs) + (REST_SWING - settle) * hs
                        sword_roll_ang = 1.50 * (1.0 - hs) + REST_ROLL * hs
                        pelvis_pitch, pelvis_roll = -0.46 * (1.0 - hs), -0.44 * (1.0 - hs)
                        waist_z_off, waist_x_off = 0.07 * (1.0 - hs), 0.06 * (1.0 - hs)
                        torso_twist = -1.28 * (1.0 - hs) + REST_TWIST * hs
                        torso_lean = 0.80 * (1.0 - hs)
                        rag_roll = 0.48 * (1.0 - hs)
                        sh_l_z, sh_r_z = 0.15 * (1.0 - hs), -0.15 * (1.0 - hs)
                        sh_l_y, sh_r_y = -0.05 * (1.0 - hs), -0.07 * (1.0 - hs)
                        wrist_pitch, wrist_roll = 0.12 * (1.0 - hs), 0.18 * (1.0 - hs)
                        leg_l_ang, leg_r_ang = -1.06 * (1.0 - hs), 0.94 * (1.0 - hs)
                        knee_l_ang, knee_r_ang = 1.34 * (1.0 - hs) + 0.22 * hs, 0.44 * (1.0 - hs) + 0.22 * hs
                        elbow_r_ang = 0.08 * (1.0 - hs) + REST_ELBOW * hs
                        py_off = 0.36 * (1.0 - hs) + 0.62 * hs
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * step_d)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * step_d)
                elif ai_state == "LIGHT_COMBO_3":
                    # NEW PRIMARY R1 3-PART COMBO (Hit 3 Finisher):
                    # Lifts UP off right dirt while rotating in a final punishing WIDE diagonal wave (Right -> Left) -> Shoulder Heave!
                    w_end, s_end, h_end = 0.15, 0.45, 0.72
                    foot_lunge = True
                    if u_m < w_end:
                        cu = u_m / w_end
                        step_d = -0.06 * cu
                        sword_yaw_ang = -2.22 - 0.08 * cu
                        sword_swing_ang = 1.04 - 0.14 * cu
                        sword_roll_ang = 1.50
                        pelvis_pitch, pelvis_roll = -0.46, -0.44
                        waist_z_off, waist_x_off = 0.07, 0.06
                        torso_twist = -1.28 - 0.06 * cu
                        torso_lean, rag_roll = 0.80 - 0.04 * cu, 0.48
                        sh_l_z, sh_r_z = 0.15, -0.15
                        sh_l_y, sh_r_y = -0.05, -0.07
                        wrist_pitch, wrist_roll = 0.12 - 0.16 * cu, 0.18
                        leg_l_ang, leg_r_ang = -1.06, 0.94
                        knee_l_ang, knee_r_ang = 1.34, 0.44
                        elbow_r_ang = 0.08
                        py_off = 0.36 + 0.04 * cu
                        ground_slam_dust = True
                    elif u_m < s_end:
                        sw_u = (u_m - w_end) / (s_end - w_end)
                        accel = sw_u ** 2.00
                        lead_u = sw_u ** 1.40
                        arc_w = np.sin(sw_u * np.pi)
                        step_d = -0.06 + (1.0 - (1.0 - sw_u) ** 2.6) * 0.92
                        sword_yaw_ang = -2.30 + (2.30 - (-2.30)) * accel   # HUGE punishing finisher ring!
                        sword_swing_ang = 0.90 - 0.56 * arc_w + 0.08 * sw_u  # lifts UP high (~0.38) mid-spin -> drives down to +0.98!
                        sword_roll_ang = 1.50 - 0.38 * accel               # +1.12
                        sword_thrust_z = 0.18 * arc_w                      # maximum outer ring!
                        pelvis_pitch = -0.46 + 0.16 * arc_w - 0.04 * accel
                        pelvis_roll = -0.44 + 0.92 * lead_u                # +0.48
                        waist_z_off = 0.075
                        waist_x_off = 0.06 - 0.13 * lead_u                 # -0.07
                        torso_twist = -1.34 + (1.42 - (-1.34)) * accel     # +1.42
                        torso_lean = 0.76 - 0.16 * arc_w + 0.08 * sw_u     # +0.84
                        rag_roll = 0.48 - 1.00 * sw_u                      # -0.52 deep finishing side-bend!
                        sh_l_z = 0.15 - 0.30 * accel                       # -0.15
                        sh_r_z = -0.15 + 0.30 * accel                      # +0.15
                        sh_l_y = -0.05 + 0.01 * accel                      # -0.04
                        sh_r_y = -0.07 + 0.01 * accel                      # -0.06
                        wrist_pitch = -0.04 - 0.22 * arc_w + 0.18 * sw_u   # +0.14 tip kisses left dirt!
                        wrist_roll = 0.18 - 0.36 * accel                   # -0.18
                        leg_l_ang = -1.06 + (1.00 - (-1.06)) * sw_u
                        leg_r_ang = 0.94 + (-1.16 - 0.94) * sw_u
                        knee_l_ang = 1.34 - 0.92 * sw_u                    # 0.42
                        knee_r_ang = 0.44 + 0.96 * sw_u                    # 1.40
                        elbow_r_ang = 0.08
                        py_off = 0.40 + 0.14 * arc_w - 0.06 * sw_u         # rises on wave -> drops to 0.34!
                        show_slash = True
                        if sw_u > 0.62:
                            ground_slam_dust = True
                            cam_shake = max(cam_shake, 0.18)
                    elif u_m < h_end:
                        du_h = (u_m - s_end) / (h_end - s_end)
                        quiv = np.exp(-du_h * 7.0) * np.sin(du_h * 24.0) * 0.06
                        step_d = 0.86 + (1.0 - np.exp(-du_h * 6.0)) * 0.05
                        sword_yaw_ang = 2.30 + quiv
                        sword_swing_ang = 0.98 + quiv * 0.5
                        sword_roll_ang = 1.12
                        pelvis_pitch, pelvis_roll = -0.50, 0.48
                        waist_z_off, waist_x_off = 0.075, -0.07
                        torso_twist = 1.42 + quiv * 0.5
                        torso_lean, rag_roll = 0.84, -0.52
                        sh_l_z, sh_r_z = -0.15, 0.15
                        sh_l_y, sh_r_y = -0.04, -0.06
                        wrist_pitch, wrist_roll = 0.14 + quiv, -0.18
                        leg_l_ang, leg_r_ang = 1.00, -1.16
                        knee_l_ang, knee_r_ang = 0.42, 1.40
                        elbow_r_ang = 0.08
                        py_off = 0.34
                        if du_h < 0.25:
                            ground_slam_dust = True
                    else:
                        ru = (u_m - h_end) / (1.0 - h_end)
                        hs = ru * ru * (3.0 - 2.0 * ru)
                        settle = np.sin(max(0.0, (ru - 0.75) / 0.25) * np.pi) * 0.08 if ru > 0.75 else 0.0
                        step_d = 0.91 * (1.0 - hs * 0.18)
                        sword_yaw_ang = 2.30 * (1.0 - hs) + REST_YAW * hs
                        sword_swing_ang = 0.98 * (1.0 - hs) + (REST_SWING - settle) * hs
                        sword_roll_ang = 1.12 * (1.0 - hs) + REST_ROLL * hs
                        pelvis_pitch, pelvis_roll = -0.50 * (1.0 - hs), 0.48 * (1.0 - hs)
                        waist_z_off, waist_x_off = 0.075 * (1.0 - hs), -0.07 * (1.0 - hs)
                        torso_twist = 1.42 * (1.0 - hs) + REST_TWIST * hs
                        torso_lean = 0.84 * (1.0 - hs)
                        rag_roll = -0.52 * (1.0 - hs)
                        sh_l_z, sh_r_z = -0.15 * (1.0 - hs), 0.15 * (1.0 - hs)
                        sh_l_y, sh_r_y = -0.04 * (1.0 - hs), -0.06 * (1.0 - hs)
                        wrist_pitch, wrist_roll = 0.14 * (1.0 - hs), -0.18 * (1.0 - hs)
                        leg_l_ang, leg_r_ang = 1.00 * (1.0 - hs), -1.16 * (1.0 - hs)
                        knee_l_ang, knee_r_ang = 0.42 * (1.0 - hs) + 0.22 * hs, 1.40 * (1.0 - hs) + 0.22 * hs
                        elbow_r_ang = 0.08 * (1.0 - hs) + REST_ELBOW * hs
                        py_off = 0.34 * (1.0 - hs) + 0.62 * hs
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * step_d)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * step_d)
                elif ai_state == "RUNNING_ATTACK":
                    # DS2 2H Greatsword Running Spin Cleave (from ds2 great sword two hand running.mov):
                    # 1) Sprint forward leaning low (0.00 -> 0.24)
                    # 2) Accelerating drop + 360-deg full-body spin anchoring the heavy blade low near the dirt (0.24 -> 0.44, tip_y ~ +0.18!)
                    # 3) Explosive whip-around cleave finishing the 360 spin (0.44 -> 0.58)
                    # 4) Heavy low crouched catch absorbing rotational momentum (0.58 -> 0.68) -> smooth uncoil to shoulder (1.00)!
                    w_end = 0.24
                    if u_m < w_end:
                        # Phase 1: Sprinting forward leaning low, blade still on shoulder
                        su_r = u_m / w_end
                        step_d = su_r * 1.65
                        walk_phase = t * 15.0
                        torso_lean = 0.26 + 0.10 * su_r
                        torso_twist = REST_TWIST + (-0.20 - REST_TWIST) * su_r
                        pelvis_pitch = -0.16 * su_r
                        pelvis_roll = -0.10 * su_r
                        waist_z_off = 0.04 * su_r
                        rag_roll = 0.05 * su_r
                        sword_swing_ang, sword_yaw_ang, sword_roll_ang = REST_SWING, REST_YAW, REST_ROLL
                        elbow_r_ang = REST_ELBOW
                        py_off = 0.60 - 0.04 * su_r
                    else:
                        # Phases 2-4: Continuous C1 overlapping-action spin-drop-anchor -> explosive 360 whip-around -> crouched catch -> shoulder rest!
                        # spin_yaw (+2pi) and sword_yaw/torso_twist (+) rotate in the SAME direction so blade trails during drop-anchor then whips 360 deg around her!
                        foot_lunge = True
                        step_d       = _heval(u_m, [(0.24, 1.65, 6.5), (0.44, 2.75, 4.0), (0.58, 3.45, 1.5), (0.68, 3.60, 0.0), (1.00, 3.50, 0.0)])
                        spin_yaw     = _heval(u_m, [(0.24, 0.00, 2.0), (0.44, 3.14, 11.0), (0.58, 6.28, 2.0), (0.68, 6.28, 0.0), (1.00, 6.28, 0.0)])
                        py_off       = _heval(u_m, [(0.24, 0.56, 0.0), (0.44, 0.34, 0.0), (0.56, 0.54, 0.0), (0.68, 0.36, 0.0), (1.00, 0.62, 0.0)])
                        pelvis_pitch = _heval(u_m, [(0.24,-0.16, 0.0), (0.44,-0.46, 0.0), (0.56,-0.18, 0.0), (0.68,-0.44, 0.0), (1.00, 0.00, 0.0)])
                        pelvis_roll  = _heval(u_m, [(0.24,-0.10, 0.0), (0.44,-0.28, 0.0), (0.58, 0.24, 0.0), (0.68, 0.28, 0.0), (1.00, 0.00, 0.0)])
                        waist_z_off  = _heval(u_m, [(0.24, 0.04, 0.0), (0.44, 0.09, 0.0), (0.56, 0.04, 0.0), (0.68, 0.08, 0.0), (1.00, 0.00, 0.0)])
                        torso_lean   = _heval(u_m, [(0.24, 0.36, 0.0), (0.44, 0.84, 0.0), (0.56, 0.34, 0.0), (0.68, 0.82, 0.0), (1.00, 0.00, 0.0)])
                        torso_twist  = _heval(u_m, [(0.24,-0.20, 0.0), (0.44,-0.65, 0.0), (0.58, 0.78, 0.0), (0.68, 0.88, 0.0), (1.00, REST_TWIST, 0.0)])
                        rag_roll     = _heval(u_m, [(0.24, 0.05, 0.0), (0.44, 0.26, 0.0), (0.58,-0.22, 0.0), (0.68,-0.28, 0.0), (1.00, 0.00, 0.0)])
                        sh_l_z       = _heval(u_m, [(0.24, 0.00, 0.0), (0.44, 0.12, 0.0), (0.58,-0.12, 0.0), (0.68,-0.12, 0.0), (1.00, 0.00, 0.0)])
                        sh_r_z       = _heval(u_m, [(0.24, 0.00, 0.0), (0.44,-0.12, 0.0), (0.58, 0.12, 0.0), (0.68, 0.12, 0.0), (1.00, 0.00, 0.0)])
                        sh_l_y       = _heval(u_m, [(0.24, 0.00, 0.0), (0.44,-0.04, 0.0), (0.56,-0.01, 0.0), (0.68,-0.04, 0.0), (1.00, 0.00, 0.0)])
                        sh_r_y       = _heval(u_m, [(0.24, 0.00, 0.0), (0.44,-0.06, 0.0), (0.56,-0.02, 0.0), (0.68,-0.06, 0.0), (1.00, 0.00, 0.0)])
                        leg_l_ang    = _heval(u_m, [(0.24, 0.30, 0.0), (0.44, 0.88, 0.0), (0.56, 0.42, 0.0), (0.68, 0.96, 0.0), (1.00, 0.00, 0.0)])
                        leg_r_ang    = _heval(u_m, [(0.24,-0.30, 0.0), (0.44,-0.98, 0.0), (0.56,-0.46, 0.0), (0.68,-1.08, 0.0), (1.00, 0.00, 0.0)])
                        knee_l_ang   = _heval(u_m, [(0.24, 0.42, 0.0), (0.44, 0.86, 0.0), (0.56, 0.46, 0.0), (0.68, 0.56, 0.0), (1.00, 0.22, 0.0)])
                        knee_r_ang   = _heval(u_m, [(0.24, 0.48, 0.0), (0.44, 1.32, 0.0), (0.56, 0.62, 0.0), (0.68, 1.34, 0.0), (1.00, 0.22, 0.0)])
                        sword_swing_ang = _heval(u_m, [(0.24, REST_SWING, 0.0), (0.44, 1.05, 0.0), (0.56, 0.72, 0.0), (0.68, 0.96, 0.0), (1.00, REST_SWING, 0.0)])
                        sword_yaw_ang   = _heval(u_m, [(0.24, REST_YAW, 0.0), (0.44,-0.95, 0.0), (0.56, 0.45, 7.0), (0.68, 1.15, 0.0), (1.00, REST_YAW, 0.0)])
                        sword_roll_ang  = _heval(u_m, [(0.24, REST_ROLL, 0.0), (0.44, 1.10, 0.0), (0.56, 1.05, 0.0), (0.68, 1.05, 0.0), (1.00, REST_ROLL, 0.0)])
                        elbow_r_ang     = _heval(u_m, [(0.24, REST_ELBOW, 0.0), (0.44, 0.16, 0.0), (0.56, 0.06, 0.0), (0.68, 0.14, 0.0), (1.00, REST_ELBOW, 0.0)])
                        wrist_pitch     = _heval(u_m, [(0.24, 0.00, 0.0), (0.44, 0.10, 0.0), (0.56, 0.06, 0.0), (0.68, 0.08, 0.0), (1.00, 0.00, 0.0)])
                        if 0.38 < u_m < 0.50:
                            ground_slam_dust = True
                        if 0.44 < u_m < 0.64:
                            show_slash = True
                        if 0.48 < u_m < 0.62:
                            cam_shake = max(cam_shake, 0.22)
                        elif 0.64 < u_m < 0.72:
                            ground_slam_dust = True
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * step_d)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * step_d)
                elif ai_state == "BACKSTEP_ATTACK":
                    # Authentic Split-Stride Backstep Crush (from jump.mov ref!):
                    # 1) One-Foot-First Split-Stride Backstep (-1.95u) landing in a coiled split-lunge stance
                    # 2) Drive explosively forward STRAIGHT OUT of that lunged stance + raise blade overhead
                    # 3) Snappy Flat Ground-Crush Slam -> 4) Dead-Stop Hold -> 5) Shoulder Heave!
                    bs_end, w_end, s_end, h_end = 0.28, 0.46, 0.59, 0.81
                    foot_lunge = True
                    if u_m < bs_end:
                        # Phase 1: Natural one-foot-first split-stride backstep landing in a coiled split-lunge!
                        bu = u_m / bs_end
                        sword_swing_ang, sword_yaw_ang, sword_roll_ang = REST_SWING, REST_YAW, REST_ROLL
                        elbow_r_ang = REST_ELBOW
                        if bu < 0.26:
                            # 1a: Drop hips slightly, tailbone tucks back while chest arches forward (C-curve coil!)
                            cu = bu / 0.26
                            step_d = -0.22 * (cu ** 1.4)
                            py_off = 0.62 - 0.11 * cu
                            pelvis_pitch = -0.36 * cu
                            torso_lean = 0.62 * cu
                            waist_z_off = 0.04 * cu
                            torso_twist = REST_TWIST - 0.22 * cu
                            sh_l_z, sh_r_z = -0.06 * cu, 0.05 * cu
                            sh_l_y, sh_r_y = 0.02 * cu, -0.01 * cu
                            wrist_pitch = -0.08 * cu
                            leg_l_ang, knee_l_ang = 0.58 * cu, 0.22 + 0.48 * cu
                            leg_r_ang, knee_r_ang = -0.32 * cu, 0.22 + 0.68 * cu
                        elif bu < 0.72:
                            # 1b: Dramatic Mario 64 / scared-cat C-curve! Tailbone yanked back (-0.86) while chest & arms curve forward (+1.42)!
                            su = (bu - 0.26) / 0.46
                            s_ease = 1.0 - (1.0 - su) ** 1.75
                            c_arc = np.sin(su * np.pi)
                            step_d = -0.22 - 1.48 * s_ease
                            py_off = 0.51 + 0.16 * c_arc
                            pelvis_pitch = -0.36 - 0.50 * c_arc      # -0.86 tailbone yanked sharply backward!
                            torso_lean = 0.62 + 0.80 * c_arc         # +1.42 upper torso arches dramatically forward over hips!
                            waist_z_off = 0.04 + 0.06 * c_arc        # +0.10 hips visually lead behind chest!
                            torso_twist = REST_TWIST - 0.22 - 0.12 * su
                            sword_swing_ang = REST_SWING + 0.34 * c_arc  # blade trails slightly forward, opening back silhouette!
                            sh_l_z = 0.08 * c_arc                    # shoulders lag slightly forward during backward yank
                            sh_r_z = 0.05 * c_arc - 0.11 * su        # then right shoulder cocks back into lunge!
                            sh_l_y = 0.02 - 0.01 * su
                            sh_r_y = -0.01 + 0.045 * c_arc
                            wrist_pitch = -0.08 - 0.16 * c_arc
                            leg_l_ang = 0.58 + 0.44 * su         # +1.02 wide rear reach
                            knee_l_ang = 0.70 - 0.46 * su        # 0.24 reaching straight back for ground
                            leg_r_ang = -0.32 - 0.50 * su        # -0.82 trailing front push-off leg
                            knee_r_ang = 0.90 - 0.72 * su        # 0.18 straight push-off extension
                        else:
                            # 1c: Rear foot plants & HOLDS the coiled split-lunge with curved athletic spring posture!
                            lu = (bu - 0.72) / 0.28
                            l_ease = 1.0 - (1.0 - lu) ** 1.8
                            step_d = -1.70 - 0.25 * l_ease       # lands at -1.95u
                            py_off = 0.51 - 0.03 * l_ease        # coils low at 0.48
                            pelvis_pitch = -0.36 + 0.18 * l_ease # -0.18 hips coiled low
                            torso_lean = 0.62 - 0.20 * l_ease    # +0.42 coiled forward lean
                            waist_z_off = 0.04 * (1.0 - 0.5 * l_ease)
                            torso_twist = REST_TWIST - 0.34 * (1.0 - 0.25 * l_ease)
                            sh_l_z, sh_r_z = 0.05, -0.11         # right shoulder stays cocked back, ready to unleash!
                            sh_l_y, sh_r_y = 0.01, -0.02 * l_ease
                            wrist_pitch = -0.08 + 0.14 * l_ease  # subtle momentum dip on catch
                            leg_l_ang = 1.02 - 0.18 * l_ease     # +0.84 rear foot planted back
                            knee_l_ang = 0.24 + 0.64 * l_ease    # 0.88 rear knee coiled like a spring!
                            leg_r_ang = -0.82 + 0.14 * l_ease    # -0.68 front leg stays lunged forward!
                            knee_r_ang = 0.18 + 0.58 * l_ease    # 0.76 front knee braced & ready!
                    elif u_m < w_end:
                        # Phase 2: Keep the lunged stance & drive explosively forward (-1.95 -> -0.20) while shrugging shoulders up to heave blade overhead!
                        cu_b = ((u_m - bs_end) / (w_end - bs_end)) ** 1.25
                        step_d = -1.95 + 1.75 * cu_b
                        sword_swing_ang = REST_SWING + (-0.22 - REST_SWING) * cu_b
                        sword_yaw_ang = REST_YAW * (1.0 - cu_b)
                        sword_roll_ang = REST_ROLL * (1.0 - cu_b)
                        pelvis_pitch = -0.18 * (1.0 - cu_b)
                        waist_z_off = 0.02 * (1.0 - cu_b)
                        torso_lean = 0.42 + (-0.22 - 0.42) * cu_b
                        torso_twist = (REST_TWIST - 0.255) * (1.0 - cu_b)
                        sh_l_z = 0.05 * (1.0 - cu_b) - 0.04 * cu_b
                        sh_r_z = -0.11 * (1.0 - cu_b) - 0.07 * cu_b
                        sh_l_y = 0.01 + 0.04 * cu_b
                        sh_r_y = -0.02 + 0.075 * cu_b
                        wrist_pitch = 0.06 * (1.0 - cu_b) - 0.24 * np.sin(cu_b * np.pi)  # heavy tip lags behind heave!
                        # Rear left leg drives straight to catapult her forward while front right leg stays lunged forward!
                        leg_l_ang = 0.84 + 0.11 * cu_b           # +0.84 -> +0.95 rear power drive
                        knee_l_ang = 0.88 - 0.56 * cu_b          # 0.88 -> 0.32 snapping straight to launch!
                        leg_r_ang = -0.68 - 0.24 * cu_b          # -0.68 -> -0.92 staying in forward lunge!
                        knee_r_ang = 0.76 + 0.19 * cu_b          # 0.76 -> 0.95 driving forward!
                        elbow_r_ang = REST_ELBOW + (0.60 - REST_ELBOW) * cu_b
                        py_off = 0.48 + 0.14 * cu_b + np.sin(cu_b * np.pi) * 0.10
                    elif u_m < s_end:
                        # Phase 3: SNAPPY PUNISHING GROUND-CRUSH SLAM! (-0.20 -> +1.15) — shoulders punch forward & wrist whips through!
                        sw_u = (u_m - w_end) / (s_end - w_end)
                        accel = sw_u ** 2.65
                        step_d = -0.20 + (1.0 - (1.0 - sw_u) ** 2.6) * 1.35
                        sword_swing_ang = -0.22 + accel * 1.32   # +1.10 flat ground crush!
                        sword_yaw_ang, sword_roll_ang = 0.0, 0.0
                        torso_lean = -0.22 + accel * 1.17        # +0.95 ultra-low crush!
                        torso_twist = -0.22 * accel
                        sh_l_z = -0.04 + 0.12 * accel            # +0.08 forward punch
                        sh_r_z = -0.07 + 0.17 * accel            # +0.10 forward punch
                        sh_l_y = 0.05 - 0.08 * accel             # -0.03 drop into slam
                        sh_r_y = 0.055 - 0.09 * accel            # -0.035 drop into slam
                        wrist_pitch = -0.18 * (1.0 - accel) + 0.20 * accel  # whip follow-through!
                        leg_l_ang = 0.95 + sw_u * 0.10           # +1.05 trailing brace
                        knee_l_ang = 0.32 + sw_u * 0.10          # 0.42
                        leg_r_ang = -0.92 - sw_u * 0.28          # -1.20 deep front lunge!
                        knee_r_ang = 0.95 + sw_u * 0.47          # 1.42 deep front knee bend!
                        elbow_r_ang = 0.60 - accel * 0.52
                        py_off = 0.62 - accel * 0.26
                        show_slash = True
                        if sw_u > 0.55:
                            ground_slam_dust = True
                            cam_shake = max(cam_shake, 0.24)
                    elif u_m < h_end:
                        # Phase 4: Heavy ground-crush dead-stop hold!
                        du_h = (u_m - s_end) / (h_end - s_end)
                        quiv = np.exp(-du_h * 7.5) * np.sin(du_h * 28.0) * 0.055
                        step_d = 1.15
                        sword_swing_ang = 1.10 + quiv
                        sword_yaw_ang, sword_roll_ang = 0.0, 0.0
                        torso_lean = 0.95 + quiv * 0.5
                        torso_twist = -0.22
                        sh_l_z, sh_r_z = 0.08, 0.10
                        sh_l_y, sh_r_y = -0.03, -0.035
                        wrist_pitch = 0.20 + quiv * 0.8
                        leg_l_ang, leg_r_ang = 1.05, -1.20
                        knee_l_ang, knee_r_ang = 0.42, 1.42
                        elbow_r_ang = 0.08
                        py_off = 0.36
                        if du_h < 0.25:
                            ground_slam_dust = True
                    else:
                        # Phase 5: Heavy heave straight back onto right shoulder!
                        ru = (u_m - h_end) / (1.0 - h_end)
                        hs = ru * ru * (3.0 - 2.0 * ru)
                        step_d = 1.15 * (1.0 - hs * 0.14)
                        sword_swing_ang = 1.10 * (1.0 - hs) + REST_SWING * hs
                        sword_yaw_ang = REST_YAW * hs
                        sword_roll_ang = REST_ROLL * hs
                        torso_lean = 0.95 * (1.0 - hs)
                        torso_twist = -0.22 * (1.0 - hs) + REST_TWIST * hs
                        sh_l_z, sh_r_z = 0.08 * (1.0 - hs), 0.10 * (1.0 - hs)
                        sh_l_y, sh_r_y = -0.03 * (1.0 - hs), -0.035 * (1.0 - hs)
                        wrist_pitch = 0.20 * (1.0 - hs)
                        leg_l_ang, leg_r_ang = 1.05 * (1.0 - hs), -1.20 * (1.0 - hs)
                        knee_l_ang, knee_r_ang = 0.42 * (1.0 - hs) + 0.22 * hs, 1.42 * (1.0 - hs) + 0.22 * hs
                        elbow_r_ang = 0.08 * (1.0 - hs) + REST_ELBOW * hs
                        py_off = 0.36 * (1.0 - hs) + 0.62 * hs
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * step_d)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * step_d)
                elif ai_state in ("DODGE_LEFT", "DODGE_RIGHT"):
                    sword_swing_ang, sword_yaw_ang, sword_roll_ang = REST_SWING, REST_YAW, REST_ROLL
                    # Athletic 3-Phase Side-Hop: Coil push-off knee -> Explode leg straight -> Land & absorb on lead knee!
                    is_left = (ai_state == "DODGE_LEFT")
                    sgn = 1.0 if is_left else -1.0  # +1 for left (+X_left), -1 for right
                    foot_lunge = True
                    elbow_r_ang = 0.58
                    if u_m < 0.24:
                        # Phase 1: Coil on push-off leg (hips dip & load laterally)
                        cu_d = u_m / 0.24
                        lat_d = -0.14 * cu_d
                        py_off = 0.62 - 0.12 * cu_d
                        pelvis_pitch = -0.24 * cu_d
                        torso_lean = 0.48 * cu_d
                        waist_z_off = 0.03 * cu_d
                        pelvis_roll = sgn * 0.20 * cu_d
                        rag_roll = -sgn * 0.26 * cu_d
                        sh_l_z, sh_r_z = -sgn * 0.06 * cu_d, sgn * 0.05 * cu_d
                        sh_l_y, sh_r_y = -0.02 * cu_d, -0.02 * cu_d
                        wrist_pitch = -0.08 * cu_d
                        if is_left:
                            # Load right leg (deep knee bend), left leg light & ready
                            leg_r_ang, knee_r_ang, leg_r_roll = -0.52 * cu_d, 0.22 + 0.98 * cu_d, -0.18 * cu_d
                            leg_l_ang, knee_l_ang, leg_l_roll = -0.18 * cu_d, 0.22 + 0.25 * cu_d, 0.14 * cu_d
                        else:
                            leg_l_ang, knee_l_ang, leg_l_roll = -0.52 * cu_d, 0.22 + 0.98 * cu_d, 0.18 * cu_d
                            leg_r_ang, knee_r_ang, leg_r_roll = -0.18 * cu_d, 0.22 + 0.25 * cu_d, -0.14 * cu_d
                    elif u_m < 0.72:
                        # Phase 2: Push-off leg explodes STRAIGHT; hips whip sideways first in a dramatic lateral C-curve!
                        hu_d = (u_m - 0.24) / 0.48
                        burst = 1.0 - (1.0 - hu_d) ** 2.6
                        lat_d = -0.14 + 2.18 * burst
                        hop_arc = np.sin(hu_d * np.pi)
                        py_off = 0.54 + hop_arc * 0.22
                        pelvis_pitch = -0.24 - 0.34 * hop_arc
                        torso_lean = 0.48 + 0.50 * hop_arc
                        waist_z_off = 0.03 + 0.04 * hop_arc
                        waist_x_off = sgn * 0.075 * hop_arc   # hips shift sideways ahead of ribcage!
                        pelvis_roll = -sgn * 0.68 * hop_arc   # dramatic hip-led sideways pull!
                        rag_roll = sgn * 0.92 * hop_arc       # sharp lateral waist C-curve!
                        torso_twist = -sgn * 0.32 * hop_arc
                        sword_swing_ang = REST_SWING + 0.22 * hop_arc
                        sh_l_z = (0.08 if is_left else -0.09) * hop_arc
                        sh_r_z = (-0.09 if is_left else 0.08) * hop_arc
                        sh_l_y, sh_r_y = 0.03 * hop_arc, 0.03 * hop_arc
                        wrist_pitch, wrist_roll = -0.16 * hop_arc, -sgn * 0.18 * hop_arc
                        if is_left:
                            # Right leg explodes straight behind; left leg reaches out to land
                            leg_r_ang, knee_r_ang, leg_r_roll = 0.10, 0.08, -0.34 * hop_arc
                            leg_l_ang, knee_l_ang, leg_l_roll = -0.28 * hop_arc, 0.38, 0.24 * hop_arc
                        else:
                            leg_l_ang, knee_l_ang, leg_l_roll = 0.10, 0.08, 0.34 * hop_arc
                            leg_r_ang, knee_r_ang, leg_r_roll = -0.28 * hop_arc, 0.38, -0.24 * hop_arc
                    else:
                        # Phase 3: Land & absorb momentum on lead knee!
                        lu_d = (u_m - 0.72) / 0.28
                        absorb = np.sin(lu_d * np.pi)
                        lat_d = 2.04 + 0.21 * lu_d
                        py_off = 0.62 - 0.11 * absorb
                        pelvis_pitch = -0.18 * (1.0 - lu_d)
                        torso_lean = 0.32 * (1.0 - lu_d) + 0.12 * absorb
                        waist_z_off = 0.02 * (1.0 - lu_d)
                        pelvis_roll = -sgn * 0.16 * absorb
                        rag_roll = sgn * 0.22 * absorb
                        sh_l_y, sh_r_y = -0.025 * absorb, -0.025 * absorb
                        wrist_pitch = 0.08 * absorb
                        if is_left:
                            # Left knee bends to catch landing; right leg trails in cleanly
                            leg_l_ang, knee_l_ang, leg_l_roll = -0.46 * absorb, 0.22 + 0.88 * absorb, 0.16 * (1.0 - lu_d)
                            leg_r_ang, knee_r_ang, leg_r_roll = -0.15 * absorb, 0.22 + 0.30 * absorb, -0.10 * (1.0 - lu_d)
                        else:
                            leg_r_ang, knee_r_ang, leg_r_roll = -0.46 * absorb, 0.22 + 0.88 * absorb, -0.16 * (1.0 - lu_d)
                            leg_l_ang, knee_l_ang, leg_l_roll = -0.15 * absorb, 0.22 + 0.30 * absorb, 0.10 * (1.0 - lu_d)
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * lat_d)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * lat_d)
                elif ai_state == "FLINCH":
                    f_ease = 1.0 - (1.0 - u_m) ** 2.2
                    flinch_jolt = np.sin(u_m * np.pi)
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * 1.15 * f_ease)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * 1.15 * f_ease)
                    py_off = 0.62 + flinch_jolt * 0.12
                    pelvis_pitch = 0.34 * flinch_jolt         # gut-punch recoil: hips tuck forward while chest snaps back!
                    pelvis_roll = -0.22 * flinch_jolt
                    waist_z_off = -0.055 * flinch_jolt
                    torso_lean = -flinch_jolt * 0.64
                    torso_twist = REST_TWIST - 0.25 * flinch_jolt
                    rag_roll = flinch_jolt * 0.34
                    rag_flail = -flinch_jolt * 0.85
                    sh_l_z, sh_r_z = -0.07 * flinch_jolt, -0.09 * flinch_jolt
                    sh_l_y, sh_r_y = 0.045 * flinch_jolt, 0.05 * flinch_jolt
                    head_pitch = -0.24 * flinch_jolt
                    wrist_pitch = -0.16 * flinch_jolt
                    sword_swing_ang = REST_SWING - 0.18 * flinch_jolt
                    sword_yaw_ang = REST_YAW + 0.22 * flinch_jolt
                    sword_roll_ang = REST_ROLL + 0.15 * flinch_jolt
                    elbow_r_ang = REST_ELBOW - 0.14 * flinch_jolt
                elif ai_state == "GUARD":
                    # Dark Souls 2H Greatsword Diagonal Guard: holds massive blade upright across chest & left shoulder!
                    guard_recoil = max(0.0, guard_recoil - dt_p * 5.0)
                    g_in = min(1.0, u_m / 0.18)
                    g_in = g_in * g_in * (3.0 - 2.0 * g_in)
                    rec_j = guard_recoil
                    ai_start_pos[0] += ai_move_dir[0] * (rec_j * 1.45 * dt_p)
                    ai_start_pos[1] += ai_move_dir[1] * (rec_j * 1.45 * dt_p)
                    ai_px, ai_pz = float(ai_start_pos[0]), float(ai_start_pos[1])
                    foot_lunge = True
                    py_off = 0.62 - 0.10 * g_in - 0.04 * rec_j
                    pelvis_pitch = 0.08 * g_in + 0.18 * rec_j
                    torso_lean = 0.18 * g_in - 0.34 * rec_j
                    torso_twist = REST_TWIST * (1.0 - g_in) + (-0.32 - 0.18 * rec_j) * g_in
                    head_yaw = 0.28 * g_in
                    head_pitch = 0.06 * g_in - 0.14 * rec_j
                    leg_l_ang = -0.34 * g_in
                    leg_r_ang = 0.26 * g_in
                    knee_l_ang = 0.22 + 0.56 * g_in
                    knee_r_ang = 0.22 + 0.44 * g_in
                    # Diagonal greatsword wall right in front of her torso/face!
                    sword_swing_ang = REST_SWING * (1.0 - g_in) + (-0.38 - 0.24 * rec_j) * g_in
                    sword_yaw_ang   = REST_YAW   * (1.0 - g_in) + (-0.62 + 0.22 * rec_j) * g_in
                    sword_roll_ang  = REST_ROLL  * (1.0 - g_in) + (0.95 + 0.15 * rec_j) * g_in
                    elbow_r_ang     = REST_ELBOW * (1.0 - g_in) + (1.12 + 0.18 * rec_j) * g_in
                    wrist_pitch     = -0.52 * g_in
                    wrist_roll      = 0.35 * g_in
                    arm_r_thrust_z  = 0.08 * g_in
                elif ai_state == "GUARD_BREAK":
                    # Dramatic Dark Souls Guard-Break: greatsword knocked wide right, chest thrown open & dizzy!
                    gb_env = np.sin(min(1.0, u_m) * np.pi)
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * 1.15 * (1.0 - (1.0 - u_m) ** 2.0))
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * 1.15 * (1.0 - (1.0 - u_m) ** 2.0))
                    py_off = 0.62 - 0.06 * gb_env
                    torso_lean = -0.58 * gb_env
                    torso_twist = 0.55 * gb_env
                    rag_roll = 0.28 * gb_env
                    head_pitch = -0.32 * gb_env
                    head_yaw = 0.25 * np.sin(t * 14.0) * gb_env
                    sword_swing_ang = REST_SWING + 0.55 * gb_env
                    sword_yaw_ang = -0.85 * gb_env
                    sword_roll_ang = -0.65 * gb_env
                    elbow_r_ang = 0.18
                    left_hand_release = gb_env
                elif ai_state == "LAUNCHED":
                    # Melee-style 3D Ballistic Launch -> Ground Bounce -> Tech-Roll Recovery!
                    lvx, lvy, lvz = ai_launch_vel if ai_launch_vel is not None else (0.0, 0.0, 0.0)
                    lvy -= 14.5 * sim_dt
                    ai_px += lvx * sim_dt
                    ai_pz += lvz * sim_dt
                    ai_launch_y += lvy * sim_dt
                    g_floor = terrain_h(ai_px, ai_pz) + 0.34
                    if ai_launch_y <= g_floor:
                        ai_launch_y = g_floor
                        if ai_launch_bounces == 0 and abs(lvy) > 2.2:
                            lvy = 3.7
                            lvx *= 0.62
                            lvz *= 0.62
                            ai_launch_bounces = 1
                            cam_shake = max(cam_shake, 0.24)
                            sfx_events.append(("bounce", i / FPS))
                            shockwaves.append({
                                "pos": np.array([ai_px, g_floor - 0.28, ai_pz], dtype=np.float32),
                                "age": 0.0, "life": 0.36, "max_r": 2.1, "col": (0.98, 0.72, 0.94),
                            })
                            for _ in range(6):
                                dust_puffs.append({
                                    "pos": np.array([ai_px + float(rng.uniform(-0.25, 0.25)), g_floor + 0.05, ai_pz + float(rng.uniform(-0.25, 0.25))], dtype=np.float32),
                                    "vel": np.array([float(rng.uniform(-2.4, 2.4)), float(rng.uniform(0.6, 1.8)), float(rng.uniform(-2.4, 2.4))], dtype=np.float32),
                                    "age": 0.0, "life": 0.52,
                                })
                        else:
                            # Second landing -> snappy Melee tech-roll onto feet!
                            ai_launch_vel = None
                            ai_launch_bounces = 0
                            start_ai_move("ROLL")
                            invuln_timer = 0.55
                    if ai_state == "LAUNCHED":
                        ai_launch_vel = (lvx, lvy, lvz)
                        ai_start_pos = np.array([ai_px, ai_pz], dtype=np.float32)
                        py_off = max(0.28, (ai_launch_y - terrain_h(ai_px, ai_pz)))
                        rag_pitch = float(-0.75 - ai_timer * 3.8)
                        rag_roll = float(0.45 * np.sin(ai_timer * 7.0))
                        rag_flail = 1.0
                        left_hand_release = 1.0
                elif ai_state == "GRABBED":
                    # Synchronized 2-Skeleton Grab: parented directly to Ham-Bear's hand/jaw socket with frantic flailing!
                    if ai_grab_pos is not None:
                        ai_px = float(ai_grab_pos[0])
                        ai_pz = float(ai_grab_pos[2])
                        py_off = max(0.35, float(ai_grab_pos[1]) - terrain_h(ai_px, ai_pz) - 0.35)
                    ai_start_pos = np.array([ai_px, ai_pz], dtype=np.float32)
                    rag_pitch = 0.42 + 0.25 * float(np.sin(t * 28.0))
                    rag_roll = 0.38 * float(np.cos(t * 24.0))
                    rag_flail = 1.0
                    left_hand_release = 1.0
                    foot_lunge = True
                    leg_l_ang = 0.45 * float(np.sin(t * 32.0))
                    leg_r_ang = -0.45 * float(np.sin(t * 32.0))
                    knee_l_ang = 0.95
                    knee_r_ang = 0.95
                elif ai_state == "DODGE_BACK":
                    sword_swing_ang, sword_yaw_ang, sword_roll_ang = REST_SWING, REST_YAW, REST_ROLL
                    elbow_r_ang = REST_ELBOW
                    foot_lunge = True
                    # Dramatic Hip-Led Split-Stride Backstep (invisible string pulling tailbone back into a Mario 64 C-curve!):
                    # 1) Rear-foot reach & tailbone tuck -> 2) Hip-led C-curve launch -> 3) Rear-foot catch -> 4) Front-foot pull-in & settle!
                    if u_m < 0.22:
                        cu = u_m / 0.22
                        b_dist = 0.22 * (cu ** 1.4)
                        py_off = 0.62 - 0.11 * cu
                        pelvis_pitch = -0.36 * cu
                        torso_lean = 0.62 * cu
                        waist_z_off = 0.04 * cu
                        torso_twist = REST_TWIST - 0.22 * cu
                        sh_l_z, sh_r_z = -0.06 * cu, 0.05 * cu
                        sh_l_y, sh_r_y = 0.02 * cu, -0.01 * cu
                        wrist_pitch = -0.08 * cu
                        leg_l_ang, knee_l_ang = 0.58 * cu, 0.22 + 0.48 * cu
                        leg_r_ang, knee_r_ang = -0.32 * cu, 0.22 + 0.68 * cu
                    elif u_m < 0.56:
                        su = (u_m - 0.22) / 0.34
                        s_ease = 1.0 - (1.0 - su) ** 1.75
                        c_arc = np.sin(su * np.pi)
                        b_dist = 0.22 + 1.56 * s_ease
                        py_off = 0.51 + 0.16 * c_arc             # Low, skimming ground-hugging stride!
                        pelvis_pitch = -0.36 - 0.54 * c_arc      # -0.90 tailbone yanked sharply backward!
                        torso_lean = 0.62 + 0.84 * c_arc         # +1.46 upper torso arches dramatically forward (scared-cat C-curve!)
                        waist_z_off = 0.04 + 0.06 * c_arc        # +0.10 hips visually lead behind chest!
                        torso_twist = REST_TWIST - 0.22 - 0.12 * su
                        sword_swing_ang = REST_SWING + 0.36 * c_arc  # blade trails forward slightly, opening back silhouette!
                        sh_l_z = 0.08 * c_arc
                        sh_r_z = 0.05 * c_arc - 0.11 * su
                        sh_l_y = 0.02 - 0.01 * su
                        sh_r_y = -0.01 + 0.045 * c_arc
                        wrist_pitch = -0.08 - 0.16 * c_arc
                        leg_l_ang = 0.58 + 0.44 * su         # +1.02 rear leg reaching far back
                        knee_l_ang = 0.70 - 0.46 * su        # 0.24 extended back for landing
                        leg_r_ang = -0.32 - 0.50 * su        # -0.82 front push-off leg trailing forward
                        knee_r_ang = 0.90 - 0.72 * su        # 0.18 straight push-off
                    elif u_m < 0.78:
                        lu = (u_m - 0.56) / 0.22
                        l_ease = 1.0 - (1.0 - lu) ** 1.8
                        b_dist = 1.78 + 0.34 * l_ease
                        py_off = 0.51 - 0.08 * np.sin(lu * np.pi)
                        pelvis_pitch = -0.36 * (1.0 - 0.55 * l_ease)
                        torso_lean = 0.62 - 0.24 * l_ease + 0.06 * np.sin(lu * np.pi)
                        waist_z_off = 0.04 * (1.0 - 0.5 * l_ease)
                        torso_twist = REST_TWIST - 0.34 * (1.0 - 0.5 * l_ease)
                        sh_l_z = 0.05 * (1.0 - 0.4 * l_ease)
                        sh_r_z = -0.11 + 0.04 * l_ease
                        sh_l_y = 0.01 * (1.0 - l_ease)
                        sh_r_y = -0.025 * np.sin(lu * np.pi)
                        wrist_pitch = -0.08 + 0.16 * np.sin(lu * np.pi)
                        leg_l_ang = 1.02 - 0.42 * l_ease     # +0.60 rear foot plants first & absorbs
                        knee_l_ang = 0.24 + 0.64 * l_ease    # 0.88 rear knee bends to catch momentum
                        leg_r_ang = -0.82 + 0.38 * l_ease    # -0.44 front leg starts sweeping back
                        knee_r_ang = 0.18 + 0.58 * l_ease    # 0.76
                    else:
                        ru = (u_m - 0.78) / 0.22
                        rs = ru * ru * (3.0 - 2.0 * ru)
                        b_dist = 2.12 + 0.03 * rs
                        py_off = 0.51 + 0.11 * rs
                        pelvis_pitch = -0.162 * (1.0 - rs)
                        torso_lean = 0.38 * (1.0 - rs)
                        waist_z_off = 0.02 * (1.0 - rs)
                        torso_twist = REST_TWIST - 0.17 * (1.0 - rs)
                        sh_l_z, sh_r_z = 0.03 * (1.0 - rs), -0.07 * (1.0 - rs)
                        sh_l_y, sh_r_y = 0.0, 0.0
                        wrist_pitch = -0.08 * (1.0 - rs)
                        leg_l_ang = 0.60 * (1.0 - rs)
                        knee_l_ang = 0.88 * (1.0 - rs) + 0.22 * rs
                        leg_r_ang = -0.44 * (1.0 - rs)
                        knee_r_ang = 0.76 * (1.0 - rs) + 0.22 * rs
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * b_dist)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * b_dist)
                elif ai_state == "ROLL":
                    is_rolling = True
                    foot_lunge = True
                    # Tight spherical Dark Souls shoulder-roll: curled spine + chin tuck + knees to chest + ground-parallel sword!
                    r_prog = 1.0 - (1.0 - u_m) ** 1.35
                    tuck = np.sin(u_m * np.pi)
                    ai_px = float(ai_start_pos[0] + ai_move_dir[0] * 2.45 * r_prog)
                    ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * 2.45 * r_prog)
                    rag_pitch       = r_prog * 2.0 * np.pi
                    torso_lean      = _heval(u_m, [(0.00, 0.00, 0.0), (0.35, 1.55, 0.0), (0.72, 1.00, 0.0), (1.00, 0.00, 0.0)])
                    pelvis_pitch    = _heval(u_m, [(0.00, 0.00, 0.0), (0.40,-0.32, 0.0), (1.00, 0.00, 0.0)])
                    waist_z_off     = 0.11 * tuck
                    head_pitch      = 0.62 * tuck
                    inv_c           = max(0.0, -np.cos(rag_pitch)) * max(0.0, 1.0 - u_m * 1.45)
                    py_off          = _heval(u_m, [(0.00, 0.62, 0.0), (0.35, 0.42, 0.0), (0.70, 0.28, 0.0), (1.00, 0.62, 0.0)]) + 0.16 * inv_c
                    rag_roll        = 0.24 * tuck
                    sh_l_z, sh_r_z  = 0.08 * tuck, 0.08 * tuck
                    sh_l_y, sh_r_y  = 0.04 * tuck, 0.04 * tuck
                    # Instant athletic spherical ball tuck by u=0.18 (no stiff forward dive!)
                    leg_l_ang       = _heval(u_m, [(0.00, 0.00, 0.0), (0.18,-1.75, 0.0), (0.48,-2.15, 0.0), (1.00, 0.00, 0.0)])
                    leg_r_ang       = _heval(u_m, [(0.00, 0.00, 0.0), (0.18,-1.68, 0.0), (0.48,-2.05, 0.0), (1.00, 0.00, 0.0)])
                    knee_l_ang      = _heval(u_m, [(0.00, 0.22, 0.0), (0.18, 1.95, 0.0), (0.48, 2.35, 0.0), (1.00, 0.22, 0.0)])
                    knee_r_ang      = _heval(u_m, [(0.00, 0.22, 0.0), (0.18, 1.88, 0.0), (0.48, 2.28, 0.0), (1.00, 0.22, 0.0)])
                    # Sword stays cleanly on LEFT (+X) side pointing forward & snapped parallel to ground during roll!
                    tot_p           = rag_pitch + torso_lean + pelvis_pitch
                    sw_par          = 1.45 - tot_p
                    w_par           = np.sin(u_m * np.pi) ** 0.55
                    sword_swing_ang = REST_SWING * (1.0 - w_par) + sw_par * w_par
                    sword_yaw_ang   = REST_YAW * (1.0 - tuck) + 0.08 * tuck
                    sword_roll_ang  = REST_ROLL
                    elbow_r_ang     = REST_ELBOW * (1.0 - 0.60 * tuck) + 0.45 * (0.60 * tuck)
                    left_hand_release = _heval(u_m, [(0.00, 0.00, 0.0), (0.28, 1.00, 0.0), (0.72, 1.00, 0.0), (1.00, 0.00, 0.0)])
                elif ai_state == "ROLL_TO_SLASH":
                    # DS2 2H Greatsword Rolling Poke (matched to ds2 rolling.mov + IMG_4195.jpeg side stance):
                    # 1) Instant-tuck spherical forward roll grounded cleanly on dirt (zero dive, zero exit air gap!)
                    # 2) Exits into WIDE SIDEWAYS INLINE STANCE facing right (spin_yaw=-1.35, head_yaw=+1.15 on target!),
                    #    upright centered torso, weight shifted BACK onto rear leg, both hands coiled on right hip!
                    # 3) Weight shifts FORWARD onto bent front leg -> upright centered poke FORWARD & SLIGHTLY UP (both arms 100% visible!)
                    # 4) Slow, controlled turn back & rest onto shoulder!
                    if u_m < 0.34:
                        is_rolling = True
                        foot_lunge = True
                        ru = u_m / 0.34
                        r_prog = 1.0 - (1.0 - ru) ** 1.35
                        tuck = np.sin(ru * np.pi)
                        ai_px = float(ai_start_pos[0] + ai_move_dir[0] * 2.05 * r_prog)
                        ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * 2.05 * r_prog)
                        rag_pitch       = r_prog * 2.0 * np.pi
                        torso_lean      = _heval(ru, [(0.00, 0.00, 0.0), (0.30, 1.55, 0.0), (0.70, 1.05, 0.0), (1.00, 0.42,-0.5)])
                        pelvis_pitch    = _heval(ru, [(0.00, 0.00, 0.0), (0.35,-0.32, 0.0), (1.00,-0.04, 0.0)])
                        torso_twist     = _heval(ru, [(0.00, REST_TWIST, 0.0), (0.68, 0.00, 0.0), (1.00,-0.16,-0.5)])
                        waist_z_off     = _heval(ru, [(0.00, 0.00, 0.0), (0.45, 0.11, 0.0), (1.00, 0.04, 0.0)])
                        head_pitch      = _heval(ru, [(0.00, 0.00, 0.0), (0.45, 0.62, 0.0), (1.00,-0.10, 0.0)])
                        # Begin turning into the wide sideways stance DURING roll exit so there is ZERO upright pause!
                        spin_yaw        = _heval(ru, [(0.00, 0.00, 0.0), (0.68, 0.00, 0.0), (1.00,-0.58,-1.8)])
                        head_yaw        = _heval(ru, [(0.00, 0.00, 0.0), (0.68, 0.00, 0.0), (1.00, 0.52, 1.6)])
                        inv_c           = max(0.0, -np.cos(rag_pitch)) * max(0.0, 1.0 - ru * 1.45)
                        py_off          = _heval(ru, [(0.00, 0.62, 0.0), (0.35, 0.38, 0.0), (0.72, 0.24, 0.0), (1.00, 0.41, 0.15)]) + 0.16 * inv_c
                        rag_roll        = _heval(ru, [(0.00, 0.00, 0.0), (0.45, 0.24, 0.0), (1.00, 0.12, 0.25)])
                        sh_l_z, sh_r_z  = 0.08 * tuck, 0.08 * tuck
                        sh_l_y, sh_r_y  = 0.04 * tuck, 0.04 * tuck
                        # Instant athletic tuck by ru=0.18 -> unrolls directly into LOW, WIDE sideways crouched stance!
                        leg_l_ang       = _heval(ru, [(0.00, 0.00, 0.0), (0.18,-1.75, 0.0), (0.45,-2.15, 0.0), (0.75,-1.55, 1.8), (1.00,-0.88, 0.8)])
                        leg_r_ang       = _heval(ru, [(0.00, 0.00, 0.0), (0.18,-1.68, 0.0), (0.45,-2.05, 0.0), (0.75,-1.40, 1.8), (1.00,-0.74, 0.8)])
                        leg_l_roll      = _heval(ru, [(0.00, 0.00, 0.0), (0.68, 0.00, 0.0), (1.00,-0.18,-0.5)])
                        leg_r_roll      = _heval(ru, [(0.00, 0.00, 0.0), (0.68, 0.00, 0.0), (1.00, 0.20, 0.5)])
                        knee_l_ang      = _heval(ru, [(0.00, 0.22, 0.0), (0.18, 1.95, 0.0), (0.45, 2.35, 0.0), (0.75, 1.95,-1.2), (1.00, 1.48,-0.7)])
                        knee_r_ang      = _heval(ru, [(0.00, 0.22, 0.0), (0.18, 1.88, 0.0), (0.45, 2.28, 0.0), (0.75, 1.80,-1.2), (1.00, 1.24,-1.0)])
                        # Sword stays cleanly outside LEFT (+X) side pointing forward & ground-clamped, then smoothly tracks across
                        tot_p           = rag_pitch + torso_lean + pelvis_pitch
                        sw_tgt          = 1.41 - tot_p
                        w_in            = min(1.0, ru / 0.20)
                        w_in            = w_in * w_in * (3.0 - 2.0 * w_in)
                        sword_swing_ang = REST_SWING * (1.0 - w_in) + sw_tgt * w_in
                        sword_yaw_ang   = _heval(ru, [(0.00, REST_YAW, 0.0), (0.40, 0.08, 0.0), (0.72, 0.08, 0.0), (1.00, 0.00,-1.2)])
                        sword_roll_ang  = _heval(ru, [(0.00, REST_ROLL, 0.0), (0.45, 0.20, 0.0), (1.00, 0.20, 0.0)])
                        elbow_r_ang     = _heval(ru, [(0.00, REST_ELBOW, 0.0), (0.30, 0.45, 0.0), (0.72, 0.45, 0.0), (1.00, 0.65, 0.8)])
                        wrist_pitch     = _heval(ru, [(0.00, 0.00, 0.0), (0.72, 0.00, 0.0), (1.00, 0.85, 1.4)])
                        wrist_roll      = _heval(ru, [(0.00, 0.00, 0.0), (0.72, 0.00, 0.0), (1.00,-0.45,-2.5)])
                        left_hand_release = _heval(ru, [(0.00, 0.00, 0.0), (0.30, 1.00, 0.0), (0.72, 1.00, 0.0), (1.00, 0.35,-2.5)])
                    else:
                        hu = (u_m - 0.34) / 0.66
                        foot_lunge = True
                        base_d = 2.05
                        left_hand_release = _heval(hu, [(0.00, 0.35,-2.5), (0.10, 0.00, 0.0), (1.00, 0.00, 0.0)])
                        # Seamless LOW flow from roll exit -> MAX arm+torso+sword pullback (w_sb.z=-0.30, dir=+1.00 Z),
                        # then explosive UNCOIL & railgun forward-upward poke (+2.3u total forward sword travel)!
                        step_d       = base_d + _heval(hu, [(0.00, 0.00, 1.0), (0.35,-0.26, 0.0), (0.52, 0.98, 0.4), (0.68, 1.04, 0.0), (1.00, 0.86, 0.0)])
                        spin_yaw     = _heval(hu, [(0.00,-0.58,-1.8), (0.35,-1.32, 0.0), (0.52,-0.88, 0.0), (0.68,-0.82, 0.0), (1.00, 0.00, 0.0)])
                        head_yaw     = _heval(hu, [(0.00, 0.52, 1.6), (0.35, 1.15, 0.0), (0.52, 0.78, 0.0), (0.68, 0.72, 0.0), (1.00, 0.00, 0.0)])
                        py_off       = _heval(hu, [(0.00, 0.41, 0.15), (0.35, 0.46, 0.0), (0.52, 0.49, 0.0), (0.68, 0.51, 0.0), (1.00, 0.62, 0.0)])
                        pelvis_pitch = _heval(hu, [(0.00,-0.04, 0.0), (0.35, 0.02, 0.0), (0.52,-0.02, 0.0), (0.68,-0.02, 0.0), (1.00, 0.00, 0.0)])
                        pelvis_roll  = _heval(hu, [(0.00, 0.06, 0.2), (0.35, 0.18, 0.0), (0.52,-0.10, 0.0), (0.68,-0.08, 0.0), (1.00, 0.00, 0.0)])
                        waist_z_off  = _heval(hu, [(0.00, 0.04, 0.0), (0.35, 0.04, 0.0), (0.52, 0.04, 0.0), (0.68, 0.03, 0.0), (1.00, 0.00, 0.0)])
                        head_pitch   = _heval(hu, [(0.00,-0.10, 0.0), (0.35,-0.16, 0.0), (0.52,-0.08, 0.0), (0.68,-0.06, 0.0), (1.00, 0.00, 0.0)])
                        # Dramatic torso coil (stays low from 0.42 -> 0.28 hunched & loaded back) -> explosive uncoil into thrust!
                        torso_lean   = _heval(hu, [(0.00, 0.42,-0.5), (0.35, 0.28, 0.0), (0.52, 0.12, 0.0), (0.68, 0.10, 0.0), (1.00, 0.00, 0.0)])
                        torso_twist  = _heval(hu, [(0.00,-0.16,-0.5), (0.35,-0.46, 0.0), (0.52, 0.46, 0.0), (0.68, 0.40, 0.0), (1.00, REST_TWIST, 0.0)])
                        rag_roll     = _heval(hu, [(0.00, 0.12, 0.25), (0.35, 0.28, 0.0), (0.52,-0.16, 0.0), (0.68,-0.13, 0.0), (1.00, 0.00, 0.0)])
                        sh_l_z       = _heval(hu, [(0.00, 0.02, 0.0), (0.35, 0.06, 0.0), (0.52, 0.08, 0.0), (1.00, 0.00, 0.0)])
                        sh_r_z       = _heval(hu, [(0.00, 0.04, 0.0), (0.35, 0.08, 0.0), (0.52, 0.10, 0.0), (1.00, 0.00, 0.0)])
                        sh_l_y       = _heval(hu, [(0.00, 0.00, 0.0), (0.35, 0.02, 0.0), (0.52, 0.02, 0.0), (1.00, 0.00, 0.0)])
                        sh_r_y       = _heval(hu, [(0.00,-0.02, 0.0), (0.35,-0.04, 0.0), (0.52, 0.04, 0.0), (1.00, 0.00, 0.0)])
                        # Sakurai charge tremor at max right-side coil + Captain Falcon back-leg recoil jiggle on thrust lock-out!
                        _p_chg = float(np.clip((hu - 0.20) / 0.14, 0.0, 1.0)) * float(np.clip((0.36 - hu) / 0.03, 0.0, 1.0)) * float(np.sin(t * 76.0))
                        _p_jig = (float(np.exp(-12.0 * (hu - 0.52))) * float(np.sin((hu - 0.52) * 85.0)) * float(np.clip((0.74 - hu) / 0.06, 0.0, 1.0))) if hu > 0.52 else 0.0
                        # Deep bent knees, BOTH feet planted flat on ground continuously from roll exit -> coil -> poke!
                        leg_l_ang    = _heval(hu, [(0.00,-0.88, 0.8), (0.35,-0.68, 0.0), (0.52,-0.25, 0.0), (0.68,-0.22, 0.0), (1.00, 0.00, 0.0)]) + 0.14 * _p_jig
                        leg_r_ang    = _heval(hu, [(0.00,-0.74, 0.8), (0.35,-0.46, 0.0), (0.52,-0.65, 0.0), (0.68,-0.58, 0.0), (1.00, 0.00, 0.0)]) - 0.06 * _p_jig
                        leg_l_roll   = _heval(hu, [(0.00,-0.18,-0.5), (0.35,-0.34, 0.0), (0.52,-0.36, 0.0), (0.68,-0.34, 0.0), (1.00, 0.00, 0.0)])
                        leg_r_roll   = _heval(hu, [(0.00, 0.20, 0.5), (0.35, 0.36, 0.0), (0.52, 0.34, 0.0), (0.68, 0.32, 0.0), (1.00, 0.00, 0.0)])
                        knee_l_ang   = _heval(hu, [(0.00, 1.48,-0.7), (0.35, 1.24, 0.0), (0.52, 0.48, 0.0), (0.68, 0.45, 0.0), (1.00, 0.22, 0.0)]) + 0.18 * abs(_p_jig)
                        knee_r_ang   = _heval(hu, [(0.00, 1.24,-1.0), (0.35, 0.78, 0.0), (0.52, 1.10, 0.0), (0.68, 1.02, 0.0), (1.00, 0.22, 0.0)]) + 0.10 * _p_jig
                        # Max arm+sword pullback beside rear hip (-0.72 yaw, -2.55 wrist_roll -> aimed 100% straight +Z),
                        # then explosive railgun thrust forward + slightly up!
                        sword_swing_ang = _heval(hu, [(0.00, 0.52, 0.0), (0.35, 0.25, 0.0), (0.52,-0.12, 0.0), (0.68,-0.08, 0.0), (1.00, REST_SWING, 0.0)]) + 0.04 * _p_chg + 0.04 * _p_jig
                        sword_yaw_ang   = _heval(hu, [(0.00, 0.00,-1.2), (0.35,-0.72, 0.0), (0.52, 0.46, 0.0), (0.68, 0.42, 0.0), (1.00, REST_YAW, 0.0)]) + 0.04 * _p_chg
                        sword_roll_ang  = _heval(hu, [(0.00, 0.20, 0.0), (0.35, 0.15, 0.0), (0.52, 0.15, 0.0), (0.68, 0.15, 0.0), (1.00, REST_ROLL, 0.0)])
                        sword_thrust_z  = 0.0
                        elbow_r_ang     = _heval(hu, [(0.00, 0.65, 0.8), (0.35, 1.15, 0.0), (0.52, 0.05, 0.0), (0.68, 0.06, 0.0), (1.00, REST_ELBOW, 0.0)])
                        wrist_pitch     = _heval(hu, [(0.00, 0.85, 1.4), (0.35, 1.65, 0.0), (0.52, 0.82, 0.0), (0.68, 0.76, 0.0), (1.00, 0.00, 0.0)])
                        wrist_roll      = _heval(hu, [(0.00,-0.45,-2.5), (0.35,-2.55, 0.0), (0.52, 0.00, 0.0), (0.68, 0.00, 0.0), (1.00, 0.00, 0.0)])
                        if 0.35 < hu < 0.60:
                            show_slash = True
                        if 0.42 < hu < 0.56:
                            cam_shake = max(cam_shake, 0.18)
                        ai_px = float(ai_start_pos[0] + ai_move_dir[0] * step_d)
                        ai_pz = float(ai_start_pos[1] + ai_move_dir[1] * step_d)

                # Hit detection during active slash (legacy forest mobs; Ham-Bear uses exact 3D swept blade capsule below!)
                if show_slash and not ai_hit_done:
                    is_hvy_atk = ai_state in HEAVY_ATTACK_STATES
                    atk_dmg = equipped_weapon["heavy_dmg"] if is_hvy_atk else equipped_weapon["light_dmg"]
                    atk_poise = equipped_weapon["heavy_poise_dmg"] if is_hvy_atk else equipped_weapon["light_poise_dmg"]
                    atk_reach = equipped_weapon["poke_reach"] if ai_state == "ROLL_TO_SLASH" else (equipped_weapon["reach"] + (0.25 if ai_state in ("HEAVY_VERTICAL", "HEAVY_HORIZONTAL", "RUNNING_ATTACK") else 0.0))
                    for ck in layer_cakes:
                        if ck["state"] not in ("DYING", "DEAD") and np.hypot(ck["x"] - ai_px, ck["z"] - ai_pz) < (atk_reach + 0.35):
                            ck["hp"] -= atk_dmg
                            ck["poise"] -= atk_poise
                            ck["emissive"] = 0.95
                            ai_hit_done = True
                            cam_shake = max(cam_shake, 0.18 if is_hvy_atk else 0.10)
                            for _ in range(8):
                                blood_puffs.append({
                                    "pos": np.array([ck["x"] + float(rng.uniform(-0.35, 0.35)), ck["y"] + 0.8, ck["z"] + float(rng.uniform(-0.35, 0.35))], dtype=np.float32),
                                    "vel": np.array([float(rng.uniform(-1.6, 1.6)), float(rng.uniform(0.8, 2.3)), float(rng.uniform(-1.6, 1.6))], dtype=np.float32),
                                    "age": 0.0, "life": 0.50,
                                })
                            if ck["hp"] <= 0:
                                ck["state"] = "DYING"
                                ck["timer"] = 0.0
                            elif ck["poise"] <= 0.0:
                                ck["state"] = "FLINCH"
                                ck["timer"] = 0.0
                                ck["dur"] = 0.46
                                kx, kz = ck["x"] - ai_px, ck["z"] - ai_pz
                                kd = float(np.hypot(kx, kz)) + 1e-6
                                ck["knock_vx"], ck["knock_vz"] = (kx / kd) * 2.6, (kz / kd) * 2.6
                            break
                if show_slash and not ai_hit_done:
                    is_hvy_atk = ai_state in HEAVY_ATTACK_STATES
                    atk_dmg = equipped_weapon["heavy_dmg"] if is_hvy_atk else equipped_weapon["light_dmg"]
                    atk_poise = equipped_weapon["heavy_poise_dmg"] if is_hvy_atk else equipped_weapon["light_poise_dmg"]
                    atk_reach = equipped_weapon["poke_reach"] if ai_state == "ROLL_TO_SLASH" else (equipped_weapon["reach"] + (0.25 if ai_state in ("HEAVY_VERTICAL", "HEAVY_HORIZONTAL", "RUNNING_ATTACK") else 0.0))
                    for bp in beard_papas:
                        if bp["state"] not in ("DYING", "DEAD", "HELI_RETREAT") and np.hypot(bp["x"] - ai_px, bp["z"] - ai_pz) < (atk_reach + 0.10):
                            bp["hp"] -= atk_dmg
                            bp["poise"] -= atk_poise
                            bp["emissive"] = 0.95
                            ai_hit_done = True
                            cam_shake = max(cam_shake, 0.14 if is_hvy_atk else 0.08)
                            for _ in range(6):
                                blood_puffs.append({
                                    "pos": np.array([bp["x"] + float(rng.uniform(-0.2, 0.2)), bp["y"] + 0.7, bp["z"] + float(rng.uniform(-0.2, 0.2))], dtype=np.float32),
                                    "vel": np.array([float(rng.uniform(-1.5, 1.5)), float(rng.uniform(0.8, 2.2)), float(rng.uniform(-1.5, 1.5))], dtype=np.float32),
                                    "age": 0.0, "life": 0.45,
                                })
                            if bp["hp"] <= 0:
                                bp["state"] = "DYING"
                                bp["timer"] = 0.0
                            elif bp["poise"] <= 0.0:
                                bp["state"] = "FLINCH"
                                bp["timer"] = 0.0
                                bp["dur"] = 0.42
                                kx, kz = bp["x"] - ai_px, bp["z"] - ai_pz
                                kd = float(np.hypot(kx, kz)) + 1e-6
                                bp["knock_vx"], bp["knock_vz"] = (kx / kd) * 4.5, (kz / kd) * 4.5
                            break
                if show_slash and not ai_hit_done:
                    is_hvy_atk = ai_state in HEAVY_ATTACK_STATES
                    atk_dmg = equipped_weapon["heavy_dmg"] if is_hvy_atk else equipped_weapon["light_dmg"]
                    atk_poise = equipped_weapon["heavy_poise_dmg"] if is_hvy_atk else equipped_weapon["light_poise_dmg"]
                    atk_reach = equipped_weapon["poke_reach"] if ai_state == "ROLL_TO_SLASH" else (equipped_weapon["reach"] + (0.25 if ai_state in ("HEAVY_VERTICAL", "HEAVY_HORIZONTAL", "RUNNING_ATTACK") else 0.0))
                    for s in stigs:
                        if s["state"] not in ("DYING", "DEAD") and np.hypot(s["x"] - ai_px, s["z"] - ai_pz) < (atk_reach + 0.15):
                            s["hp"] -= atk_dmg
                            s["poise"] -= atk_poise
                            s["emissive"] = 0.95
                            ai_hit_done = True
                            cam_shake = max(cam_shake, 0.16 if is_hvy_atk else 0.09)
                            for _ in range(7):
                                blood_puffs.append({
                                    "pos": np.array([s["x"] + float(rng.uniform(-0.25, 0.25)), s["y"] + 0.7, s["z"] + float(rng.uniform(-0.25, 0.25))], dtype=np.float32),
                                    "vel": np.array([float(rng.uniform(-1.5, 1.5)), float(rng.uniform(0.8, 2.2)), float(rng.uniform(-1.5, 1.5))], dtype=np.float32),
                                    "age": 0.0, "life": 0.48,
                                })
                            if s["hp"] <= 0:
                                s["state"] = "DYING"
                                s["timer"] = 0.0
                            elif s["poise"] <= 0.0:
                                s["state"] = "FLINCH"
                                s["timer"] = 0.0
                                s["dur"] = 0.50
                            break
                if show_slash and not ai_hit_done:
                    is_hvy_atk = ai_state in HEAVY_ATTACK_STATES
                    atk_dmg = equipped_weapon["heavy_dmg"] if is_hvy_atk else equipped_weapon["light_dmg"]
                    atk_poise = equipped_weapon["heavy_poise_dmg"] if is_hvy_atk else equipped_weapon["light_poise_dmg"]
                    atk_reach = equipped_weapon["poke_reach"] if ai_state == "ROLL_TO_SLASH" else (equipped_weapon["reach"] + (0.25 if ai_state in ("HEAVY_VERTICAL", "HEAVY_HORIZONTAL", "RUNNING_ATTACK") else 0.0))
                    for e in living:
                        if np.hypot(e["x"] - ai_px, e["z"] - ai_pz) < atk_reach:
                            e["hp"] -= atk_dmg
                            e["poise"] -= atk_poise
                            e["emissive"] = 0.9
                            ai_hit_done = True
                            cam_shake = max(cam_shake, 0.16 if is_hvy_atk else 0.09)
                            for _ in range(7):
                                blood_puffs.append({
                                    "pos": np.array([e["x"] + float(rng.uniform(-0.25, 0.25)), e["y"] + 0.2, e["z"] + float(rng.uniform(-0.25, 0.25))], dtype=np.float32),
                                    "vel": np.array([float(rng.uniform(-1.5, 1.5)), float(rng.uniform(0.8, 2.2)), float(rng.uniform(-1.5, 1.5))], dtype=np.float32),
                                    "age": 0.0, "life": 0.48,
                                })
                            if e["hp"] <= 0:
                                e["state"] = "DYING"
                                e["timer"] = 0.0
                                e["flinch_pitch"] = 0.0
                                e["flinch_roll"] = 0.0
                            elif e["poise"] <= 0.0:
                                e["state"] = "FLINCH"
                                e["timer"] = 0.0
                                e["dur"] = 0.44
                                kx, kz = e["x"] - ai_px, e["z"] - ai_pz
                                kd = float(np.hypot(kx, kz)) + 1e-6
                                e["knock_vx"] = (kx / kd) * 5.2
                                e["knock_vz"] = (kz / kd) * 5.2
                            break

                # Transition to next AI move when current move completes
                if ai_timer >= ai_dur:
                    was_atk = ai_state in ALL_ATTACK_STATES
                    if ai_state in ("DODGE_LEFT", "DODGE_RIGHT", "DODGE_BACK", "ROLL"):
                        land_squash_timer = 0.22
                    if was_atk:
                        atk_cd = 0.35
                    if move_idx < len(scripted_opening):
                        start_ai_move(scripted_opening[move_idx])
                        move_idx += 1
                    elif was_atk and not MOVESET_DEMO:
                        # Hit-and-run: cleanly disengage back to perimeter after every strike!
                        ai_state = "DISENGAGE"
                        ai_timer = 0.0
                        ai_dur = 0.72 if mob_pressure else 0.42
                    else:
                        ai_state = "APPROACH"
                        ai_timer = 0.0

            # --- Full Collision Detection & Resolution ---
            # 1) Enemy <-> Enemy separation
            for idx_a in range(len(enemies)):
                ea = enemies[idx_a]
                if ea["state"] in ("DYING", "DEAD"):
                    continue
                for idx_b in range(idx_a + 1, len(enemies)):
                    eb = enemies[idx_b]
                    if eb["state"] in ("DYING", "DEAD"):
                        continue
                    dx_ab, dz_ab = eb["x"] - ea["x"], eb["z"] - ea["z"]
                    d_ab = float(np.hypot(dx_ab, dz_ab))
                    min_ee = 1.42
                    if 1e-5 < d_ab < min_ee:
                        push = 0.5 * (min_ee - d_ab) / d_ab
                        ea["x"] -= dx_ab * push
                        ea["z"] -= dz_ab * push
                        eb["x"] += dx_ab * push
                        eb["z"] += dz_ab * push

            # 2) Player <-> Living Enemy separation (prevents clipping during slashes/rolls/lunges!)
            for e in enemies:
                if e["state"] in ("DYING", "DEAD"):
                    continue
                dx_pe, dz_pe = ai_px - e["x"], ai_pz - e["z"]
                d_pe = float(np.hypot(dx_pe, dz_pe))
                min_pe = 1.36
                if d_pe < min_pe:
                    if d_pe < 1e-5:
                        dx_pe, dz_pe, d_pe = 1.0, 0.0, 1.0
                    overlap = min_pe - d_pe
                    nx_pe, nz_pe = dx_pe / d_pe, dz_pe / d_pe
                    # Push 60% player, 40% enemy & keep ai_start_pos synced so ease curves dont snap back!
                    cx_p, cz_p = nx_pe * overlap * 0.60, nz_pe * overlap * 0.60
                    ai_px += cx_p
                    ai_pz += cz_p
                    ai_start_pos[0] += cx_p
                    ai_start_pos[1] += cz_p
                    e["x"] -= nx_pe * overlap * 0.40
                    e["z"] -= nz_pe * overlap * 0.40

            # 3) Tree trunk collision for Player & Enemies
            old_px_t, old_pz_t = ai_px, ai_pz
            ai_px, ai_pz = push_out_of_trees(ai_px, ai_pz, radius=0.52)
            ai_start_pos[0] += (ai_px - old_px_t)
            ai_start_pos[1] += (ai_pz - old_pz_t)
            for e in enemies:
                if e["state"] not in ("DYING", "DEAD"):
                    e["x"], e["z"] = push_out_of_trees(e["x"], e["z"], radius=0.68)

            px, pz, yaw = ai_px, ai_pz, ai_yaw
            py = terrain_h(px, pz) + py_off * 1.38
            navi_pos = (px - 0.55 + np.sin(t * 3.1) * 0.12, py + 1.48 + np.sin(t * 4.5) * 0.14, pz - 0.25)
            # --- Stateless Weighted-Interest Lock-On Camera (Dark Souls / Zelda style, zero FSM!) ---
            w_sum = 0.0
            ix_sum, iy_sum, iz_sum = 0.0, 0.0, 0.0
            if target_e is not None:
                w_t = 1.15
                ix_sum += target_e["x"] * w_t
                iy_sum += (terrain_h(target_e["x"], target_e["z"]) + 0.65) * w_t
                iz_sum += target_e["z"] * w_t
                w_sum += w_t
            # Pull camera attention toward charging/rolling mr_stig (just like a player nudging the right stick!)
            for s in stigs:
                if s["state"] in ("DYING", "DEAD"):
                    continue
                ds_cam = float(np.hypot(s["x"] - px, s["z"] - pz))
                if s["state"] in ("CHARGE", "ROLL") and ds_cam < 15.0:
                    w_s = 1.45 * max(0.35, 1.0 - ds_cam / 18.0)
                    ix_sum += s["x"] * w_s
                    iy_sum += (terrain_h(s["x"], s["z"]) + 0.85) * w_s
                    iz_sum += s["z"] * w_s
                    w_sum += w_s
                elif ds_cam < 11.0:
                    w_s = 0.45 * max(0.2, 1.0 - ds_cam / 12.0)
                    ix_sum += s["x"] * w_s
                    iy_sum += (terrain_h(s["x"], s["z"]) + 0.85) * w_s
                    iz_sum += s["z"] * w_s
                    w_sum += w_s
            # Subtle framing weight for other nearby Crumbins so mobs stay in view
            for e in living:
                if e is target_e:
                    continue
                de_cam = float(np.hypot(e["x"] - px, e["z"] - pz))
                if de_cam < 6.5:
                    w_o = 0.28 * (1.0 - de_cam / 6.5)
                    ix_sum += e["x"] * w_o
                    iy_sum += (terrain_h(e["x"], e["z"]) + 0.65) * w_o
                    iz_sum += e["z"] * w_o
                    w_sum += w_o

            if w_sum > 1e-4:
                ix, iy, iz = ix_sum / w_sum, iy_sum / w_sum, iz_sum / w_sum
                des_cam_yaw = float(np.arctan2(ix - px, iz - pz))
                interest_dist = float(np.hypot(ix - px, iz - pz))
            else:
                ix, iy, iz = px + np.sin(yaw) * 3.0, py + 0.65, pz + np.cos(yaw) * 3.0
                des_cam_yaw = float(yaw)
                interest_dist = 3.0

            if cam_yaw_s is None:
                cam_yaw_s = des_cam_yaw
            else:
                # Smooth, human-like angular-velocity-capped tracking (never whip-snaps on target switch)
                dyaw = (des_cam_yaw - cam_yaw_s + np.pi) % (2.0 * np.pi) - np.pi
                max_step = 2.35 * dt_p
                step_yaw = float(np.clip(dyaw * 0.10, -max_step, max_step))
                cam_yaw_s += step_yaw

            # Gently pull back slightly when tracking a wide fight or charging Stig
            has_stig_threat = any(s["state"] in ("CHARGE", "ROLL") and np.hypot(s["x"] - px, s["z"] - pz) < 14.0 for s in stigs)
            des_dist = float(np.clip(5.25 + max(0.0, interest_dist - 3.2) * 0.22 + (0.65 if has_stig_threat else 0.0), 5.25, 6.45))
            cam_dist_s += (des_dist - cam_dist_s) * 0.06

            cfx, cfz = float(np.sin(cam_yaw_s)), float(np.cos(cam_yaw_s))
            # Higher over-the-right-shoulder Dark Souls camera angled down at the ground for crystal-clear spacing!
            shoulder_off = 0.88
            eye_x = px - cfx * cam_dist_s + (-cfz) * shoulder_off
            eye_z = pz - cfz * cam_dist_s + (cfx) * shoulder_off
            eye_y = max(py + 3.35, terrain_h(eye_x, eye_z) + 1.65)
            des_eye = np.array([eye_x, eye_y, eye_z], dtype=np.float32)

            # Angle gaze downward toward the ground between Mr. Teehee and her target so spacing reads clearly!
            lx_vec, lz_vec = ix - px, iz - pz
            ld_vec = float(np.hypot(lx_vec, lz_vec)) + 1e-6
            look_mag = min(2.45, ld_vec * 0.40)
            des_tgt = np.array([
                px + (lx_vec / ld_vec) * look_mag,
                py + 0.36 + (iy - (py + 0.65)) * 0.20,
                pz + (lz_vec / ld_vec) * look_mag
            ], dtype=np.float32)
            if DEMO_FIGHT and generic_enemies:
                # Cinematic 3/4 duel camera with rate-limited orbit yaw so aerial dives (e.g. Mr. Minion heli) never whip the camera!
                hb0 = generic_enemies[0]
                sep = float(np.hypot(hb0["x"] - px, hb0["z"] - pz))
                raw_yaw = float(np.arctan2(hb0["x"] - px, hb0["z"] - pz))
                if duel_cam_yaw is None:
                    duel_cam_yaw = raw_yaw
                elif (not hb0.get("dying", False)) and sep >= 1.45:
                    _dy_c = (raw_yaw - duel_cam_yaw + np.pi) % (2.0 * np.pi) - np.pi
                    _max_rot = 1.15 * dt_p
                    duel_cam_yaw += float(np.clip(_dy_c, -_max_rot, _max_rot))
                duel_dir_x = float(np.sin(duel_cam_yaw))
                duel_dir_z = float(np.cos(duel_cam_yaw))
                if hb0.get("dying", False):
                    # Keep camera focused directly on the dying enemy so we clearly see its collapse & dissolution!
                    side_x = -duel_dir_z * 0.72 - duel_dir_x * 0.68
                    side_z =  duel_dir_x * 0.72 - duel_dir_z * 0.68
                    sn = float(np.hypot(side_x, side_z)) + 1e-6
                    side_x, side_z = side_x / sn, side_z / sn
                    d_cam = 4.65
                    eye_x = hb0["x"] + side_x * d_cam
                    eye_z = hb0["z"] + side_z * d_cam
                    _hy = terrain_h(hb0["x"], hb0["z"])
                    eye_y = max(_hy + 2.05, terrain_h(eye_x, eye_z) + 1.35)
                    des_eye = np.array([eye_x, eye_y, eye_z], dtype=np.float32)
                    des_tgt = np.array([hb0["x"], _hy + 0.55, hb0["z"]], dtype=np.float32)
                else:
                    # Keep Mr. Teehee framed in the foreground during long forest walk-ups (sep > 10m), blending to 50/50 duel framing as she closes in!
                    _w_e = float(np.clip(0.50 - max(0.0, sep - 9.0) * 0.032, 0.16, 0.50))
                    mx = (1.0 - _w_e) * px + _w_e * hb0["x"]
                    mz = (1.0 - _w_e) * pz + _w_e * hb0["z"]
                    my = (1.0 - _w_e) * py + _w_e * hb0["y"]
                    # Perpendicular side vector (slightly behind Teehee's right shoulder for awesome 3/4 duel angle)
                    side_x = -duel_dir_z * 0.88 - duel_dir_x * 0.48
                    side_z =  duel_dir_x * 0.88 - duel_dir_z * 0.48
                    sn = float(np.hypot(side_x, side_z)) + 1e-6
                    side_x, side_z = side_x / sn, side_z / sn
                    d_cam = float(np.clip(4.8 + min(sep, 11.0) * 0.48 - cam_zoom_punch * 1.55, 3.8, 8.2))
                    eye_x = mx + side_x * d_cam
                    eye_z = mz + side_z * d_cam
                    eye_y = max(my + 2.45 - cam_zoom_punch * 0.45, terrain_h(eye_x, eye_z) + 1.40)
                    des_eye = np.array([eye_x, eye_y, eye_z], dtype=np.float32)
                    des_tgt = np.array([mx, my + 0.55, mz], dtype=np.float32)
            elif MOVESET_DEMO:
                # Crisp 3/4 side-profile showcase camera so full body, feet, shoulder-rest, and sword arcs read 100% clearly!
                d_ang = 1.12 + 0.22 * np.sin(t * 0.38)
                des_eye = np.array([px + np.sin(d_ang) * 5.2, py + 2.10, pz + np.cos(d_ang) * 5.2], dtype=np.float32)
                des_tgt = np.array([px, py + 0.62, pz - 0.35], dtype=np.float32)

        if DEMO_BIG:
            bt_d = i / FPS
            show_player = False
            bg_x, bg_z, bg_yaw, bg_wph = 0.0, -22.2, np.pi, 0.0
            if bt_d < 2.4:
                bg_st, bg_u, demo_label, bg_ang, bg_wph = "WAVE_WALK", (bt_d % 1.0), "MR. BIG: CHUBBY DINO PLUSHIE", -0.50 + bt_d * 0.44, bt_d * 5.6
            elif bt_d < 6.4:
                bg_st, bg_u, demo_label, bg_ang = "WAVE_ZOOM_HEADBUTT", min(1.0, (bt_d - 2.4) / 3.45), "WAVE-ZOOM HEADBUTT!", -1.05
            elif bt_d < 9.0:
                bg_st, bg_u, demo_label, bg_ang = "CROWN_BONK_HOP", min(1.0, (bt_d - 6.4) / 2.15), "CHIBI: CROWN BONK HOP", -0.82
            elif bt_d < 11.2:
                bg_st, bg_u, demo_label, bg_ang = "BELLY_WADDLE_SLAP", min(1.0, (bt_d - 9.0) / 1.90), "CHIBI: BELLY WADDLE SLAP", -0.78
            elif bt_d < 14.0:
                bg_st, bg_u, demo_label, bg_ang = "WAVE_ZOOM_HEADBUTT", min(1.0, (bt_d - 11.2) / 2.65), "FRONT: WAVE-SWAY HEADBUTT!", -0.28
            else:
                bg_st, bg_u, demo_label, bg_ang = "ABYSS_MAW_GRAB", min(1.0, (bt_d - 14.0) / 2.95), "WORLD-TEAR MAW BITE!", -0.38
            bg_pose, bg_py_off, bg_step, bg_hit = eval_mr_big_pose(bg_st, bg_u, bg_wph, bt_d)
            bg_z -= bg_step * MR_BIG_RIG.root_scale
            bg_y = terrain_h(bg_x, bg_z) + bg_py_off * MR_BIG_RIG.height_scale
            big_demo_actor["state"], big_demo_actor["u"], big_demo_actor["hit_bone"] = bg_st, bg_u, bg_hit
            px, py, pz = bg_x, bg_y, bg_z
            navi_pos = (bg_x, bg_y - 50.0, bg_z)
            bg_dist = 4.35 if bg_st == "ABYSS_MAW_GRAB" else 4.9
            _bg_cam_y = max(bg_y, terrain_h(bg_x, bg_z) + 0.65)
            des_eye = np.array([bg_x + np.sin(bg_ang) * bg_dist, _bg_cam_y + 1.45, bg_z - np.cos(bg_ang) * bg_dist], dtype=np.float32)
            des_tgt = np.array([bg_x, _bg_cam_y + 0.62, bg_z], dtype=np.float32)

        if DEMO_MOLE:
            mt_m = i / FPS
            show_player = False
            ml_x, ml_z, ml_yaw, ml_wph = 0.0, -22.2, np.pi, 0.0
            mole_demo_actor["force_phase2"] = (mt_m >= 14.5)
            if mt_m < 2.4:
                ml_st, ml_u, demo_label, ml_ang, ml_wph = "STRUT_WALK", (mt_m % 1.0), "BOSS MR. MOLE: TWIN-BLADE TITAN", -0.45 + mt_m * 0.45, mt_m * 5.2
            elif mt_m < 5.0:
                ml_st, ml_u, demo_label, ml_ang = "SCISSOR_CLAP", min(1.0, (mt_m - 2.4) / 2.05), "RADAHN SCISSOR CLAP", -1.12
            elif mt_m < 7.8:
                ml_st, ml_u, demo_label, ml_ang = "PAIRED_FLURRY", min(1.0, (mt_m - 5.0) / 2.40), "MARTH x RADAHN: 4-HIT FLURRY", -0.82
            elif mt_m < 10.4:
                ml_st, ml_u, demo_label, ml_ang = "SPARKLE_DRAG", min(1.0, (mt_m - 7.8) / 2.20), "SPARKLE GROUND-DRAG UPPERCUT", -0.84
            elif mt_m < 13.2:
                ml_st, ml_u, demo_label, ml_ang = "BURROW_UPPERCUT", min(1.0, (mt_m - 10.4) / 2.55), "MONTY MOLE BURROW ERUPTION", -1.18
            elif mt_m < 15.8:
                ml_st, ml_u, demo_label, ml_ang = "FLEX_SHOCKWAVE", min(1.0, (mt_m - 13.2) / 2.00), "PHASE 2: MUSCULAR FLEX & HAM-BEARS!", -0.35
                if abs(mt_m - 13.98) < (0.55 / FPS):
                    sfx_events.append(("mole_hmph", mt_m))
            elif mt_m < 18.6:
                ml_st, ml_u, demo_label, ml_ang = "HAM_BITE_LASH", min(1.0, (mt_m - 15.8) / 2.15), "PHASE 2: HAM-BEAR TOP BITE LASH", -1.14
            else:
                ml_st, ml_u, demo_label, ml_ang = "HAM_KICK_VOLLEY", min(1.0, (mt_m - 18.6) / 2.20), "PHASE 2: HAM-BEAR BOTTOM KICK VOLLEY", -1.14
            ml_pose, ml_py_off, ml_step, ml_hit = eval_mr_mole_pose(ml_st, ml_u, ml_wph, mt_m)
            ml_z -= ml_step * MR_MOLE_RIG.root_scale
            ml_y = terrain_h(ml_x, ml_z) + ml_py_off * MR_MOLE_RIG.height_scale
            mole_demo_actor["state"], mole_demo_actor["u"], mole_demo_actor["hit_bone"] = ml_st, ml_u, ml_hit
            px, py, pz = ml_x, ml_y, ml_z
            navi_pos = (ml_x, ml_y - 50.0, ml_z)
            ml_dist = 7.4
            _ml_cam_y = max(ml_y, terrain_h(ml_x, ml_z) + 0.85)
            des_eye = np.array([ml_x + np.sin(ml_ang) * ml_dist, _ml_cam_y + 2.15, ml_z - np.cos(ml_ang) * ml_dist], dtype=np.float32)
            des_tgt = np.array([ml_x, _ml_cam_y + 1.05, ml_z], dtype=np.float32)

        if DEMO_WHIP or DEMO_SACK:
            ct_d = i / FPS
            show_player = False
            cw_x, cw_z, cw_yaw, cw_wph = 0.0, -22.2, np.pi, 0.0
            candle_demo_actor["force_frenzy"] = (ct_d >= 7.2) if DEMO_WHIP else (ct_d >= 6.5)
            if DEMO_WHIP:
                if ct_d < 2.0:
                    cw_st, cw_u, demo_label, cw_ang, cw_wph = "CREEP_WALK", (ct_d % 1.0), "CANDLE-WRAITH: FLAIL, WREATH & DEER", -0.45 + ct_d * 0.42, ct_d * 4.6
                elif ct_d < 4.6:
                    cw_st, cw_u, demo_label, cw_ang = "FLAIL_HELI_SWEEP", min(1.0, (ct_d - 2.0) / 2.20), "TILTED HELI-SPIN & PSYCHIC SWEEP", -1.12
                elif ct_d < 7.2:
                    cw_st, cw_u, demo_label, cw_ang = "FLAIL_WRECKING_SLAM", min(1.0, (ct_d - 4.6) / 2.30), "WINDMILL WRECKING-BALL SLAM", -1.24
                elif ct_d < 9.6:
                    cw_st, cw_u, demo_label, cw_ang = "WREATH_BOOMERANG", min(1.0, (ct_d - 7.2) / 2.05), "FRENZIED: WREATH BOOMERANG", -1.18
                elif ct_d < 12.6:
                    cw_st, cw_u, demo_label, cw_ang = "DISCO_SHOWER", min(1.0, (ct_d - 9.6) / 2.65), "SURREAL: DISCO CRYSTAL SHOWER", -1.16
                elif ct_d < 15.2:
                    cw_st, cw_u, demo_label, cw_ang = "ANCHOR_YANK", min(1.0, (ct_d - 12.6) / 2.30), "SURREAL: REVERSE-ANCHOR YANK", -1.22
                elif ct_d < 17.6:
                    cw_st, cw_u, demo_label, cw_ang = "NEWTON_CRADLE", min(1.0, (ct_d - 15.2) / 2.25), "SURREAL: PHANTOM NEWTON CRADLE", -1.18
                elif ct_d < 20.2:
                    cw_st, cw_u, demo_label, cw_ang = "CLOCK_PENDULUM", min(1.0, (ct_d - 17.6) / 2.55), "SURREAL: GRANDFATHER PENDULUM", -1.10
                else:
                    cw_st, cw_u, demo_label, cw_ang = "DEER_ORBIT", min(1.0, (ct_d - 20.2) / 2.25), "SURREAL: REINDEER TETHER ORBIT", -1.14
                cw_pose, cw_py_off, cw_step, cw_hit = eval_candle_whip_pose(cw_st, cw_u, cw_wph, ct_d)
            else:
                if ct_d < 2.0:
                    cw_st, cw_u, demo_label, cw_ang, cw_wph = "CREEP_WALK", (ct_d % 1.0), "CANDLE-SACK: PALMED STICK & BAG", -0.45 + ct_d * 0.42, ct_d * 4.4
                elif ct_d < 4.0:
                    cw_st, cw_u, demo_label, cw_ang = "PALM_FLICK", min(1.0, (ct_d - 2.0) / 1.10), "FORWARD WAITER-BALANCE JAB", -1.18
                elif ct_d < 6.5:
                    cw_st, cw_u, demo_label, cw_ang = "WAITER_SPIN", min(1.0, (ct_d - 4.0) / 1.75), "SURREAL: WAITER'S SPIN-TRAY", -1.12
                elif ct_d < 9.2:
                    cw_st, cw_u, demo_label, cw_ang = "TEDDY_JACKBOX", min(1.0, (ct_d - 6.5) / 2.00), "FRENZIED: TEDDY JACK-IN-THE-BOX", -1.18
                elif ct_d < 12.2:
                    cw_st, cw_u, demo_label, cw_ang = "STILT_TOPPLE", min(1.0, (ct_d - 9.2) / 2.45), "FRENZIED: ROCKET TENDERIZER 2X", -1.24
                elif ct_d < 14.4:
                    cw_st, cw_u, demo_label, cw_ang = "SACK_SLAM", min(1.0, (ct_d - 12.2) / 2.00), "FRENZIED: HEAVY PRESENT SLAM", -1.20
                else:
                    cw_st, cw_u, demo_label, cw_ang = "SACK_SWEEP", min(1.0, (ct_d - 14.4) / 1.90), "FRENZIED: TEDDY SACK SWEEP", -1.10
                cw_pose, cw_py_off, cw_step, cw_hit = eval_candle_sack_pose(cw_st, cw_u, cw_wph, ct_d)
            cw_z -= cw_step * CANDLE_WRAITH_RIG.root_scale
            cw_y = terrain_h(cw_x, cw_z) + cw_py_off * CANDLE_WRAITH_RIG.height_scale
            candle_demo_actor["state"], candle_demo_actor["u"], candle_demo_actor["hit_bone"] = cw_st, cw_u, cw_hit
            px, py, pz = cw_x, cw_y, cw_z
            navi_pos = (cw_x, cw_y - 50.0, cw_z)
            cw_dist = 6.5 if DEMO_WHIP else 5.8
            des_eye = np.array([cw_x + np.sin(cw_ang) * cw_dist, cw_y + 1.95, cw_z - np.cos(cw_ang) * cw_dist], dtype=np.float32)
            des_tgt = np.array([cw_x, cw_y + 0.85, cw_z], dtype=np.float32)

        if DEMO_MINION:
            mt = i / FPS
            show_player = False
            if DEMO_MINION_MOVE == "SURREAL":
                min_x, min_yaw, m_wph = 0.0, np.pi, 0.0
                if mt < 2.2:
                    m_state, m_u, demo_label, min_z, m_ang = "BACKFLIP", min(1.0, mt / 1.25), "MR. MINION: CHIBI BACKFLIP", -22.5, -1.25
                elif mt < 5.4:
                    m_state, m_u, demo_label, min_z, m_ang = "SPROUT_HELICOPTER", min(1.0, (mt - 2.2) / 2.60), "MR. MINION: SPROUT HELICOPTER", -22.0, -1.18
                elif mt < 8.2:
                    m_state, m_u, demo_label, min_z, m_ang = "EYE_POP_STALK", min(1.0, (mt - 5.4) / 2.25), "MR. MINION: EYE-POP STALK", -22.0, -1.05
                elif mt < 11.4:
                    m_state, m_u, demo_label, min_z, m_ang = "BELLY_BALLOON", min(1.0, (mt - 8.2) / 2.60), "MR. MINION: BELLY BALLOON", -22.0, -1.18
                else:
                    m_state, m_u, demo_label, min_z, m_ang = "POGO_SPEAR_VAULT", min(1.0, (mt - 11.4) / 2.50), "MR. MINION: POGO SPEAR VAULT", -22.0, -1.22
            elif DEMO_MINION_MOVE is not None:
                m_state = DEMO_MINION_MOVE
                _mdur = MR_MINION_MOVES.get(DEMO_MINION_MOVE, {}).get("demo_dur", 1.8)
                m_u = min(1.0, mt / _mdur)
                demo_label = f"MR. MINION: {DEMO_MINION_MOVE.replace('_', ' ')}"
                min_x, min_z, min_yaw, m_wph = 0.0, -22.5, np.pi, 0.0
                m_ang = -1.15
            elif mt < 3.0:
                m_state, m_u, demo_label = "CRAB_WALK", (mt % 1.0), "MR. MINION: CRAB SCUTTLE"
                min_x, min_z, min_yaw, m_wph = float(np.sin(mt * 1.4) * 0.8), -22.5, np.pi, mt * 8.4
                m_ang = -0.35 + mt * 0.45
            elif mt < 5.6:
                m_state, m_u, demo_label = "QUICK_POKE", min(1.0, (mt - 3.0) / 1.15), "MR. MINION: QUICK POKE"
                min_x, min_z, min_yaw, m_wph = 0.0, -22.5, np.pi, 0.0
                m_ang = -1.05
            elif mt < 8.6:
                m_state, m_u, demo_label = "DEEP_LUNGE", min(1.0, (mt - 5.6) / 1.85), "MR. MINION: DEEP SPEAR LUNGE"
                min_x, min_z, min_yaw, m_wph = 0.0, -22.0, np.pi, 0.0
                m_ang = -1.25
            else:
                m_state, m_u, demo_label = "SPOOKY_HOP", min(1.0, (mt - 8.6) / 1.25), "MR. MINION: SPOOKY LOW HOP"
                min_x, min_z, min_yaw, m_wph = 0.0, -21.8, np.pi, 0.0
                m_ang = -1.25
            m_pose, m_py_off, m_step, m_hit = eval_mr_minion_pose(m_state, m_u, m_wph, mt)
            min_z -= m_step * MR_MINION_RIG.root_scale
            min_y = terrain_h(min_x, min_z) + m_py_off * MR_MINION_RIG.height_scale
            minion_demo_actor["state"], minion_demo_actor["u"], minion_demo_actor["hit_bone"] = m_state, m_u, m_hit
            px, py, pz = min_x, min_y, min_z
            navi_pos = (min_x, min_y - 50.0, min_z)
            m_dist = 5.4 if m_state in ("SPROUT_HELICOPTER", "POGO_SPEAR_VAULT", "BELLY_BALLOON", "EYE_POP_STALK") else (4.6 if m_state in ("DEEP_LUNGE", "SPOOKY_HOP", "BACKFLIP") else 3.6)
            des_eye = np.array([min_x + np.sin(m_ang) * m_dist, min_y + 1.20, min_z - np.cos(m_ang) * m_dist], dtype=np.float32)
            des_tgt = np.array([min_x, min_y + 0.48, min_z], dtype=np.float32)

        if DEMO_BEAR:
            show_player = False
            bt = i / FPS
            if DEMO_BEAR_MOVE is not None:
                bear_x, bear_z, bear_yaw, b_wph = 0.0, -22.8, np.pi, 0.0
                if DEMO_BEAR_MOVE == "TURKEY_COMBO":
                    # Seamless 3-hit cancelable chain:
                    # Hit 1 (TURKEY_HOOK, 0.00->0.56 over 1.23s) -> Hit 2 (TURKEY_HOOK_2, 0.00->0.56 over 0.76s)
                    # -> Hit 3 (TURKEY_HOOK_3, 0.00->1.00 over 2.20s) + cumulative forward step!
                    t_c = max(0.0, bt - 0.25)
                    t1_end = 1.232   # 0.56 * 2.2s
                    t2_end = t1_end + 0.756  # 0.56 * 1.35s
                    if t_c < t1_end:
                        b_state = "TURKEY_HOOK"
                        b_u = float(t_c / 2.2)
                        demo_label = "HAM-BEAR: TURKEY COMBO (1/3 HOOK)"
                    elif t_c < t2_end:
                        b_state = "TURKEY_HOOK_2"
                        b_u = float((t_c - t1_end) / 1.35)
                        bear_z -= 0.90  # Cumulative step_d from Hit 1 handoff (u=0.56)
                        demo_label = "HAM-BEAR: TURKEY COMBO (2/3 SNAP CROSS)"
                    else:
                        b_state = "TURKEY_HOOK_3"
                        b_u = float(min(1.0, (t_c - t2_end) / 2.2))
                        bear_z -= (0.90 + 0.54)  # Cumulative step_d from Hit 1 + Hit 2 handoffs
                        demo_label = "HAM-BEAR: TURKEY COMBO (3/3 TURKEY SMASH)"
                    b_ang = -0.68
                elif DEMO_BEAR_MOVE == "KICKS":
                    # Back-to-back showcase of all 4 new kick moves: CAPOEIRA -> LIMBO -> FLASH -> SLINKY!
                    _k_seq = [
                        ("CAPOEIRA_KICK", 2.15, "1/4 CAPOEIRA SLINGSHOT KICK"),
                        ("LIMBO_KICK",    2.15, "2/4 MATRIX LIMBO COUNTER KICK"),
                        ("FLASH_KICK",    2.05, "3/4 AIRBORNE FLASH KICK"),
                        ("SLINKY_KICK",   2.65, "4/4 MARIO-64 SLINKY RUBBER-BAND KICK"),
                    ]
                    _t_k = max(0.0, bt - 0.25)
                    _acc = 0.0
                    b_state, b_u, demo_label = _k_seq[-1][0], 1.0, f"HAM-BEAR: {_k_seq[-1][2]}"
                    for _kn, _kd, _kl in _k_seq:
                        if _t_k < _acc + _kd:
                            b_state = _kn
                            b_u = float(np.clip((_t_k - _acc) / (_kd - 0.18), 0.0, 1.0))
                            demo_label = f"HAM-BEAR: {_kl}"
                            break
                        _acc += _kd
                    b_ang = -1.32
                else:
                    b_state = DEMO_BEAR_MOVE
                    _dur = HAM_BEAR_MOVES.get(DEMO_BEAR_MOVE, {}).get("demo_dur", 2.8)
                    b_u = float(np.clip((bt - 0.3) / _dur, 0.0, 1.0))
                    demo_label = f"HAM-BEAR: {DEMO_BEAR_MOVE.replace('_', ' ')}"
                    b_ang = -1.28 if ("KICK" in DEMO_BEAR_MOVE or DEMO_BEAR_MOVE == "TURKEY_JAB") else (-0.62 if DEMO_BEAR_MOVE.startswith("TURKEY") else 0.85)
            elif bt < 4.0:
                b_state, b_u, demo_label = "HAM_WALK", (bt / 4.0), "HAM-BEAR: WAVY WALK"
                bear_x, bear_z, bear_yaw = 0.0, -18.0 - bt * 1.15, np.pi
                b_wph = bt * 6.8
                b_ang = -0.05 + 1.40 * (bt / 4.0)
            elif bt < 6.4:
                b_state, b_u, demo_label = "BELLY_PAT", (bt - 4.0) / 2.4, "HAM-BEAR: BELLY PAT"
                bear_x, bear_z, bear_yaw, b_wph = 0.0, -22.8, np.pi, 0.0
                b_ang = 0.42
            elif bt < 9.2:
                b_state, b_u, demo_label = "CAPOEIRA_KICK", (bt - 6.4) / 2.8, "HAM-BEAR: CAPOEIRA KICK"
                bear_x, bear_z, bear_yaw, b_wph = 0.0, -22.8, np.pi, 0.0
                b_ang = -1.22
            elif bt < 13.8:
                bear_x, bear_z, bear_yaw, b_wph = 0.0, -22.8, np.pi, 0.0
                t_c = bt - 9.2
                if t_c < 1.232:
                    b_state, b_u, demo_label = "TURKEY_HOOK", t_c / 2.2, "HAM-BEAR: TURKEY COMBO (1/3)"
                elif t_c < 1.988:
                    b_state, b_u, demo_label = "TURKEY_HOOK_2", (t_c - 1.232) / 1.35, "HAM-BEAR: TURKEY COMBO (2/3)"
                    bear_z -= 0.90
                else:
                    b_state, b_u, demo_label = "TURKEY_HOOK_3", min(1.0, (t_c - 1.988) / 2.2), "HAM-BEAR: TURKEY COMBO (3/3)"
                    bear_z -= 1.44
                b_ang = -0.68
            else:
                b_state, b_u, demo_label = "TURKEY_JAB", min(1.0, (bt - 13.8) / 2.4), "HAM-BEAR: TURKEY JAB"
                bear_x, bear_z, bear_yaw, b_wph = 0.0, -22.8, np.pi, 0.0
                b_ang = -1.22
            b_pose, b_py_off, b_step, b_hit = eval_ham_bear_pose(b_state, b_u, b_wph, bt)
            bear_z -= b_step * HAM_BEAR_RIG.root_scale  # Facing -Z (bear_yaw=pi)
            bear_y = terrain_h(bear_x, bear_z) + b_py_off * HAM_BEAR_RIG.height_scale
            px, py, pz = bear_x, bear_y, bear_z  # Keep chunk loader centered on Ham-Bear!
            navi_pos = (bear_x, bear_y - 50.0, bear_z)  # Hide Navi offscreen during Ham-Bear solo showcase
            b_dist = 5.8 if b_state == "SLINKY_KICK" else (5.2 if "KICK" in b_state else 4.4)
            des_eye = np.array([bear_x + np.sin(b_ang) * b_dist, bear_y + 1.55, bear_z - np.cos(b_ang) * b_dist], dtype=np.float32)
            des_tgt = np.array([bear_x, bear_y + 0.58, bear_z], dtype=np.float32)

        # Smooth camera interpolation
        if i == 0:
            cam_eye_s[:] = des_eye
            cam_tgt_s[:] = des_tgt
        else:
            cam_eye_s += (des_eye - cam_eye_s) * 0.10
            cam_tgt_s += (des_tgt - cam_tgt_s) * 0.12
        sh_x = np.sin(t * 75.0) * cam_shake * 0.16 if cam_shake > 0.0 else 0.0
        sh_y = np.cos(t * 92.0) * cam_shake * 0.14 if cam_shake > 0.0 else 0.0
        eye = (float(cam_eye_s[0] + sh_x), float(cam_eye_s[1] + sh_y), float(cam_eye_s[2]))
        target = (float(cam_tgt_s[0] + sh_x * 0.5), float(cam_tgt_s[1] + sh_y * 0.5), float(cam_tgt_s[2]))
        view = mat4_look_at(eye, target)

        fog_col = (0.18, 0.13, 0.24) if pz > -14.0 else (0.28, 0.20, 0.36)
        cur_fur_ctx["t"] = t
        cur_fur_ctx["eye"] = eye
        cur_fur_ctx["fog"] = fog_col

        # Real 2048x2048 PCF Shadow Map Pass (trees, canopies, roses, swords, & characters!)
        light_vp = shadow_map.begin((px, py, pz))
        for _svao, _smat, _stex in prev_shadow_casters:
            shadow_map.draw_caster(_svao, _smat, tex=_stex)
        prev_shadow_casters = []
        prog["u_light_vp"].write(light_vp.T.tobytes())
        shadow_map.depth_tex.use(2)
        prog["u_shadow_map"].value = 2
        prog["u_use_shadow"].value = 1 if i > 0 else 0

        fbo.use()
        fbo.clear(fog_col[0], fog_col[1], fog_col[2], 1.0)

        # --- Draw 3D-Anchored Starry Night Sky + Pink Aurora Borealis ---
        cam_fwd = np.array(target, dtype=np.float32) - np.array(eye, dtype=np.float32)
        cam_fwd = cam_fwd / (np.linalg.norm(cam_fwd) + 1e-6)
        cam_right = np.cross(cam_fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32))
        cam_right = cam_right / (np.linalg.norm(cam_right) + 1e-6)
        cam_up = np.cross(cam_right, cam_fwd)
        ctx.disable(moderngl.DEPTH_TEST)
        fbo.depth_mask = False
        sky_prog["u_cam_fwd"].write(cam_fwd.tobytes())
        sky_prog["u_cam_right"].write(cam_right.tobytes())
        sky_prog["u_cam_up"].write(cam_up.tobytes())
        sky_prog["u_tan_half_fov"].value = float(np.tan(np.radians(52.0) * 0.5))
        sky_prog["u_aspect"].value = float(W) / float(H)
        sky_prog["u_time"].value = float(t)
        sky_prog["u_fog_col"].write(np.array(fog_col, dtype=np.float32).tobytes())
        sky_vao.render()

        # --- Draw Huge Looming Low-Poly 3D Majora's Mask Mr. Teehee Moon in the Night Sky ---
        prog["u_cam_pos"].write(np.array(eye, dtype=np.float32).tobytes())
        prog["u_fog_col"].write(np.array(fog_col, dtype=np.float32).tobytes())
        prog["u_fog_density"].value = 0.0
        moon_wpos = np.array([eye[0] + 12.0, eye[1] + 8.8 + np.sin(t * 0.6) * 0.35, eye[2] - 78.0], dtype=np.float32)
        bb_moon = np.eye(4, dtype=np.float32)
        bb_moon[:3, :3] = view[:3, :3].T
        # Soft pink lunar halo behind the 3D moon
        draw(glow_quad, mat4_translate(moon_wpos[0], moon_wpos[1], moon_wpos[2]) @ bb_moon @ mat4_scale(22.0, 22.0, 1.0), alpha=0.34, is_glow=1)

        # Enable 3D depth test for the low-poly moon so its face & cherry crochet hat self-occlude cleanly!
        fbo.depth_mask = True
        ctx.enable(moderngl.DEPTH_TEST)
        moon_yaw = float(np.arctan2(eye[0] - moon_wpos[0], eye[2] - moon_wpos[2]))
        moon_pitch = -0.10 + np.sin(t * 0.35) * 0.03
        moon_tilt = np.sin(t * 0.45) * 0.05
        m_moon = (
            mat4_translate(moon_wpos[0], moon_wpos[1], moon_wpos[2])
            @ mat4_rot_y(moon_yaw)
            @ mat4_rot_x(moon_pitch)
            @ mat4_rot_z(moon_tilt)
            @ mat4_scale(5.0, 5.0, 5.0)
        )
        # Rugged Majora's Mask cratered rocky moon sphere (512x512 volcanic rock texture!)
        draw(lp_moon_body, m_moon, tex=tex_moon_rock, emissive=0.28)
        # Deep shadowed sockets + blazing hypnotic Majora eyes + glossy catchlights + craggy rocky brows!
        for s_eye in (-1.0, 1.0):
            draw(lp_moon_socket, m_moon @ mat4_translate(s_eye * 0.34, 0.14, 0.84) @ mat4_scale(1.10, 0.96, 0.45), emissive=0.04)
            draw(lp_moon_eye_gold, m_moon @ mat4_translate(s_eye * 0.34, 0.14, 0.92) @ mat4_scale(1.02, 0.96, 0.55), tex=tex_surreal_eye, emissive=1.15)
            draw(lp_moon_eye_iris, m_moon @ mat4_translate(s_eye * 0.34, 0.14, 0.99) @ mat4_scale(1.0, 1.0, 0.45), emissive=1.35)
            draw(lp_moon_eye_pupil, m_moon @ mat4_translate(s_eye * 0.34, 0.14, 1.03) @ mat4_scale(1.0, 1.0, 0.40), emissive=0.0)
            draw(lp_moon_eye_glint, m_moon @ mat4_translate(s_eye * 0.34 - 0.055, 0.195, 1.05), emissive=1.85)
            draw(lp_moon_brow, m_moon @ mat4_translate(s_eye * 0.31, 0.36, 0.92) @ mat4_rot_z(-s_eye * 0.34), tex=tex_moon_rock, emissive=0.28)
            # Cute rosy blush pads under eyes
            draw(lp_moon_blush, m_moon @ mat4_translate(s_eye * 0.52, -0.06, 0.84) @ mat4_scale(1.15, 0.58, 0.32), emissive=0.55)
        # Craggy rocky nose
        draw(lp_moon_nose, m_moon @ mat4_translate(0.0, -0.04, 0.98) @ mat4_rot_x(0.25), tex=tex_moon_rock, emissive=0.28)
        # Cheeky wide Majora's Mask toothy grin!
        draw(lp_moon_mouth_bg, m_moon @ mat4_translate(0.0, -0.36, 0.86) @ mat4_rot_x(0.18), emissive=0.02)
        for ti in range(-2, 3):
            tx = ti * 0.135
            ty_curve = (ti * ti) * 0.015
            draw(lp_moon_tooth, m_moon @ mat4_translate(tx, -0.29 + ty_curve, 0.94) @ mat4_scale(0.95, 0.95, 0.75), emissive=0.48)
            draw(lp_moon_tooth, m_moon @ mat4_translate(tx, -0.43 + ty_curve, 0.93) @ mat4_scale(0.90, 0.90, 0.75), emissive=0.45)
        # Signature 3D Low-Poly Granny Cherry Crochet Bucket Hat on top of the Moon!
        m_mhat = m_moon @ mat4_translate(0.0, 0.54, -0.04) @ mat4_rot_x(-0.14) @ mat4_scale(3.65, 2.85, 3.65)
        draw(link_cap, m_mhat, tex=tex_hat, emissive=0.42)
        # Giant 3D low-poly cherries & green stems on the front of the moon's crochet hat!
        for cs in (-1.0, 1.0):
            draw(hat_cherry, m_mhat @ mat4_translate(cs * 0.08, 0.14, 0.24) @ mat4_scale(1.15, 1.15, 1.15), emissive=0.48)
            draw(hat_stem, m_mhat @ mat4_translate(cs * 0.04, 0.20, 0.23) @ mat4_rot_z(-cs * 0.38), emissive=0.35)

        # Moon at dist ~64 is naturally behind all forest chunks; no depth clear needed!
        prog["u_fog_density"].value = 0.055 if pz > -14.0 else 0.030

        # Surreal disappearing hallway fade (vanishes between t=9.0 and t=11.2!)
        hall_fade = 0.0 if SKIP_INTRO else (1.0 if t < 10.65 else 0.0)

        lantern_wpos = (px - np.cos(yaw) * 0.20, py + 0.34, pz + np.sin(yaw) * 0.20)
        lights = list(torch_positions) + [navi_pos, lantern_wpos]
        light_cols = []
        for idx_l in range(6):
            flick = (0.85 + 0.25 * np.sin(t * 17.0 + idx_l * 2.3)) * hall_fade
            light_cols.append((1.45 * flick, 0.72 * flick, 0.55 * flick))
        light_cols.append((1.35, 0.52, 0.95))
        l_flick = 0.90 + 0.12 * np.sin(t * 14.0)
        light_cols.append((1.45 * l_flick, 0.92 * l_flick, 0.45 * l_flick) if show_player else (0.0, 0.0, 0.0))
        prog["u_lights"].write(np.array(lights, dtype=np.float32).tobytes())
        prog["u_light_cols"].write(np.array(light_cols, dtype=np.float32).tobytes())

        # 1. Infinite Chunked Rolling Hills + Pink-Water Ponds
        cur_fur_ctx["record_shadow"] = False
        cur_cx = int(np.floor(px / 16.0))
        cur_cz = int(np.floor(pz / 16.0))
        for dcx in range(-3, 4):
            for dcz in range(-3, 4):
                key = (cur_cx + dcx, cur_cz + dcz)
                if key not in terrain_chunks:
                    terrain_chunks[key] = upload_mesh(build_terrain_chunk(key[0], key[1]))
                draw(terrain_chunks[key], mat4_identity(), tex_forest, is_ground=1)

        # 1b. RTX 3070 Ti 140k Instanced Carpet Grass (receiving real shadows!) + Sparse Carrot-Bulb Rose Landmarks!
        _tr0 = (px, py, pz) if show_player else (999.0, 0.0, 999.0)
        _tr1 = (generic_enemies[0]["x"], generic_enemies[0]["y"], generic_enemies[0]["z"]) if generic_enemies else (999.0, 0.0, 999.0)
        grass_field.render(
            proj @ view, t, eye, fog_col, prog["u_fog_density"].value,
            trample0=_tr0, trample1=_tr1,
            light_vp=light_vp, shadow_tex=(shadow_map.depth_tex if i > 0 else None),
        )
        cur_fur_ctx["record_shadow"] = True
        rose_bulbs.draw(draw, rose_bulb_meshes, t, eye)

        # Draw shimmering reflective pastel-pink ponds in nearby pond cells!
        p_cx = int(np.floor(px / POND_CELL))
        p_cz = int(np.floor(pz / POND_CELL))
        for dcx in range(-2, 3):
            for dcz in range(-2, 3):
                pkey = (p_cx + dcx, p_cz + dcz)
                pond = get_pond_in_cell(pkey[0], pkey[1])
                if pond is not None:
                    water_fx.render_pond(
                        proj @ view,
                        (pond[0], pond[3], pond[1]),
                        pond[2] + 0.45,
                        t, eye, fog_col, prog["u_fog_density"].value,
                    )

        # 2. Surreal Disappearing Hallway (sinks & shrinks into nothing as Teehee walks away!)
        if hall_fade > 0.01:
            sink_y = -(1.0 - hall_fade) * 4.0
            h_xf = mat4_translate(0, sink_y, 0) @ mat4_scale(1.0, hall_fade, hall_fade)
            draw(hall_floor, h_xf @ mat4_translate(0, -0.09, -6.0), tex_brick, alpha=hall_fade)
            draw(hall_ceil, h_xf @ mat4_translate(0, 3.7, -6.0), tex_brick, alpha=hall_fade)
            draw(hall_wall_l, h_xf @ mat4_translate(-2.35, 1.8, -6.0), tex_brick, alpha=hall_fade)
            draw(hall_wall_r, h_xf @ mat4_translate(2.35, 1.8, -6.0), tex_brick, alpha=hall_fade)
            draw(arch_top, h_xf @ mat4_translate(0, 3.25, -14.0), tex_brick, alpha=hall_fade)
            for idx_t, (tx, ty, tz) in enumerate(torch_positions):
                sign = 1.0 if tx < 0 else -1.0
                draw(sconce_mesh, h_xf @ mat4_translate(tx + sign * 0.1, ty - 0.2, tz), alpha=hall_fade)
                sc = (0.85 + 0.25 * np.sin(t * 19.0 + idx_t * 1.7)) * hall_fade
                draw(flame_mesh, h_xf @ mat4_translate(tx + sign * 0.1, ty + 0.12, tz) @ mat4_scale(sc, sc * 1.3, sc), emissive=0.95, alpha=hall_fade)

        # 3. Infinite Procedural Spooky Spindly Shadow Forest Trees (Tall, Gnarled, Detailed Branches + High Canopies Clear of Camera!)
        # Each archetype: list of branches (y_attach, yaw_deg, pitch_rad, br_scale, has_twig, leaf_puff_idx, leaf_scale)
        SPOOKY_ARCHETYPES = [
            # Archetype 0: Tall Twisted Weeping Sakura Spire
            [
                (4.6,   15, 0.92, 0.92, True,  0, 0.96),
                (5.2,  132, 0.86, 0.98, True,  1, 0.90),
                (5.8,  248, 0.90, 0.88, True,  2, 0.88),
                (6.4,   75, 0.72, 0.82, True,  3, 0.84),
                (7.0,  195, 0.65, 0.72, False, 1, 0.86),
                (7.5,  310, 0.42, 0.62, False, 0, 0.92),
            ],
            # Archetype 1: Wide Skeletal Gnarled Fork (eerie crooked limbs reaching high!)
            [
                (4.4,    0, 1.04, 1.05, True,  2, 0.94),
                (4.9,  118, 0.98, 1.02, True,  0, 0.92),
                (5.4,  230, 1.02, 0.96, True,  1, 0.88),
                (6.2,   58, 0.78, 0.86, True,  3, 0.85),
                (6.9,  290, 0.68, 0.76, True,  2, 0.82),
                (7.4,  172, 0.38, 0.58, False, 1, 0.88),
            ],
            # Archetype 2: Haunted Leaning Wind-Swept Blossom Tree
            [
                (4.8,   35, 0.96, 1.00, True,  1, 0.92),
                (5.5,  150, 0.84, 0.94, True,  3, 0.86),
                (6.0,  265, 0.88, 0.90, True,  0, 0.90),
                (6.7,   95, 0.66, 0.80, True,  2, 0.82),
                (7.3,  215, 0.52, 0.68, False, 1, 0.88),
            ],
        ]
        t_cx = int(np.floor(px / TREE_CELL))
        t_cz = int(np.floor(pz / TREE_CELL))
        for dtx in range(-4, 5):
            for dtz in range(-4, 5):
                gx, gz = t_cx + dtx, t_cz + dtz
                tr = get_tree_in_cell(gx, gz)
                if tr is None:
                    continue
                tx, tz, sc_t, rot_t = tr
                if ((tx - eye[0]) * cam_fwd[0] + (tz - eye[2]) * cam_fwd[2]) < -5.5:
                    continue
                ty = terrain_h(tx, tz) - 0.18
                lean_x = (cell_hash(gx, gz, 207) - 0.5) * 0.16
                lean_z = (cell_hash(gx, gz, 208) - 0.5) * 0.16
                wind_p = t * 1.75 + tx * 0.25 + tz * 0.20
                wind_sway = np.sin(wind_p) * 0.042 + np.sin(wind_p * 2.2) * 0.016
                tr_mat = mat4_translate(tx, ty, tz) @ mat4_rot_y(rot_t) @ mat4_rot_x(lean_x) @ mat4_rot_z(lean_z) @ mat4_scale(sc_t, sc_t, sc_t)
                # Tall twisting spindly trunk (with gnarled wood-bark texture!)
                draw(trunk_mesh, tr_mat, tex=tex_wood)
                # Spiraling lush pastel-green rose vines with pastel pink, red & pastel orange roses wrapping the trunk!
                draw(tree_vine_meshes["stem"], tr_mat, emissive=0.08)
                draw(tree_vine_meshes["leaves"], tr_mat, tex=tex_bot_leaf, emissive=0.22)
                draw(tree_vine_meshes["roses"], tr_mat, tex=tex_petal, emissive=0.58)
                # 4 gnarled buttress roots gripping the shadowy forest floor!
                for r_i in range(4):
                    r_ang = r_i * (0.5 * np.pi) + cell_hash(gx, gz, 210 + r_i) * 0.65
                    r_mat = tr_mat @ mat4_translate(0.0, 0.35, 0.0) @ mat4_rot_y(r_ang) @ mat4_rot_x(1.22)
                    draw(root_mesh, r_mat, tex=tex_wood)
                # Spindly high gothic branches, skeletal sub-twigs, & wispy high pastel-pink blossom canopies!
                arch = SPOOKY_ARCHETYPES[int(cell_hash(gx, gz, 206) * 3.0) % 3]
                for b_idx, (by_a, byaw_d, bpitch, bsc, has_tw, p_idx, lsc) in enumerate(arch):
                    byaw = np.radians(byaw_d) + cell_hash(gx, gz, 220 + b_idx) * 0.35
                    b_phase = wind_p + b_idx * 0.90
                    b_sw = wind_sway * (0.8 + 0.3 * b_idx)
                    # Branch root follows the trunk's slight twist offset at height by_a
                    fy_b = by_a / 7.6
                    tox = 0.12 * np.sin(fy_b * 4.2)
                    toz = -0.08 * np.sin(fy_b * 3.5)
                    b_mat = (
                        tr_mat
                        @ mat4_translate(tox, by_a, toz)
                        @ mat4_rot_y(byaw)
                        @ mat4_rot_x(bpitch + b_sw * 0.6)
                        @ mat4_scale(bsc, bsc, bsc)
                    )
                    draw(branch_mesh, b_mat, tex=tex_wood)
                    if has_tw:
                        tw_mat = b_mat @ mat4_translate(0.0, 1.55, 0.0) @ mat4_rot_y(0.85 if b_idx % 2 == 0 else -0.85) @ mat4_rot_x(0.58)
                        draw(twig_mesh, tw_mat, tex=tex_wood)
                        # Smaller secondary wispy blossom tuft at the twig tip!
                        l_br2 = 1.0 + np.sin(b_phase * 1.4) * 0.04
                        draw(leaf_puffs_all[(p_idx + 1) % 4], tw_mat @ mat4_translate(0.0, 1.48, 0.0) @ mat4_scale(lsc * 0.62 * l_br2, lsc * 0.50, lsc * 0.62 * l_br2), tex=tex_leaves, emissive=0.05)
                    # Wispy fluffy blossom cluster perched high at the main branch tip!
                    l_br = 1.0 + np.sin(b_phase * 1.25) * 0.045
                    l_mat = (
                        b_mat
                        @ mat4_translate(0.0, 2.95, 0.0)
                        @ mat4_rot_y(b_idx * 1.2)
                        @ mat4_scale(lsc * l_br, lsc * 0.72 * (2.0 - l_br), lsc * l_br)
                    )
                    draw(leaf_puffs_all[p_idx], l_mat, tex=tex_leaves, emissive=0.06)

        # 3b. Cute Pink Cherry Bushes (disabled to keep the forest floor clean & uncluttered!)
        if False:
            b_cx = int(np.floor(px / BUSH_CELL))
            b_cz = int(np.floor(pz / BUSH_CELL))
            for dbx in range(-5, 6):
                for dbz in range(-5, 6):
                    bgx, bgz = b_cx + dbx, b_cz + dbz
                    b_info = get_bush_in_cell(bgx, bgz)
                    if b_info is None:
                        continue
                    bx, bz, sc_b, rot_b, _ = b_info
                    if ((bx - eye[0]) * cam_fwd[0] + (bz - eye[2]) * cam_fwd[2]) < -3.0:
                        continue
                    by = terrain_h(bx, bz) + 0.14 * sc_b
                    b_wind = np.sin(t * 2.2 + bx * 0.35 + bz * 0.30) * 0.05
                    b_root = mat4_translate(bx, by, bz) @ mat4_rot_y(rot_b) @ mat4_rot_z(b_wind) @ mat4_scale(sc_b, sc_b, sc_b)
                    # 3 overlapping fluffy pastel-green cherry bush mounds
                    draw(bush_puff_b, b_root @ mat4_translate(0.0, 0.42, 0.0) @ mat4_scale(1.05, 0.85, 1.05), tex=tex_bush_leaves, emissive=0.06)
                    draw(bush_puff_a, b_root @ mat4_translate(-0.68, 0.28, 0.30) @ mat4_scale(0.78, 0.72, 0.78), tex=tex_bush_leaves, emissive=0.05)
                    draw(bush_puff_c, b_root @ mat4_translate(0.65, 0.30, -0.25) @ mat4_scale(0.80, 0.72, 0.80), tex=tex_bush_leaves, emissive=0.06)
                    # Glossy red low-poly cherries + green stems studded on the bush!
                    for cx_o, cy_o, cz_o in [
                        (0.0, 0.92, 0.76), (-0.75, 0.65, 0.78), (0.72, 0.68, 0.55),
                        (0.28, 1.02, -0.58), (-0.52, 0.72, -0.68),
                    ]:
                        draw(hat_cherry, b_root @ mat4_translate(cx_o, cy_o, cz_o) @ mat4_scale(2.1, 2.1, 2.1), emissive=0.22)
                        draw(hat_stem, b_root @ mat4_translate(cx_o, cy_o + 0.14, cz_o) @ mat4_rot_z(0.28) @ mat4_scale(1.6, 1.4, 1.6), emissive=0.10)

        # 4. Enemies (Spawning & Attacking Pastel-Purple Unicorns!)
        for e in enemies:
            ex, ey, ez = e["x"], e["y"], e["z"]
            gh_e = terrain_h(ex, ez)
            if e["state"] == "SPAWN":
                draw(spawn_ring, mat4_translate(ex, gh_e + 0.05, ez) @ mat4_rot_y(t * 5.0), emissive=0.85, alpha=0.8)
            else:
                draw(shadow_mesh, mat4_translate(ex, gh_e + 0.03, ez) @ mat4_scale(1.6, 1.0, 2.0))
            u_root = (
                mat4_translate(ex, ey, ez)
                @ mat4_rot_y(e["yaw"])
                @ mat4_rot_z(e["death_roll"] + e.get("flinch_roll", 0.0))
                @ mat4_rot_x((np.cos(t * 3.8) * 0.12 if e["state"] != "DYING" else 0.0) + e.get("flinch_pitch", 0.0) + e.get("attack_pitch", 0.0))
            )
            em = e["emissive"]
            draw(uni_upper_body, u_root, emissive=em)
            draw(uni_blue_bottom, u_root, emissive=em)
            draw(uni_neck, u_root @ mat4_translate(0, 0.24, 0.24) @ mat4_rot_x(0.22 + e.get("head_pitch", 0.0) * 0.5), emissive=em)
            h_u_root = u_root @ mat4_translate(0, 0.45, 0.34) @ mat4_rot_x(0.12 + e.get("head_pitch", 0.0))
            draw(uni_head, h_u_root, emissive=em)
            draw(uni_horn, h_u_root @ mat4_translate(0, 0.18, 0.10) @ mat4_rot_x(0.35), emissive=0.45 + em)
            draw(uni_eye_spooky, h_u_root @ mat4_translate(-0.13, 0.04, 0.21), emissive=0.95)
            draw(uni_eye_spooky, h_u_root @ mat4_translate(0.13, 0.04, 0.21), emissive=0.95)
            for m_idx, m_puff in enumerate(mane_puffs):
                draw(m_puff, u_root @ mat4_translate(0, 0.48 - m_idx * 0.08, 0.24 - m_idx * 0.06), emissive=em)
                draw(m_puff, u_root @ mat4_translate(0, 0.16 - m_idx * 0.04, -0.54 - m_idx * 0.05), emissive=em)
            leg_kick = np.sin(t * 7.6) * 0.35 if e["state"] != "DYING" else 0.4
            for lx, lz, lk in [(-0.20, 0.34, leg_kick), (0.20, 0.34, leg_kick), (-0.20, -0.34, -leg_kick), (0.20, -0.34, -leg_kick)]:
                draw(uni_leg_blue, u_root @ mat4_translate(lx, -0.28, lz) @ mat4_rot_x(lk), emissive=em)
            # Z-targeting lock-on triangle removed cleanly
            # Subtle attack windup horn glint + lunge motion-blur ribbon trail!
            if e["state"] == "WINDUP":
                bb_rot_e = np.eye(4, dtype=np.float32)
                bb_rot_e[:3, :3] = view[:3, :3].T
                horn_w = (u_root @ np.array([0.0, 0.78, 0.55, 1.0], dtype=np.float32))[:3]
                gl_sc = 0.55 + 0.25 * np.sin(t * 36.0)
                fbo.depth_mask = False
                draw(glow_quad, mat4_translate(horn_w[0], horn_w[1], horn_w[2]) @ bb_rot_e @ mat4_scale(gl_sc, gl_sc, 1.0), alpha=0.65, is_glow=1, glow_col=(1.0, 0.25, 0.52))
                fbo.depth_mask = True
            if e["state"] == "LUNGE" or (e["state"] == "WINDUP" and e["timer"] >= e["dur"] - dt_p):
                chest_w = (u_root @ np.array([0.0, -0.18, -0.10, 1.0], dtype=np.float32))[:3]
                horn_w = (h_u_root @ np.array([0.0, 0.44, 0.22, 1.0], dtype=np.float32))[:3]
                e["trail"].append([chest_w, horn_w, 0.0])
            e_trail_life = 0.26
            new_et = []
            for tr in e["trail"]:
                tr[2] += dt_p
                if tr[2] < e_trail_life:
                    new_et.append(tr)
            e["trail"] = new_et
            if len(e["trail"]) >= 2:
                et_verts = []
                for k_t in range(len(e["trail"]) - 1):
                    b0, tp0, a0 = e["trail"][k_t]
                    b1, tp1, a1 = e["trail"][k_t + 1]
                    if abs(a0 - a1) > 0.08:
                        continue
                    u0 = max(0.0, 1.0 - a0 / e_trail_life)
                    u1 = max(0.0, 1.0 - a1 / e_trail_life)
                    for pt, uu, vv in (
                        (b0, u0, 0.0), (tp0, u0, 1.0), (tp1, u1, 1.0),
                        (b0, u0, 0.0), (tp1, u1, 1.0), (b1, u1, 0.0),
                        (b0, u0, 0.0), (tp1, u1, 1.0), (tp0, u0, 1.0),
                        (b0, u0, 0.0), (b1, u1, 0.0), (tp1, u1, 1.0),
                    ):
                        et_verts.extend([pt[0], pt[1], pt[2], 0.0, 1.0, 0.0, uu, vv, 1.0, 1.0, 1.0])
                if et_verts:
                    et_vao = upload_mesh(np.array(et_verts, dtype=np.float32))
                    fbo.depth_mask = False
                    draw(et_vao, mat4_identity(), is_trail=2)
                    fbo.depth_mask = True
                    et_vao.release()


        # 4b. Draw mr_stig (Articulated Cactus Tube: Slinky U-bend + 2-Bob Charge + Donut Wheel Roll!)
        for s in stigs:
            sx, sy, sz = s["x"], s["y"], s["z"]
            gh_s = terrain_h(sx, sz)
            draw(shadow_mesh, mat4_translate(sx, gh_s + 0.03, sz) @ mat4_scale(1.4, 1.0, 1.4))
            s_root = mat4_translate(sx, sy, sz) @ mat4_rot_y(s["yaw"]) @ mat4_rot_z(s["death_roll"])
            em_s = s["emissive"]
            bend = s["bend"]
            if s["state"] == "ROLL":
                w_root = s_root @ mat4_translate(0, 0.50, 0) @ mat4_rot_x(s["spin"])
                n_segs = 10
                rad_w = 0.42
                for k_s in range(n_segs):
                    ang_k = (k_s / n_segs) * 2.0 * np.pi
                    seg_m = w_root @ mat4_rot_x(ang_k) @ mat4_translate(0, 0, rad_w) @ mat4_scale(0.85, 0.95, 0.85)
                    draw(stig_seg, seg_m, emissive=em_s)
                    if k_s == 7:
                        draw(stig_pink_cord, seg_m, emissive=em_s)
                    if k_s == 2:
                        draw(stig_grey_cord, seg_m, emissive=em_s)
                    if k_s == 8:
                        draw(stig_eye, seg_m @ mat4_translate(-0.08, 0.04, 0.25))
                        draw(stig_eye, seg_m @ mat4_translate(0.08, 0.04, 0.25))
                        draw(stig_mouth, seg_m @ mat4_translate(0.0, -0.04, 0.25))
                    if k_s == 9:
                        draw(stig_beanie, seg_m @ mat4_translate(0, 0.10, 0), emissive=em_s)
                b_w = (s_root @ np.array([0.0, 0.12, 0.0, 1.0], dtype=np.float32))[:3]
                t_w = (s_root @ np.array([0.0, 0.92, 0.0, 1.0], dtype=np.float32))[:3]
                s["trail"].append([b_w, t_w, 0.0])
            else:
                n_segs = 10
                seg_h = 0.26
                cur_m = s_root
                if s["slinky_flip"] == 1 and s["state"] == "SLINKY":
                    cur_m = cur_m @ mat4_rot_y(np.pi)
                per_bend = bend / max(1, n_segs - 1)
                for k_s in range(n_segs):
                    extra_bob = s["head_bob"] if k_s >= 7 else 0.0
                    cur_m = cur_m @ mat4_translate(0, seg_h * 0.5, 0) @ mat4_rot_x(per_bend + extra_bob * 0.35) @ mat4_translate(0, seg_h * 0.5, 0)
                    draw(stig_seg, cur_m, emissive=em_s)
                    if k_s == 2:
                        draw(stig_grey_cord, cur_m, emissive=em_s)
                    if k_s == 7:
                        draw(stig_pink_cord, cur_m, emissive=em_s)
                    if k_s == 8:
                        draw(stig_eye, cur_m @ mat4_translate(-0.08, 0.04, 0.25))
                        draw(stig_eye, cur_m @ mat4_translate(0.08, 0.04, 0.25))
                        draw(stig_blush, cur_m @ mat4_translate(-0.13, -0.01, 0.24))
                        draw(stig_blush, cur_m @ mat4_translate(0.13, -0.01, 0.24))
                        draw(stig_mouth, cur_m @ mat4_translate(0.0, -0.04, 0.25))
                    if k_s == 9:
                        draw(stig_cap, cur_m @ mat4_translate(0, 0.12, 0), emissive=em_s)
                        draw(stig_beanie, cur_m @ mat4_translate(0, 0.16, 0), emissive=em_s)
            st_life = 0.26
            new_st = []
            for tr in s["trail"]:
                tr[2] += dt_p
                if tr[2] < st_life:
                    new_st.append(tr)
            s["trail"] = new_st
            if len(s["trail"]) >= 2:
                st_verts = []
                for k_t in range(len(s["trail"]) - 1):
                    b0, tp0, a0 = s["trail"][k_t]
                    b1, tp1, a1 = s["trail"][k_t + 1]
                    if abs(a0 - a1) > 0.08:
                        continue
                    u0 = max(0.0, 1.0 - a0 / st_life)
                    u1 = max(0.0, 1.0 - a1 / st_life)
                    for pt, uu, vv in (
                        (b0, u0, 0.0), (tp0, u0, 1.0), (tp1, u1, 1.0),
                        (b0, u0, 0.0), (tp1, u1, 1.0), (b1, u1, 0.0),
                        (b0, u0, 0.0), (tp1, u1, 1.0), (tp0, u0, 1.0),
                        (b0, u0, 0.0), (b1, u1, 0.0), (tp1, u1, 1.0),
                    ):
                        st_verts.extend([pt[0], pt[1], pt[2], 0.0, 1.0, 0.0, uu, vv, 1.0, 1.0, 1.0])
                if st_verts:
                    st_vao = upload_mesh(np.array(st_verts, dtype=np.float32))
                    fbo.depth_mask = False
                    draw(st_vao, mat4_identity(), is_trail=2)
                    fbo.depth_mask = True
                    st_vao.release()

        # Soul Orb Bursts from felled unicorns
        new_bursts = []
        for sb in soul_bursts:
            dt_d = t - sb["t0"]
            if dt_d < 3.6:
                for s_idx in range(14):
                    ang_s = s_idx * 0.85 + dt_d * 2.2
                    rad_s = 0.35 + dt_d * 0.55 + (s_idx % 3) * 0.25
                    sy_orb = sb["y"] + dt_d * (0.9 + (s_idx % 4) * 0.25)
                    sc_orb = max(0.05, 1.0 - dt_d * 0.26)
                    orb_m = soul_orb_p if (s_idx % 2 == 0) else soul_orb_b
                    draw(orb_m, mat4_translate(sb["x"] + np.cos(ang_s) * rad_s, sy_orb, sb["z"] + np.sin(ang_s) * rad_s) @ mat4_scale(sc_orb, sc_orb, sc_orb), emissive=0.95)
                new_bursts.append(sb)
        soul_bursts = new_bursts

        # 4c. Render Zombie Beard Papas (Hunched Silent Hill posture, splayed explosive hop, upward-pointing helicopter head spin + growing air trails!)
        for bp in beard_papas:
            bpx, bpy, bpz = bp["x"], bp["y"], bp["z"]
            gh_bp = terrain_h(bpx, bpz)
            if bp["state"] != "HIDE":
                sh_sc = max(0.45, 1.15 - (bpy - gh_bp) * 0.16)
                draw(shadow_mesh, mat4_translate(bpx, gh_bp + 0.03, bpz) @ mat4_scale(sh_sc, 1.0, sh_sc))
            bp_root = (
                mat4_translate(bpx, bpy, bpz)
                @ mat4_rot_y(bp["yaw"])
                @ mat4_rot_z(bp["death_roll"] + bp["twitch_roll"])
                @ mat4_rot_x(bp["flinch_pitch"] + bp["hunch_pitch"])
            )
            em_b = bp["emissive"]
            draw(bp_coat, bp_root @ mat4_translate(0.0, 0.16, 0.0), emissive=em_b)
            draw(bp_shorts, bp_root @ mat4_translate(0.0, 0.16, 0.0), emissive=em_b)
            draw(bp_cravat, bp_root @ mat4_translate(0.0, 0.50, 0.25), emissive=em_b)
            # Boots (splayed wide outward on EXPLOSIVE_HOP, rapid kicking on SCUTTLE_BACK / ZOMBIE_SHAMBLE!)
            if bp["state"] == "EXPLOSIVE_HOP":
                draw(bp_boot, bp_root @ mat4_translate(-0.24, 0.06, 0.04) @ mat4_rot_z(0.58) @ mat4_rot_x(-0.25), emissive=em_b)
                draw(bp_boot, bp_root @ mat4_translate(0.24, 0.06, 0.04) @ mat4_rot_z(-0.58) @ mat4_rot_x(-0.25), emissive=em_b)
            else:
                kick_b = np.sin(t * 15.0) * 0.48 if bp["state"] in ("SCUTTLE_BACK", "ZOMBIE_SHAMBLE") else (0.35 if bp["state"] == "HELI_RETREAT" else 0.0)
                draw(bp_boot, bp_root @ mat4_translate(-0.13, 0.06, 0.04) @ mat4_rot_x(kick_b), emissive=em_b)
                draw(bp_boot, bp_root @ mat4_translate(0.13, 0.06, 0.04) @ mat4_rot_x(-kick_b), emissive=em_b)
            # Head: tilts progressively upward during HELI_WINDUP & spins violently around Y!
            h_bp = (
                bp_root
                @ mat4_translate(0.0, 0.94, 0.04)
                @ mat4_rot_x(bp["head_pitch"])
                @ mat4_rot_y(bp["head_spin"])
            )
            draw(bp_head, h_bp, emissive=em_b)
            draw(bp_beard, h_bp @ mat4_translate(0.0, -0.14, 0.12) @ mat4_scale(1.05, 0.82, 0.85), emissive=em_b)
            draw(bp_nose, h_bp @ mat4_translate(0.0, -0.02, 0.24), emissive=em_b)
            draw(bp_eye, h_bp @ mat4_translate(-0.09, 0.06, 0.21), emissive=0.92)
            draw(bp_eye, h_bp @ mat4_translate(0.09, 0.06, 0.21), emissive=0.92)
            draw(bp_hat, h_bp @ mat4_translate(0.0, 0.12, 0.0), emissive=0.10 + em_b)
            draw(bp_pom, h_bp @ mat4_translate(0.0, 0.43, 0.0), emissive=em_b)
            # Arms: splayed dramatically outward on EXPLOSIVE_HOP, zombie-reaching on ZOMBIE_SHAMBLE, punching on PUNCH!
            if bp["state"] == "EXPLOSIVE_HOP":
                arm_specs = ((-1.0, -0.45, -1.35), (1.0, -0.45, 1.35))
            elif bp["state"] == "HELI_RETREAT":
                arm_specs = ((-1.0, -2.20, -0.55), (1.0, -2.20, 0.55))
            elif bp["state"] == "PUNCH":
                pu_r = min(1.0, bp["timer"] / max(0.01, bp["dur"]))
                a_r = -1.70 if 0.38 <= pu_r <= 0.72 else 0.45
                arm_specs = ((-1.0, 0.35, -0.25), (1.0, a_r, 0.25))
            elif bp["state"] == "ZOMBIE_SHAMBLE":
                z_w = np.sin(t * 11.0 + bp["x"]) * 0.25
                arm_specs = ((-1.0, -1.25 + z_w, -0.22), (1.0, -1.15 - z_w, 0.22))
            else:
                arm_specs = ((-1.0, 0.35, -0.25), (1.0, 0.35, 0.25))
            for s_a, a_x, a_z in arm_specs:
                am_b = bp_root @ mat4_translate(s_a * 0.32, 0.66, 0.0) @ mat4_rot_x(a_x) @ mat4_rot_z(a_z)
                draw(bp_arm, am_b, emissive=em_b)
                draw(bp_hand, am_b @ mat4_translate(0.0, -0.35, 0.0), emissive=em_b + (0.45 if (bp["state"] == "PUNCH" and s_a > 0) else 0.0))

            # Growing Helicopter-Head Air Vortex Action Trails (grows during HELI_WINDUP -> full blast in HELI_RETREAT!)
            if bp["state"] in ("HELI_WINDUP", "HELI_RETREAT") and bp["trail_rad"] > 0.28:
                spin_a = bp["yaw"] + bp["head_spin"]
                h_cy = bpy + 1.18
                r_out = bp["trail_rad"]
                for t_list, ang_off in ((bp["heli_trail_a"], 0.0), (bp["heli_trail_b"], np.pi)):
                    ang_r = spin_a + ang_off
                    p_in  = np.array([bpx + np.sin(ang_r) * 0.22, h_cy, bpz + np.cos(ang_r) * 0.22], dtype=np.float32)
                    p_out = np.array([bpx + np.sin(ang_r) * r_out, h_cy + 0.08, bpz + np.cos(ang_r) * r_out], dtype=np.float32)
                    t_list.append([p_in, p_out, 0.0])
            h_trail_life = 0.26
            for t_key in ("heli_trail_a", "heli_trail_b"):
                new_ht = []
                for tr in bp[t_key]:
                    tr[2] += dt_p
                    if tr[2] < h_trail_life:
                        new_ht.append(tr)
                bp[t_key] = new_ht
                if len(bp[t_key]) >= 2:
                    ht_verts = []
                    for k_t in range(len(bp[t_key]) - 1):
                        b0, tp0, a0 = bp[t_key][k_t]
                        b1, tp1, a1 = bp[t_key][k_t + 1]
                        if abs(a0 - a1) > 0.08:
                            continue
                        u0 = max(0.0, 1.0 - a0 / h_trail_life)
                        u1 = max(0.0, 1.0 - a1 / h_trail_life)
                        for pt, uu, vv in (
                            (b0, u0, 0.0), (tp0, u0, 1.0), (tp1, u1, 1.0),
                            (b0, u0, 0.0), (tp1, u1, 1.0), (b1, u1, 0.0),
                            (b0, u0, 0.0), (tp1, u1, 1.0), (tp0, u0, 1.0),
                            (b0, u0, 0.0), (b1, u1, 0.0), (tp1, u1, 1.0),
                        ):
                            ht_verts.extend([pt[0], pt[1], pt[2], 0.0, 1.0, 0.0, uu, vv, 1.0, 1.0, 1.0])
                    if ht_verts:
                        ht_vao = upload_mesh(np.array(ht_verts, dtype=np.float32))
                        fbo.depth_mask = False
                        draw(ht_vao, mat4_identity(), is_trail=3)
                        fbo.depth_mask = True
                        ht_vao.release()

        # 4d. Render Flying Cream Puff Projectiles!
        for cp in cream_puffs:
            cp_mat = mat4_translate(cp["x"], cp["y"], cp["z"]) @ mat4_rot_y(t * 7.0) @ mat4_rot_x(t * 5.0)
            draw(cp_shell, cp_mat, emissive=0.22)
            draw(cp_cream, cp_mat @ mat4_translate(0.0, 0.14, 0.0), emissive=0.45)

        # 4e. Render Eldritch Pink Layer Cakes (12 Writhing Gray-Pink Majora Toilet / DS Cramped Casket Arms!)
        for ck in layer_cakes:
            ckx, cky, ckz = ck["x"], ck["y"], ck["z"]
            gh_ck = terrain_h(ckx, ckz)
            draw(shadow_mesh, mat4_translate(ckx, gh_ck + 0.03, ckz) @ mat4_scale(2.1, 1.0, 2.1))
            ck_root = (
                mat4_translate(ckx, cky, ckz)
                @ mat4_rot_y(ck["yaw"])
                @ mat4_rot_z(ck["death_roll"] + ck["rock_z"])
                @ mat4_rot_x(ck["rock_x"])
            )
            em_c = ck["emissive"]
            draw(cake_tier1, ck_root, emissive=em_c)
            draw(cake_cream1, ck_root, emissive=em_c)
            draw(cake_tier2, ck_root, emissive=em_c)
            draw(cake_cream2, ck_root, emissive=em_c)
            draw(cake_tier3, ck_root, emissive=em_c)
            draw(hat_cherry, ck_root @ mat4_translate(0.0, 1.32, 0.0) @ mat4_scale(2.2, 2.2, 2.2), emissive=0.22 + em_c)
            draw(hat_stem, ck_root @ mat4_translate(0.0, 1.44, 0.0) @ mat4_rot_z(0.25) @ mat4_scale(1.6, 1.4, 1.6), emissive=0.10)
            arm_frantic = 1.9 if ck["state"] in ("WINDUP", "SLAM_GRAB") else (0.55 if ck["state"] == "IDLE" else 1.25)
            for ang_a, rad_a, y_a, ph_a, spd_a in ck["arms"]:
                w_a = t * spd_a * arm_frantic + ph_a
                reach_out = 1.05 + 0.35 * np.sin(w_a)
                sway_side = 0.42 * np.cos(w_a * 0.85)
                elbow_bend = 0.55 + 0.45 * np.sin(w_a * 1.3 + 1.0)
                a_base = (
                    ck_root
                    @ mat4_translate(np.sin(ang_a) * rad_a, y_a, np.cos(ang_a) * rad_a)
                    @ mat4_rot_y(ang_a + sway_side)
                    @ mat4_rot_x(reach_out)
                )
                draw(eldritch_uarm, a_base, emissive=em_c * 0.85)
                a_fore = a_base @ mat4_translate(0.0, 0.33, 0.0) @ mat4_rot_x(elbow_bend)
                draw(eldritch_farm, a_fore, emissive=em_c * 0.90)
                a_hand = a_fore @ mat4_translate(0.0, 0.33, 0.0) @ mat4_rot_z(np.sin(w_a * 1.7) * 0.4)
                draw(eldritch_palm, a_hand, emissive=em_c * 0.95)
                for fi_o in (-0.045, 0.0, 0.045):
                    draw(eldritch_finger, a_hand @ mat4_translate(fi_o, 0.11, 0.0) @ mat4_rot_x(0.35 + 0.3 * np.sin(w_a * 2.0 + fi_o * 20.0)), emissive=em_c)

        # 5. Curvey Pastel-Pink Black Knight Mr. Teehee (driven by reusable visuals/rig.py!)
        if show_player:
            h_above = max(0.0, py - terrain_h(px, pz) - 0.30)
            sh_sc = max(0.12, 1.0 - h_above * 0.135)
            draw(shadow_mesh, mat4_translate(px, terrain_h(px, pz) + 0.03, pz) @ mat4_scale(sh_sc, 1.0, sh_sc))
        swing = rag_flail if rag_flail != 0.0 else (np.sin(walk_phase) * 0.55 if walk_phase > 0 else 0.0)
        if sword_in_hand:
            _arm_r = ArmPose(
                mode="fk", swing=sword_swing_ang, yaw=sword_yaw_ang, roll=sword_roll_ang,
                elbow=elbow_r_ang, wrist_pitch=wrist_pitch, wrist_roll=wrist_roll, thrust_z=sword_thrust_z,
            )
        else:
            _arm_r = ArmPose(mode="swing", swing_rot_x=(rag_flail if (7.6 <= t < 8.2) else (-swing * 0.7)))
        if sword_in_hand and t >= 8.05:
            if left_hand_knee > 0.0:
                _l_blend, _l_btgt = left_hand_knee, (-0.14, 0.20, 0.30)
            elif left_hand_release > 0.0:
                _l_blend, _l_btgt = left_hand_release, (-0.32, 0.36, 0.26)
            else:
                _l_blend, _l_btgt = 0.0, None
            _arm_l = ArmPose(mode="ik", ik_follow_other_hand=True, ik_blend=_l_blend, ik_blend_target=_l_btgt)
        else:
            _arm_l = ArmPose(mode="swing", swing_rot_x=swing * 0.7)
        teehee_pose = Pose(
            spin_yaw=spin_yaw, rag_pitch=rag_pitch, rag_roll=rag_roll, is_rolling=is_rolling,
            pelvis_pitch=pelvis_pitch, pelvis_roll=pelvis_roll, waist_x_off=waist_x_off, waist_z_off=waist_z_off,
            torso_lean=torso_lean, torso_twist=torso_twist, head_yaw=head_yaw, head_pitch=head_pitch,
            sh_l_y=sh_l_y, sh_l_z=sh_l_z, sh_r_y=sh_r_y, sh_r_z=sh_r_z,
            walk_phase=walk_phase, rag_flail=rag_flail, foot_lunge=foot_lunge,
            leg_l_ang=leg_l_ang, leg_r_ang=leg_r_ang, leg_l_roll=leg_l_roll, leg_r_roll=leg_r_roll,
            knee_l_ang=knee_l_ang, knee_r_ang=knee_r_ang,
            arm_r=_arm_r, arm_l=_arm_l, clamp_weapon_r_ground=is_rolling,
        )
        tj = eval_skeleton(teehee_pose, TEEHEE_RIG, px, py, pz, yaw, terrain_h_fn=terrain_h)
        p_root = tj["pelvis"]
        u_torso_mat = tj["torso"]
        h_root = tj["head"]
        if show_player:
            t_em = (0.95 * (min(1.0, player_hit_flash / 0.28) ** 1.6)) if player_hit_flash > 0.0 else 0.0
            p_glint = min(1.35, parry_flash_timer * 5.2) if parry_flash_timer > 0.0 else 0.0
            body_em = max(t_em, p_glint * 0.22)
            draw(lower_skirt, p_root, tex=tex_chain, emissive=body_em)
            draw(upper_torso, u_torso_mat, tex=tex_armor, emissive=body_em)
            draw(dark_belt, p_root, emissive=body_em)
            draw(gold_buckle, p_root @ mat4_translate(0, 0.44, 0.145), emissive=0.12 + body_em)
            # Black Knight V-Chevron Breastplate (front & back!)
            draw(bk_chevron, u_torso_mat @ mat4_translate(0.0, 0.73, 0.155) @ mat4_scale(1.0, 1.0, 0.45), emissive=0.06 + body_em)
            draw(bk_chevron, u_torso_mat @ mat4_translate(0.0, 0.73, -0.155) @ mat4_scale(1.0, 1.0, 0.45), emissive=0.06 + body_em)
            # High Spiked Black Knight Gothic Collar wings framing her neck & cherry hat!
            for s_col in (-1.0, 1.0):
                draw(bk_collar_wing, u_torso_mat @ mat4_translate(s_col * 0.13, 0.79, -0.05) @ mat4_rot_z(-s_col * 0.36) @ mat4_rot_x(-0.22), tex=tex_armor, emissive=0.08 + body_em)
                # Broad Layered Gothic Pauldrons articulating with each clavicle/shoulder!
                sh_y = sh_l_y if s_col < 0 else sh_r_y
                sh_z = sh_l_z if s_col < 0 else sh_r_z
                draw(bk_pauldron_top, u_torso_mat @ mat4_translate(s_col * 0.24, 0.74 + sh_y, sh_z) @ mat4_rot_y(-s_col * sh_z * 2.4) @ mat4_rot_z(-s_col * (0.42 - sh_y * 2.5)), tex=tex_armor, emissive=0.08 + body_em)
                draw(bk_pauldron_mid, u_torso_mat @ mat4_translate(s_col * 0.26, 0.71 + sh_y, sh_z) @ mat4_rot_y(-s_col * sh_z * 2.4) @ mat4_rot_z(-s_col * (0.48 - sh_y * 2.5)), emissive=0.10 + body_em)
                # Curved Gothic Side Hip Tassets dynamically flaring with leg strides & lunges!
                _leg_sw = (leg_l_ang if s_col < 0 else leg_r_ang) if foot_lunge else (np.sin(walk_phase) * 0.42 * (-s_col) if walk_phase > 0 else 0.0)
                _tas_flare = 0.24 + abs(_leg_sw) * 0.34
                _tas_pitch = float(np.clip(_leg_sw * 0.45, -0.45, 0.45))
                draw(bk_tasset, p_root @ mat4_translate(s_col * 0.165, 0.41, 0.0) @ mat4_rot_x(_tas_pitch) @ mat4_rot_z(s_col * _tas_flare), tex=tex_armor, emissive=0.06 + body_em)
            # Split Front & Back Gothic Faulds swinging cleanly with stride/lunge (zero thigh clipping!)
            _stride_amp = max(abs(leg_l_ang), abs(leg_r_ang)) if foot_lunge else (abs(np.sin(walk_phase)) * 0.40 if walk_phase > 0 else 0.0)
            draw(bk_fauld, p_root @ mat4_translate(0.0, 0.41, 0.135) @ mat4_rot_x(-0.14 - _stride_amp * 0.45), tex=tex_chain, emissive=0.04 + body_em)
            draw(bk_fauld, p_root @ mat4_translate(0.0, 0.41, -0.135) @ mat4_rot_x(0.16 + _stride_amp * 0.42), tex=tex_chain, emissive=0.04 + body_em)

            draw(skin_head, h_root, emissive=body_em)
            # Option 4: Glinting knight eyes + expressive brows peeking under her cherry crochet hat!
            _th_brow_a = 0.24 if show_slash else 0.08
            for _sx_te in (-0.056, 0.056):
                draw(teehee_eye, h_root @ mat4_translate(_sx_te, 0.024, 0.140), emissive=1.15 + body_em)
                draw(teehee_eye_glint, h_root @ mat4_translate(_sx_te - 0.005, 0.030, 0.154), emissive=1.85)
                draw(teehee_brow, h_root @ mat4_translate(_sx_te, 0.048, 0.142) @ mat4_rot_z(-np.sign(_sx_te) * _th_brow_a), emissive=body_em)
            # Flowing 5-lock wavy soft silky hair trailing behind her cherry cap!
            _hb_dir = -(h_root[:3, 2])
            _hb_right = h_root[:3, 0]
            for _hci, (_hx, _hz) in enumerate(((-0.110, -0.075), (-0.058, -0.112), (0.0, -0.122), (0.058, -0.112), (0.110, -0.075))):
                _h_anch = (h_root @ np.array([_hx, 0.032, _hz, 1.0], dtype=np.float32))[:3]
                _wave_side = np.sin(t * 4.2 + _hci * 1.35) * 1.15
                _hb_wind = _hb_dir * (3.2 + 0.5 * np.cos(t * 2.8 + _hci)) + _hb_right * _wave_side + np.array([0.0, -0.5, 0.0], dtype=np.float32)
                hair_chains[_hci].step(_h_anch, max(1e-4, dt_p), terrain_h_fn=terrain_h, wind_vec=_hb_wind)
                for _si, _sm in enumerate(hair_chains[_hci].segment_matrices(0.105)):
                    _w_curl = np.sin(t * 5.0 + _hci * 1.4 + _si * 1.55) * 0.22
                    _seg_m = _sm @ mat4_rot_z(_w_curl) @ mat4_rot_x(np.cos(t * 4.5 + _si * 1.3) * 0.14)
                    _h_mesh = hair_seg_top if _si == 0 else (hair_seg_tip if _si >= 3 else hair_seg_mid)
                    draw(_h_mesh, _seg_m, tex=tex_velvet, emissive=body_em + 0.06)
            draw(link_cap, h_root @ mat4_translate(0, 0.065, -0.01) @ mat4_rot_x(-0.10), tex_hat, emissive=body_em)
            draw(hat_stem, h_root @ mat4_translate(-0.032, 0.195, -0.20) @ mat4_rot_z(0.28), emissive=body_em)
            draw(hat_stem, h_root @ mat4_translate(0.032, 0.195, -0.20) @ mat4_rot_z(-0.28), emissive=body_em)
            draw(hat_cherry, h_root @ mat4_translate(-0.048, 0.145, -0.21), emissive=0.20 + body_em)
            draw(hat_cherry, h_root @ mat4_translate(0.048, 0.145, -0.21), emissive=0.20 + body_em)

            # Back sheath removed cleanly per user request
            if sword_on_back:
                bs_mat = u_torso_mat @ mat4_translate(0.16, 0.96, -0.22) @ mat4_rot_z(np.pi - 0.52)
                draw(gs_pommel, bs_mat @ mat4_translate(0, -0.18, 0), emissive=body_em)
                draw(gs_grip, bs_mat, emissive=body_em)
                draw(gs_guard, bs_mat @ mat4_translate(0, 0.19, 0), emissive=body_em)
                draw(gs_blade, bs_mat @ mat4_translate(0, 0.22, 0), emissive=body_em)
            # Glowing belt lantern on her left hip (shield removed for a lighter outfit!)
            l_sway = np.sin(t * 7.0) * 0.14 if walk_phase > 0 else np.sin(t * 2.5) * 0.04
            lan_mat = p_root @ mat4_translate(-0.165, 0.36, 0.07) @ mat4_rot_x(l_sway)
            draw(lantern_frame, lan_mat @ mat4_translate(0, 0.08, 0) @ mat4_scale(1.0, 0.22, 1.0), emissive=body_em)
            draw(lantern_frame, lan_mat @ mat4_translate(0, -0.08, 0) @ mat4_scale(1.0, 0.22, 1.0), emissive=body_em)
            draw(lantern_core, lan_mat, emissive=1.35)
            bb_rot_l = np.eye(4, dtype=np.float32)
            bb_rot_l[:3, :3] = view[:3, :3].T
            lan_w = (lan_mat @ np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float32))[:3]
            fbo.depth_mask = False
            draw(glow_quad, mat4_translate(lan_w[0], lan_w[1], lan_w[2]) @ bb_rot_l @ mat4_scale(0.62, 0.62, 1.0), alpha=0.45, is_glow=1, glow_col=(1.0, 0.72, 0.28))
            fbo.depth_mask = True

            # Articulated 2-bone Arms & Legs via rig.draw_limbs() with ornate Gothic filigree armor texture + 3D knee-cops & greave ridges!
            def _teehee_armor_draw(mesh, model_mat, **kw):
                kw.setdefault("tex", tex_armor)
                draw(mesh, model_mat, **kw)
            draw_limbs(_teehee_armor_draw, tj, {
                "upper_arm": upper_arm_mesh, "elbow": elbow_joint, "forearm": forearm_mesh,
                "thigh": thigh_mesh, "knee": knee_joint, "shin": shin_boot_mesh,
            }, emissive=body_em)
            for _hk in ("l", "r"):
                draw(gauntlet_hand, tj[f"hand_{_hk}"] @ mat4_translate(0.0, 0.02, 0.02), tex=tex_armor, emissive=body_em)
            for _fk in ("l", "r"):
                draw(teehee_knee_cop, tj[f"knee_{_fk}"] @ mat4_translate(0.0, 0.00, 0.072), tex=tex_armor, emissive=body_em + 0.06)
                draw(teehee_greave_ridge, tj[f"knee_{_fk}"] @ mat4_translate(0.0, -0.22, 0.068), tex=tex_armor, emissive=body_em + 0.04)
                draw(sabaton_boot, tj[f"foot_{_fk}"] @ mat4_translate(0.0, 0.035, 0.02) @ mat4_rot_x(np.pi * 0.5), tex=tex_armor, emissive=body_em)
            if sword_in_hand:
                sw_mat = tj["weapon_r"]
                sw_em = max(body_em * 0.6, p_glint)
                draw(gs_pommel, sw_mat @ mat4_translate(0, -0.18, 0), tex=tex_sword, emissive=sw_em * 0.7)
                draw(gs_grip, sw_mat, emissive=sw_em * 0.5)
                draw(gs_guard, sw_mat @ mat4_translate(0, 0.19, 0), tex=tex_sword, emissive=sw_em)
                draw(gs_blade, sw_mat @ mat4_translate(0, 0.22, 0), tex=tex_sword, emissive=sw_em)

            if show_slash:
                if not prev_slash_sfx:
                    sfx_events.append(("whoosh", i / FPS))
                    p_slam_sfx_fired = False
                base_w = socket_world_pos(tj, "weapon_r_raw", (0.0, 0.28, 0.0))
                tip_w = socket_world_pos(tj, "weapon_r_raw", (0.0, 1.96, 0.0))
                trail_history.append([base_w, tip_w, 0.0])
                if ground_slam_dust:
                    if not p_slam_sfx_fired:
                        p_slam_sfx_fired = True
                        sfx_events.append(("slam", i / FPS))
                        shockwaves.append({
                            "pos": np.array([tip_w[0], terrain_h(tip_w[0], tip_w[2]) + 0.06, tip_w[2]], dtype=np.float32),
                            "age": 0.0, "life": 0.38, "max_r": 2.4, "col": (1.0, 0.72, 0.94),
                        })
                    for _ in range(3):
                        dust_puffs.append({
                            "pos": np.array([tip_w[0] + float(rng.uniform(-0.22, 0.22)), terrain_h(tip_w[0], tip_w[2]) + 0.14, tip_w[2] + float(rng.uniform(-0.22, 0.22))], dtype=np.float32),
                            "vel": np.array([float(rng.uniform(-1.6, 1.6)), float(rng.uniform(0.5, 1.4)), float(rng.uniform(-1.6, 1.6))], dtype=np.float32),
                            "age": 0.0, "life": 0.55,
                        })
            prev_slash_sfx = bool(show_slash)
            if ai_state in ("ROLL", "DODGE_LEFT", "DODGE_RIGHT", "DODGE_BACK") and (i % 2 == 0):
                afterimages.append({
                    "kind": "teehee", "joints": tj, "sword_in_hand": sword_in_hand,
                    "age": 0.0, "life": 0.22,
                })
                if len(afterimages) > 10:
                    afterimages.pop(0)

        if DEMO_BIG:
            draw(shadow_mesh, mat4_translate(bg_x, terrain_h(bg_x, bg_z) + 0.03, bg_z) @ mat4_scale(1.10, 1.0, 1.10))
            bgj = eval_skeleton(bg_pose, MR_BIG_RIG, bg_x, bg_y, bg_z, bg_yaw, terrain_h_fn=terrain_h)
            draw_mr_big(draw, bgj, mr_big_meshes, bg_pose, t=bt_d, actor=big_demo_actor)

        if DEMO_MOLE:
            draw(shadow_mesh, mat4_translate(ml_x, terrain_h(ml_x, ml_z) + 0.03, ml_z) @ mat4_scale(1.65, 1.0, 1.65))
            mlj = eval_skeleton(ml_pose, MR_MOLE_RIG, ml_x, ml_y, ml_z, ml_yaw, terrain_h_fn=terrain_h)
            draw_mr_mole(draw, mlj, mr_mole_meshes, ml_pose, t=mt_m, actor=mole_demo_actor)

        if DEMO_WHIP or DEMO_SACK:
            draw(shadow_mesh, mat4_translate(cw_x, terrain_h(cw_x, cw_z) + 0.03, cw_z) @ mat4_scale(1.05, 1.0, 1.05))
            cwj = eval_skeleton(cw_pose, CANDLE_WRAITH_RIG, cw_x, cw_y, cw_z, cw_yaw, terrain_h_fn=terrain_h)
            if DEMO_WHIP:
                draw_candle_whip(draw, cwj, candle_wraith_meshes, cw_pose, t=ct_d, actor=candle_demo_actor)
            else:
                draw_candle_sack(draw, cwj, candle_wraith_meshes, cw_pose, t=ct_d, actor=candle_demo_actor)

        if DEMO_MINION:
            draw(shadow_mesh, mat4_translate(min_x, terrain_h(min_x, min_z) + 0.03, min_z) @ mat4_scale(0.95, 1.0, 0.95))
            mj = eval_skeleton(m_pose, MR_MINION_RIG, min_x, min_y, min_z, min_yaw, terrain_h_fn=terrain_h)
            draw_mr_minion(draw, mj, mr_minion_meshes, m_pose, t=mt, actor=minion_demo_actor)

        if DEMO_BEAR:
            draw(shadow_mesh, mat4_translate(bear_x, terrain_h(bear_x, bear_z) + 0.03, bear_z) @ mat4_scale(1.45, 1.0, 1.45))
            bj = eval_skeleton(b_pose, HAM_BEAR_RIG, bear_x, bear_y, bear_z, bear_yaw, terrain_h_fn=terrain_h)
            draw_ham_bear(draw, bj, ham_bear_meshes, b_pose, t=bt)
            if b_state == "DOUBLE_SLAM" and 0.52 < b_u < 0.62:
                cam_shake = max(cam_shake, 0.22)
                for _hk in ("hand_r", "hand_l"):
                    _hp = socket_world_pos(bj, _hk)
                    for _ in range(2):
                        dust_puffs.append({
                            "pos": np.array([_hp[0] + float(rng.uniform(-0.25, 0.25)), terrain_h(_hp[0], _hp[2]) + 0.12, _hp[2] + float(rng.uniform(-0.25, 0.25))], dtype=np.float32),
                            "vel": np.array([float(rng.uniform(-2.0, 2.0)), float(rng.uniform(0.6, 1.6)), float(rng.uniform(-2.0, 2.0))], dtype=np.float32),
                            "age": 0.0, "life": 0.55,
                        })
            elif b_state == "CRAB_KICK" and ((0.23 < b_u < 0.30) or (0.55 < b_u < 0.64)):
                if 0.23 < b_u < 0.30:
                    cam_shake = max(cam_shake, 0.16)
                _dk = "hand_r" if b_u < 0.45 else "foot_r"
                _hp = socket_world_pos(bj, _dk)
                for _ in range(2):
                    dust_puffs.append({
                        "pos": np.array([_hp[0] + float(rng.uniform(-0.18, 0.18)), terrain_h(_hp[0], _hp[2]) + 0.10, _hp[2] + float(rng.uniform(-0.18, 0.18))], dtype=np.float32),
                        "vel": np.array([float(rng.uniform(-1.6, 1.6)), float(rng.uniform(0.5, 1.3)), float(rng.uniform(-1.6, 1.6))], dtype=np.float32),
                        "age": 0.0, "life": 0.45,
                    })
            elif b_state == "TURKEY_HOOK_3" and (0.49 < b_u < 0.59):
                cam_shake = max(cam_shake, 0.28)
                _hp = socket_world_pos(bj, "hand_l")
                for _ in range(4):
                    dust_puffs.append({
                        "pos": np.array([_hp[0] + float(rng.uniform(-0.28, 0.28)), terrain_h(_hp[0], _hp[2]) + 0.12, _hp[2] + float(rng.uniform(-0.28, 0.28))], dtype=np.float32),
                        "vel": np.array([float(rng.uniform(-2.4, 2.4)), float(rng.uniform(0.8, 2.0)), float(rng.uniform(-2.4, 2.4))], dtype=np.float32),
                        "age": 0.0, "life": 0.58,
                    })
            elif b_state == "TURKEY_JAB" and (0.43 < b_u < 0.56):
                cam_shake = max(cam_shake, 0.24)
                _hp = socket_world_pos(bj, "foot_l")
                for _ in range(3):
                    dust_puffs.append({
                        "pos": np.array([_hp[0] + float(rng.uniform(-0.18, 0.18)), terrain_h(_hp[0], _hp[2]) + 0.08, _hp[2] + float(rng.uniform(-0.18, 0.18))], dtype=np.float32),
                        "vel": np.array([float(rng.uniform(-1.2, 1.2)), float(rng.uniform(0.4, 1.1)), float(rng.uniform(1.8, 3.6))], dtype=np.float32),
                        "age": 0.0, "life": 0.50,
                    })

        if not show_slash:
            prev_blade_base = None
            prev_blade_tip = None

        # Apply Melee-style Momentum Carryover slide during attacks & 2H guard + track frame velocity!
        if not MOVESET_DEMO and (abs(ai_carry_vx) > 0.05 or abs(ai_carry_vz) > 0.05):
            if ai_state in ALL_ATTACK_STATES or ai_state == "GUARD":
                ai_start_pos[0] += ai_carry_vx * dt_p
                ai_start_pos[1] += ai_carry_vz * dt_p
                ai_px += ai_carry_vx * dt_p
                ai_pz += ai_carry_vz * dt_p
                if np.hypot(ai_carry_vx, ai_carry_vz) > 1.35 and (i % 3 == 0):
                    dust_puffs.append({
                        "pos": np.array([ai_px + float(rng.uniform(-0.14, 0.14)), terrain_h(ai_px, ai_pz) + 0.08, ai_pz + float(rng.uniform(-0.14, 0.14))], dtype=np.float32),
                        "vel": np.array([-ai_carry_vx * 0.35, float(rng.uniform(0.35, 0.85)), -ai_carry_vz * 0.35], dtype=np.float32),
                        "age": 0.0, "life": 0.36,
                    })
                _fric = float(np.exp(-6.8 * dt_p))
                ai_carry_vx *= _fric
                ai_carry_vz *= _fric
            else:
                ai_carry_vx, ai_carry_vz = 0.0, 0.0
        if not MOVESET_DEMO:
            ai_vel_x = (ai_px - ai_prev_px) / max(1e-4, dt_p)
            ai_vel_z = (ai_pz - ai_prev_pz) / max(1e-4, dt_p)
            ai_prev_px, ai_prev_pz = ai_px, ai_pz
        if parry_flash_timer > 0.0:
            parry_flash_timer = max(0.0, parry_flash_timer - dt_p)

        # --- Generic Articulated Enemies / Bosses: Render + Exact 3D Swept Capsule Combat ---
        if generic_enemies:
            if estus_flasks > 0 and player_hp <= 28.0 and ai_state in ("APPROACH", "DISENGAGE"):
                estus_flasks -= 1
                player_hp = min(max_hp, player_hp + 58.0)
                for _ in range(12):
                    spark_puffs.append({
                        "pos": np.array([ai_px + float(rng.uniform(-0.22, 0.22)), py + float(rng.uniform(0.3, 1.2)), ai_pz + float(rng.uniform(-0.22, 0.22))], dtype=np.float32),
                        "vel": np.array([float(rng.uniform(-1.2, 1.2)), float(rng.uniform(1.8, 3.6)), float(rng.uniform(-1.2, 1.2))], dtype=np.float32),
                        "age": 0.0, "life": 0.45,
                    })
            _is_hvy_p = (ai_state in HEAVY_ATTACK_STATES) if (show_player and show_slash) else False
            _is_lnch_p = (ai_state in ("HEAVY_VERTICAL", "HEAVY_HORIZONTAL")) if (show_player and show_slash) else False
            _p_dmg = (equipped_weapon["heavy_dmg"] if _is_hvy_p else equipped_weapon["light_dmg"]) * (6 if DEMO_FIGHT else 1) * player_stats.attack_mult(equipped_weapon, two_handed=True)
            if DEMO_LEVEL:
                level_stage_t += dt_p
                _p_dmg *= 1.55
                _stale_lim = 36.0 if DURATION >= 240.0 else 16.0
                if level_stage_idx < len(level_stages) - 1 and level_stage_t > _stale_lim:
                    _p_dmg += 42.0
            _p_poise = (equipped_weapon["heavy_poise_dmg"] if _is_hvy_p else equipped_weapon["light_poise_dmg"]) * player_stats.poise_dmg_mult(two_handed=True)
            _p_guard = (ai_state == "GUARD")
            _p_parry = (ai_state == "GUARD" and ai_timer < player_stats.parry_window)
            _u_ai = ai_timer / max(0.01, ai_dur)
            _adp_b = player_stats.dodge_iframe_bonus
            _in_dodge_iframes = (
                (ai_state == "ROLL" and 0.06 <= _u_ai <= 0.65 + _adp_b)
                or (ai_state in ("DODGE_LEFT", "DODGE_RIGHT", "DODGE_BACK") and 0.06 <= _u_ai <= 0.56 + _adp_b)
            )
            _p_vuln = (invuln_timer <= 0.0 and not _in_dodge_iframes and ai_state not in ("FLINCH", "LAUNCHED", "GRABBED", "GUARD"))
            for ge in generic_enemies:
                _ev = render_and_collide_actor(
                    ge, i, t, draw, shadow_mesh, terrain_h, rng,
                    show_player=show_player, tj=(tj if show_player else None),
                    player_can_hit=(show_slash and not ai_hit_done and teehee_hitstop <= 0.0),
                    player_is_heavy=_is_hvy_p,
                    player_dmg=_p_dmg,
                    player_poise_dmg=_p_poise,
                    prev_blade_base=prev_blade_base,
                    prev_blade_tip=prev_blade_tip,
                    player_vulnerable=_p_vuln,
                    player_pos=(ai_px, ai_pz),
                    blood_puffs=blood_puffs,
                    dust_puffs=dust_puffs,
                    player_is_launcher=_is_lnch_p,
                    player_guarding=_p_guard,
                    player_parrying=_p_parry,
                )
                cam_shake = max(cam_shake, _ev["cam_shake"])
                teehee_hitstop = max(teehee_hitstop, _ev["teehee_hitstop"])
                if _ev["actor_hit"]:
                    ai_hit_done = True
                    sfx_events.append(("hit_heavy" if _is_hvy_p else "hit_light", i / FPS))
                    if _is_lnch_p:
                        slowmo_timer = max(slowmo_timer, 0.26)
                        cam_zoom_punch = max(cam_zoom_punch, 0.85)
                        shockwaves.append({
                            "pos": np.array([ge["x"], terrain_h(ge["x"], ge["z"]) + 0.08, ge["z"]], dtype=np.float32),
                            "age": 0.0, "life": 0.40, "max_r": 2.7, "col": (1.0, 0.78, 0.96),
                        })
                if _ev["grab_pos"] is not None:
                    ai_grab_pos = _ev["grab_pos"]
                if _ev["grab_tick_dmg"] > 0.0:
                    player_hp = max(4.0, player_hp - _ev["grab_tick_dmg"])
                    player_hit_flash = 0.30
                if _ev["player_grabbed"]:
                    ai_state = "GRABBED"
                    ai_timer = 0.0
                    ai_dur = 2.5
                    ai_grab_pos = _ev["grab_pos"]
                    player_hit_flash = 0.35
                    sfx_events.append(("grab", i / FPS))
                    cam_zoom_punch = max(cam_zoom_punch, 0.75)
                    _p_vuln = False
                elif _ev["grab_release"] and ai_state == "GRABBED":
                    # Yeet Mr. Teehee across the clearing into Melee LAUNCHED + ground bounce!
                    _fx_g, _fz_g = float(np.sin(ge["yaw"])), float(np.cos(ge["yaw"]))
                    ai_state = "LAUNCHED"
                    ai_timer = 0.0
                    ai_dur = 2.5
                    ai_launch_y = max(terrain_h(ai_px, ai_pz) + 0.9, float(ai_grab_pos[1]) if ai_grab_pos is not None else 1.2)
                    ai_launch_vel = (_fx_g * 5.2, 4.6, _fz_g * 5.2)
                    ai_launch_bounces = 0
                    ai_grab_pos = None
                    invuln_timer = 0.65
                    sfx_events.append(("hit_heavy", i / FPS))
                    slowmo_timer = max(slowmo_timer, 0.22)
                elif _ev["player_parried"]:
                    # Sekiro / Dark Souls Just-Guard Parry! Zero HP chip + golden spark burst + slow-mo punch-in + counter-cancel!
                    player_stamina = max(0.0, player_stamina - _ev["player_stam_dmg"])
                    stamina_delay = 0.25
                    parry_flash_timer = 0.24
                    guard_recoil = 0.45
                    ai_timer = max(ai_timer, ai_dur - 0.12)
                    dodge_cd = 0.0
                    atk_cd = 0.0
                    sfx_events.append(("parry", i / FPS))
                    slowmo_timer = max(slowmo_timer, 0.28)
                    cam_zoom_punch = max(cam_zoom_punch, 0.92)
                    _sp_pt = _ev["hit_pt"] if _ev["hit_pt"] is not None else np.array([ai_px, py + 0.9, ai_pz], dtype=np.float32)
                    shockwaves.append({
                        "pos": np.array([_sp_pt[0], terrain_h(_sp_pt[0], _sp_pt[2]) + 0.08, _sp_pt[2]], dtype=np.float32),
                        "age": 0.0, "life": 0.36, "max_r": 2.6, "col": (1.0, 0.94, 0.56),
                    })
                    for _ in range(18):
                        spark_puffs.append({
                            "pos": _sp_pt.copy() + np.array([float(rng.uniform(-0.08, 0.08)), float(rng.uniform(-0.08, 0.08)), float(rng.uniform(-0.08, 0.08))], dtype=np.float32),
                            "vel": np.array([float(rng.uniform(-6.2, 6.2)), float(rng.uniform(1.4, 5.8)), float(rng.uniform(-6.2, 6.2))], dtype=np.float32),
                            "age": 0.0, "life": float(rng.uniform(0.24, 0.44)),
                        })
                    _p_vuln = False
                elif _ev["player_blocked"]:
                    # Dark Souls 2H Greatsword Block: 25% chip HP + END-scaled stamina drain + clank sparks (or GUARD_BREAK at 0 stam!)
                    player_hp = max(4.0, player_hp - _ev["player_dmg"])
                    player_stamina = max(0.0, player_stamina - _ev["player_stam_dmg"] * player_stats.guard_stam_mult)
                    stamina_delay = 0.55
                    guard_recoil = 1.0
                    sfx_events.append(("block", i / FPS))
                    _sp_pt = _ev["hit_pt"] if _ev["hit_pt"] is not None else np.array([ai_px, py + 0.9, ai_pz], dtype=np.float32)
                    for _ in range(10):
                        spark_puffs.append({
                            "pos": _sp_pt.copy() + np.array([float(rng.uniform(-0.08, 0.08)), float(rng.uniform(-0.08, 0.08)), float(rng.uniform(-0.08, 0.08))], dtype=np.float32),
                            "vel": np.array([float(rng.uniform(-4.4, 4.4)), float(rng.uniform(0.9, 4.2)), float(rng.uniform(-4.4, 4.4))], dtype=np.float32),
                            "age": 0.0, "life": float(rng.uniform(0.20, 0.38)),
                        })
                    if player_stamina <= 0.0:
                        sfx_events.append(("guard_break", i / FPS))
                        shockwaves.append({
                            "pos": np.array([ai_px, terrain_h(ai_px, ai_pz) + 0.08, ai_pz], dtype=np.float32),
                            "age": 0.0, "life": 0.42, "max_r": 2.8, "col": (1.0, 0.48, 0.52),
                        })
                        start_ai_move("GUARD_BREAK")
                    _p_vuln = False
                elif _ev["player_hit"]:
                    _is_hvy_e = _ev["player_hit_heavy"]
                    player_hp = max(4.0, player_hp - _ev["player_dmg"])
                    invuln_timer = 0.55
                    player_hit_flash = 0.45
                    sfx_events.append(("hit_heavy" if _is_hvy_e else "hit_light", i / FPS))
                    _kdx, _kdz = ai_px - ge["x"], ai_pz - ge["z"]
                    _kd = float(np.hypot(_kdx, _kdz)) + 1e-6
                    if _ev["player_launched"]:
                        # Melee-style 3D Launch + Ground Bounce + Tech-Roll!
                        ai_state = "LAUNCHED"
                        ai_timer = 0.0
                        ai_dur = 2.5
                        ai_launch_y = terrain_h(ai_px, ai_pz) + 0.72
                        ai_launch_vel = ((_kdx / _kd) * 4.8, 5.4, (_kdz / _kd) * 4.8)
                        ai_launch_bounces = 0
                        slowmo_timer = max(slowmo_timer, 0.24)
                        cam_zoom_punch = max(cam_zoom_punch, 0.80)
                        shockwaves.append({
                            "pos": np.array([ai_px, terrain_h(ai_px, ai_pz) + 0.08, ai_pz], dtype=np.float32),
                            "age": 0.0, "life": 0.38, "max_r": 2.4, "col": (1.0, 0.62, 0.86),
                        })
                    else:
                        ai_state = "FLINCH"
                        ai_timer = 0.0
                        ai_dur = 0.46 if _is_hvy_e else 0.34
                        ai_start_pos = np.array([ai_px, ai_pz], dtype=np.float32)
                        ai_move_dir = np.array([_kdx / _kd, _kdz / _kd], dtype=np.float32)
                    _p_vuln = False
            if DEMO_LEVEL:
                for _dg in generic_enemies:
                    if _dg["hp"] <= 0 and not _dg.get("dying", False):
                        _dg["dying"] = True
                        _dg["death_t"] = 0.0
                        _dg["death_dur"] = 1.45
                        _dx_k, _dz_k = _dg["x"], _dg["z"]
                        _dy_k = terrain_h(_dx_k, _dz_k) + 0.65
                        slowmo_timer = max(slowmo_timer, 0.30)
                        cam_zoom_punch = max(cam_zoom_punch, 0.88)
                        sfx_events.append(("hit_heavy", i / FPS))
                        shockwaves.append({
                            "pos": np.array([_dx_k, terrain_h(_dx_k, _dz_k) + 0.10, _dz_k], dtype=np.float32),
                            "age": 0.0, "life": 0.62, "max_r": 3.8, "col": (1.0, 0.86, 0.52),
                        })
                        for _ in range(18):
                            spark_puffs.append({
                                "pos": np.array([_dx_k + float(rng.uniform(-0.35, 0.35)), _dy_k + float(rng.uniform(-0.2, 0.8)), _dz_k + float(rng.uniform(-0.35, 0.35))], dtype=np.float32),
                                "vel": np.array([float(rng.uniform(-3.2, 3.2)), float(rng.uniform(1.6, 4.8)), float(rng.uniform(-3.2, 3.2))], dtype=np.float32),
                                "age": 0.0, "life": 0.62,
                            })
                _finished_dying = [ge for ge in generic_enemies if ge.get("dying", False) and ge.get("death_t", 0.0) >= ge.get("death_dur", 1.45)]
                if _finished_dying:
                    generic_enemies = [ge for ge in generic_enemies if ge not in _finished_dying]
                    if not generic_enemies:
                        # Stage cleared! Breather heal + advance down the Shadow Forest trail to the next encounter!
                        player_hp = min(max_hp, player_hp + max_hp * 0.52)
                        player_stamina = max_stamina
                        estus_flasks = min(9, estus_flasks + 1)
                        level_stage_idx += 1
                        level_stage_t = 0.0
                        if level_stage_idx < len(level_stages):
                            _ls_name, _ls_spec, _ls_meshes, _ls_hp = level_stages[level_stage_idx]
                            _nx = float(np.clip(ai_px + rng.uniform(-2.8, 2.8), -5.5, 5.5))
                            _nz = ai_pz - 28.0
                            _ng = spawn_actor(_ls_spec, _nx, _nz, 0.0, terrain_h, _ls_meshes)
                            _ng["max_hp"] = _ls_hp
                            _ng["hp"] = _ls_hp
                            _ng["hp_trail"] = float(_ls_hp)
                            _ng["allow_death"] = True
                            _ng["idle_wait"] = True
                            if _ls_spec.is_boss:
                                boss_hp_trail = float(_ls_hp)
                                last_boss_hp = int(_ls_hp)
                                last_boss_tr = int(_ls_hp)
                                tex_boss_hud.write(make_boss_hud_image(_ls_spec.display_name or "BOSS", float(_ls_hp), float(_ls_hp)).tobytes())
                            generic_enemies.append(_ng)
                            print(f"  [{i / FPS:.1f}s] Stage {level_stage_idx} CLEARED! Spawning {_ls_name} (HP {_ls_hp}) at ({_nx:.1f}, {_nz:.1f})", flush=True)
                        else:
                            print(f"  [{i / FPS:.1f}s] LEVEL COMPLETE! All 6 encounters including Boss Mr. Mole defeated!", flush=True)

        if show_player and show_slash:
            prev_blade_base = socket_world_pos(tj, "weapon_r_raw", (0.0, 0.28, 0.0))
            prev_blade_tip  = socket_world_pos(tj, "weapon_r_raw", (0.0, 1.96, 0.0))

        # OoT Motion-Blur Black & Pink Action Trail Ribbon
        trail_life = 0.28
        new_trail = []
        for tr in trail_history:
            tr[2] += dt_p
            if tr[2] < trail_life:
                new_trail.append(tr)
        trail_history = new_trail
        if len(trail_history) >= 2:
            t_verts = []
            for k_t in range(len(trail_history) - 1):
                b0, tp0, a0 = trail_history[k_t]
                b1, tp1, a1 = trail_history[k_t + 1]
                if abs(a0 - a1) > 0.08:
                    continue
                u0 = max(0.0, 1.0 - a0 / trail_life)
                u1 = max(0.0, 1.0 - a1 / trail_life)
                for pt, uu, vv in (
                    (b0, u0, 0.0), (tp0, u0, 1.0), (tp1, u1, 1.0),
                    (b0, u0, 0.0), (tp1, u1, 1.0), (b1, u1, 0.0),
                    (b0, u0, 0.0), (tp1, u1, 1.0), (tp0, u0, 1.0),
                    (b0, u0, 0.0), (b1, u1, 0.0), (tp1, u1, 1.0),
                ):
                    t_verts.extend([pt[0], pt[1], pt[2], 0.0, 1.0, 0.0, uu, vv, 1.0, 1.0, 1.0])
            if t_verts:
                t_vao = upload_mesh(np.array(t_verts, dtype=np.float32))
                fbo.depth_mask = False
                draw(t_vao, mat4_identity(), is_trail=1)
                fbo.depth_mask = True
                t_vao.release()

        # Ground-slam / ground-scrape dust puffs!
        new_dust = []
        for dp in dust_puffs:
            dp["age"] += dt_p
            if dp["age"] < dp["life"]:
                dp["pos"] += dp["vel"] * dt_p
                dp["vel"] *= 0.92
                sc_d = 0.65 + (dp["age"] / dp["life"]) * 0.95
                al_d = max(0.0, 0.72 * (1.0 - dp["age"] / dp["life"]))
                draw(roll_dust, mat4_translate(dp["pos"][0], dp["pos"][1], dp["pos"][2]) @ mat4_scale(sc_d, sc_d * 0.7, sc_d), alpha=al_d)
                new_dust.append(dp)
        dust_puffs = new_dust

        # Blood puffs
        new_blood = []
        for bl in blood_puffs:
            bl["age"] += dt_p
            if bl["age"] < bl["life"]:
                bl["vel"][1] -= 4.2 * dt_p
                bl["pos"] += bl["vel"] * dt_p
                sc = max(0.05, 1.0 - (bl["age"] / bl["life"]) * 0.85)
                gh_b = terrain_h(bl["pos"][0], bl["pos"][2])
                draw(blood_puff, mat4_translate(bl["pos"][0], max(gh_b + 0.05, bl["pos"][1]), bl["pos"][2]) @ mat4_scale(sc, sc, sc))
                new_blood.append(bl)
        blood_puffs = new_blood

        # Directional golden-white metallic sparks (parry / greatsword block!)
        new_sparks = []
        for sp in spark_puffs:
            sp["age"] += dt_p
            if sp["age"] < sp["life"]:
                sp["vel"][1] -= 11.5 * dt_p
                sp["pos"] += sp["vel"] * dt_p
                al_sp = max(0.0, 1.0 - (sp["age"] / sp["life"]) ** 1.3)
                vx, vy, vz = float(sp["vel"][0]), float(sp["vel"][1]), float(sp["vel"][2])
                spd = float(np.sqrt(vx * vx + vy * vy + vz * vz)) + 1e-6
                yaw_sp = float(np.arctan2(vx, vz))
                pitch_sp = float(np.arccos(np.clip(vy / spd, -1.0, 1.0)))
                len_sp = float(np.clip(spd * 0.16, 0.35, 1.45)) * (0.4 + 0.6 * al_sp)
                m_sp = (
                    mat4_translate(sp["pos"][0], sp["pos"][1], sp["pos"][2])
                    @ mat4_rot_y(yaw_sp)
                    @ mat4_rot_x(pitch_sp)
                    @ mat4_scale(0.85, len_sp, 0.85)
                )
                draw(spark_mesh, m_sp, emissive=2.1, alpha=al_sp)
                new_sparks.append(sp)
        spark_puffs = new_sparks

        # Expanding glowing ground shockwave rings (slams, launches, parries, bounces!)
        new_sw = []
        fbo.depth_mask = False
        for sw in shockwaves:
            sw["age"] += dt_p
            if sw["age"] < sw["life"]:
                u_sw = sw["age"] / sw["life"]
                r_sw = 0.35 + (sw["max_r"] - 0.35) * (1.0 - (1.0 - u_sw) ** 2.4)
                al_sw = max(0.0, 0.78 * (1.0 - u_sw) ** 1.4)
                draw(
                    shockwave_mesh,
                    mat4_translate(sw["pos"][0], sw["pos"][1], sw["pos"][2]) @ mat4_scale(r_sw, 1.0 + (1.0 - u_sw) * 1.4, r_sw),
                    emissive=1.55,
                    alpha=al_sw,
                )
                new_sw.append(sw)
        shockwaves = new_sw

        # Translucent neon-pink/violet glitch ghost afterimages (HAM_DASH, SLINKY_KICK, Teehee ROLL/DODGE!)
        new_ai_g = []
        for ag in afterimages:
            ag["age"] += dt_p
            if ag["age"] < ag["life"]:
                al_g = max(0.0, 0.32 * (1.0 - ag["age"] / ag["life"]) ** 1.2)
                def _ghost_draw(vao, model_mat, tex=None, emissive=0.0, alpha=1.0, **kw):
                    draw(vao, model_mat, tex=None, emissive=1.15, alpha=al_g)
                if ag["kind"] == "bear":
                    draw_ham_bear(_ghost_draw, ag["joints"], ham_bear_meshes, ag["pose"], t=ag["t"])
                else:
                    gj = ag["joints"]
                    _ghost_draw(lower_skirt, gj["pelvis"])
                    _ghost_draw(upper_torso, gj["torso"])
                    _ghost_draw(skin_head, gj["head"])
                    draw_limbs(_ghost_draw, gj, {
                        "upper_arm": upper_arm_mesh, "elbow": elbow_joint, "forearm": forearm_mesh,
                        "thigh": thigh_mesh, "knee": knee_joint, "shin": shin_boot_mesh,
                    })
                    if ag.get("sword_in_hand"):
                        _ghost_draw(gs_blade, gj["weapon_r"] @ mat4_translate(0, 0.22, 0))
                new_ai_g.append(ag)
        afterimages = new_ai_g
        fbo.depth_mask = True

        # Floating Pastel-Pink Recovery Heart Drops (classic Zelda blink-out in final 2.0s before despawning!)
        for hd in heart_drops:
            age_h = t - hd["t0"]
            if age_h > 6.5 and int(t * 16.0) % 2 == 0:
                continue
            hx, hz = hd["x"], hd["z"]
            pop = min(1.0, max(0.05, age_h / 0.30))
            hy = terrain_h(hx, hz) + 0.46 + np.sin(t * 4.5 + hx) * 0.10
            draw(heart_drop_mesh, mat4_translate(hx, hy, hz) @ mat4_rot_y(t * 3.0) @ mat4_scale(pop, pop, pop), emissive=0.58)

        # Navi Fairy (Bright Orb + 4 Translucent Wings + Soft Radial Billboard Glow!)
        n_mat = mat4_translate(navi_pos[0], navi_pos[1], navi_pos[2])
        flap = np.sin(t * 28.0) * 0.45
        draw(navi_core, n_mat, emissive=1.35)
        fbo.depth_mask = False
        draw(navi_wing_top, n_mat @ mat4_translate(0.03, 0.04, -0.02) @ mat4_rot_z(0.65 + flap), emissive=0.85, alpha=0.72)
        draw(navi_wing_top, n_mat @ mat4_translate(-0.03, 0.04, -0.02) @ mat4_rot_y(np.pi) @ mat4_rot_z(0.65 + flap), emissive=0.85, alpha=0.72)
        draw(navi_wing_bot, n_mat @ mat4_translate(0.02, -0.03, -0.02) @ mat4_rot_z(-0.55 - flap * 0.6), emissive=0.78, alpha=0.62)
        draw(navi_wing_bot, n_mat @ mat4_translate(-0.02, -0.03, -0.02) @ mat4_rot_y(np.pi) @ mat4_rot_z(-0.55 - flap * 0.6), emissive=0.78, alpha=0.62)
        # Camera-facing billboard matrix for soft radial glow (no sphere edge!)
        bb_rot = np.eye(4, dtype=np.float32)
        bb_rot[:3, :3] = view[:3, :3].T
        pulse_h = 1.0 + 0.08 * np.sin(t * 8.0)
        draw(glow_quad, n_mat @ bb_rot @ mat4_scale(pulse_h, pulse_h, 1.0), alpha=0.58, is_glow=1)
        fbo.depth_mask = True

        # Top-Left Continuous Dark Souls HP + Stamina Bar HUD
        if player_hp_trail > player_hp:
            player_hp_trail = max(player_hp, player_hp_trail - 26.0 * dt_p)
        else:
            player_hp_trail = player_hp
        cur_hp_i = int(round(player_hp))
        cur_tr_i = int(round(player_hp_trail))
        cur_stam_i = int(round(player_stamina))
        if MOVESET_DEMO:
            if demo_label != last_demo_label:
                tex_hud.write(make_hud_hearts_image(player_hp, max_hp, player_stamina, max_stamina, demo_label=demo_label).tobytes())
                last_demo_label = demo_label
        elif cur_hp_i != last_hud_hp or cur_tr_i != last_hud_trail or cur_stam_i != last_hud_stam:
            tex_hud.write(make_hud_hearts_image(player_hp, max_hp, player_stamina, max_stamina, hp_trail=player_hp_trail).tobytes())
            last_hud_hp = cur_hp_i
            last_hud_trail = cur_tr_i
            last_hud_stam = cur_stam_i
        # Low-profile unobtrusive world-space health bars right under all living enemies!
        _hb_bb = np.eye(4, dtype=np.float32)
        _hb_bb[:3, :3] = view[:3, :3].T

        def _draw_enemy_hpbar(ex, ez, e_hp, e_max, e_trail=None, bw=1.10, bh=0.072, y_off=0.14):
            if e_max <= 0 or e_hp <= 0:
                return
            _hf = float(np.clip(e_hp / e_max, 0.0, 1.0))
            _tf = float(np.clip((e_hp if e_trail is None else e_trail) / e_max, _hf, 1.0))
            _gy = terrain_h(ex, ez) + y_off
            _cdx, _cdz = float(eye[0]) - ex, float(eye[2]) - ez
            _cd = float(np.hypot(_cdx, _cdz)) + 1e-6
            _bx, _bz = ex + (_cdx / _cd) * 0.68, ez + (_cdz / _cd) * 0.68
            _base_m = mat4_translate(_bx, _gy, _bz) @ _hb_bb
            # Subtle dark backing frame
            draw(hpbar_bg, _base_m @ mat4_scale(bw + 0.04, bh + 0.026, 1.0), emissive=0.06, alpha=0.72)
            # Trailing amber damage bar (left-aligned)
            if _tf > _hf + 0.004:
                _tw = bw * _tf
                draw(hpbar_trail, _base_m @ mat4_translate(-0.5 * bw + 0.5 * _tw, 0.0, 0.004) @ mat4_scale(_tw, bh, 1.0), emissive=0.55, alpha=0.88)
            # Crisp crimson-rose HP fill (left-aligned)
            if _hf > 0.004:
                _fw = bw * _hf
                draw(hpbar_fill, _base_m @ mat4_translate(-0.5 * bw + 0.5 * _fw, 0.0, 0.008) @ mat4_scale(_fw, bh, 1.0), emissive=0.62, alpha=0.92)

        fbo.depth_mask = False
        for ge in generic_enemies:
            if not ge["spec"].is_boss:
                _draw_enemy_hpbar(ge["x"], ge["z"], ge["hp"], ge["max_hp"], ge.get("hp_trail"), bw=1.12, bh=0.070, y_off=0.15)
        for _le in enemies:
            if _le["state"] not in ("DYING", "DEAD"):
                _draw_enemy_hpbar(_le["x"], _le["z"], _le["hp"], 3.0, bw=0.78, bh=0.058, y_off=0.12)
        for _ls in stigs:
            if _ls["state"] not in ("DYING", "DEAD"):
                _draw_enemy_hpbar(_ls["x"], _ls["z"], _ls["hp"], 4.0, bw=0.85, bh=0.060, y_off=0.12)
        for _lb in beard_papas:
            if _lb["state"] not in ("DYING", "DEAD", "HIDE"):
                _draw_enemy_hpbar(_lb["x"], _lb["z"], _lb["hp"], 4.0, bw=0.85, bh=0.060, y_off=0.12)
        for _lc in layer_cakes:
            if _lc["state"] not in ("DYING", "DEAD"):
                _draw_enemy_hpbar(_lc["x"], _lc["z"], _lc["hp"], 10.0, bw=1.18, bh=0.068, y_off=0.14)
        fbo.depth_mask = True

        # Volumetric Aurora Light Beams (72 God Rays), Low Ground Mist, & 650 Pastel Pink/Blue/Green Fireflies!
        god_rays.render(proj @ view, t, eye, fbo, cam_right=cam_right, cam_up=cam_up)

        # 4x MSAA Resolve + 3-Tier Multi-Scale HDR Bloom + ACES Filmic Composite -> Final Output FBO!
        bloom_fx.composite_to(out_fbo, threshold=0.74, strength=0.44)

        ctx.disable(moderngl.DEPTH_TEST)
        draw(hud_quad, mat4_identity(), tex=tex_hud, is_hud=1)
        # Bottom-Left Dark Souls Quick-Item Slot: Hot Dog Estus Flask counter!
        if DEMO_FIGHT or DEMO_LEVEL:
            if estus_flasks != last_estus_hud:
                tex_estus_hud.write(make_estus_hotdog_hud_image(estus_flasks).tobytes())
                last_estus_hud = estus_flasks
            draw(estus_hud_quad, mat4_identity(), tex=tex_estus_hud, is_hud=1)
        # Bottom-Center Dark Souls Boss HP Bar (only for true bosses with spec.is_boss=True!)
        if DEMO_FIGHT and generic_enemies and generic_enemies[0]["spec"].is_boss:
            _b0 = generic_enemies[0]
            _b_hp = float(_b0["hp"])
            _b_max = float(_b0["max_hp"])
            if boss_hp_trail > _b_hp:
                boss_hp_trail = max(_b_hp, boss_hp_trail - 48.0 * dt_p)
            else:
                boss_hp_trail = _b_hp
            _b_hpi = int(round(_b_hp))
            _b_tri = int(round(boss_hp_trail))
            if _b_hpi != last_boss_hp or _b_tri != last_boss_tr:
                tex_boss_hud.write(make_boss_hud_image(_b0["spec"].display_name or "BOSS", _b_hp, _b_max, hp_trail=boss_hp_trail).tobytes())
                last_boss_hp = _b_hpi
                last_boss_tr = _b_tri
            draw(boss_hud_quad, mat4_identity(), tex=tex_boss_hud, is_hud=1)
        ctx.enable(moderngl.DEPTH_TEST)

        out_fbo.read_into(_pbos[i & 1], components=3)
        if i > 0:
            _frame_q.put(_pbos[(i - 1) & 1].read())

    if num_frames > 0:
        _frame_q.put(_pbos[(num_frames - 1) & 1].read())
    _frame_q.put(None)
    _writer_t.join()
    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open(ffmpeg_log_path, "r", errors="replace").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")

    # Mix frame-accurate procedural combat SFX onto the DnB soundtrack & remux losslessly!
    if sfx_events:
        import shutil
        print(f"Mixing {len(sfx_events)} procedural combat SFX events onto soundtrack...", flush=True)
        mixed_wav = str(TMP_DIR / "mixed_combat_sfx.wav")
        mix_combat_sfx(WAV_PATH, mixed_wav, sfx_events, DURATION)
        tmp_mp4 = str(TMP_DIR / "out_with_sfx.mp4")
        remux = subprocess.run([
            "ffmpeg", "-y", "-i", OUT_MP4, "-i", mixed_wav,
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-map", "0:v:0", "-map", "1:a:0", "-shortest", tmp_mp4,
        ], capture_output=True, text=True)
        if remux.returncode == 0:
            shutil.move(tmp_mp4, OUT_MP4)
        else:
            print(f"Warning: SFX remux failed: {remux.stderr[-300:]}", flush=True)
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
