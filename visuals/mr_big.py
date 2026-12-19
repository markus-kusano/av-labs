"""Mr. Big: Chubby Pastel Sage-Green Plushie Dinosaur with a Little Gold Crown.

Built cleanly on visuals/rig.py + visuals/combat_actor.py, exporting MR_BIG_SPEC:
  - Action-chibi pear-shaped sage-green dino plushie (narrower rounded head dome
    tapering into a plush chubby belly, little 3-point plush gold crown, wide-set
    bead eyes w/ white highlight dots & curved brows, two tiny nostrils, wide derpy
    flat grin with 5 rounded pastel-pink/white teeth, stubby plush feet, and
    expressive Sakurai-length chibi arms).
  - Signature Move (WAVE_ZOOM_HEADBUTT, inspired by big run.mov):
      * Rapidly zooms forward in a wide bouncy stance while rolling his shoulders
        and arms in an exaggerated alternating wavy swim-flail with huge Sakurai
        side-to-side body sway, then snaps into a supersonic Luigi-Missile / Skull-Bash
        zoom headbutt with massive Smash Bros. impact rings, cloud bursts, and crown sparkles!
  - Additional Action-Chibi Moves:
      * CROWN_BONK_HOP    - Quick bouncy chibi hop into a snappy crown-first bonk
      * BELLY_WADDLE_SLAP - Rapid side-to-side wavy arm flail + bouncy belly bump
"""

import numpy as np
from combat_actor import ActorSpec
from rig import (
    ArmPose,
    Pose,
    RigSpec,
    draw_limbs,
    heval,
    make_limb_mat,
    mat4_rot_x,
    mat4_rot_y,
    mat4_rot_z,
    mat4_scale,
    mat4_translate,
)


# ---------------------------------------------------------------------------
# Action-Chibi Plushie Dinosaur Proportions
# ---------------------------------------------------------------------------

MR_BIG_RIG = RigSpec(
    shoulder_x=0.31,
    shoulder_y=0.66,
    upper_arm_len=0.28,
    forearm_len=0.25,
    ik_l1=0.29,
    ik_l2=0.26,
    hip_x=0.20,
    hip_y=0.06,
    thigh_len=0.18,
    shin_len=0.16,
    waist_y=0.36,
    neck_y=0.86,
    height_scale=1.18,
    root_scale=1.12,
    hand_offset_y=-0.22,
    hand_offset_z=0.04,
    grip_offset_y=-0.22,
    grip_offset_z=0.04,
    weapon_base_pitch=1.40,
    belly_pos=(0.0, 0.42, 0.30),
    back_pos=(0.0, 0.56, -0.26),
)


# ---------------------------------------------------------------------------
# Move Registry
# ---------------------------------------------------------------------------

MR_BIG_MOVES = {
    "WAVE_ZOOM_HEADBUTT": {
        "enabled": True, "dur": 2.35, "demo_dur": 2.85, "track_end": 0.68, "track_speed": 7.2,
        "active": (0.68, 0.88), "threat_range": 5.20, "is_heavy": True, "dmg": 22,
        "hyper_armor": True, "launcher": True,
        "category": "wave_zoom",
        "dust_events": (
            {"u0": 0.12, "u1": 0.60, "socket": "pelvis", "count": 3, "spread": 0.32, "vx": 1.8, "vy": (0.4, 1.2), "life": 0.36, "shake": 0.08},
            {"u0": 0.72, "u1": 0.84, "socket": "head",   "count": 10, "spread": 0.54, "vx": 4.2, "vy": (1.2, 3.2), "life": 0.72, "shake": 0.42},
        ),
    },
    "CROWN_BONK_HOP": {
        "enabled": True, "dur": 1.18, "demo_dur": 1.50, "track_end": 0.36, "track_speed": 7.5,
        "active": (0.38, 0.58), "threat_range": 3.15, "is_heavy": False, "dmg": 14,
        "category": "close_bonk",
        "dust_events": (
            {"u0": 0.44, "u1": 0.56, "socket": "head", "count": 6, "spread": 0.38, "vx": 2.8, "vy": (0.8, 2.0), "life": 0.50, "shake": 0.24},
        ),
    },
    "BELLY_WADDLE_SLAP": {
        "enabled": True, "dur": 1.48, "demo_dur": 1.85, "track_end": 0.56, "track_speed": 7.0,
        "active": (0.20, 0.72), "threat_range": 2.75, "is_heavy": False, "dmg": 12,
        "category": "close_slap",
    },
    "ABYSS_MAW_GRAB": {
        "enabled": True, "dur": 2.35, "demo_dur": 2.85, "track_end": 0.46, "track_speed": 6.8,
        "active": (0.44, 0.64), "threat_range": 3.55, "is_heavy": True, "dmg": 26,
        "hyper_armor": True, "launcher": True,
        "category": "surreal_grab",
        "dust_events": (
            {"u0": 0.28, "u1": 0.48, "socket": "head", "count": 5, "spread": 0.65, "vx": 2.2, "vy": (0.6, 1.8), "life": 0.50, "shake": 0.16},
            {"u0": 0.50, "u1": 0.64, "socket": "head", "count": 14, "spread": 0.85, "vx": 4.8, "vy": (1.4, 3.6), "life": 0.78, "shake": 0.55},
        ),
    },
    "FLINCH": {
        "enabled": True, "dur": 0.50, "demo_dur": 0.66, "track_end": 0.0,
        "active": None, "threat_range": 0.0, "is_heavy": False, "dmg": 0,
        "category": "hitreact",
    },
}


# ---------------------------------------------------------------------------
# Procedural Low-Poly Meshes (Chubby Sage-Green Dino Plushie + Gold Crown!)
# ---------------------------------------------------------------------------

def build_mr_big_meshes(upload_mesh, make_lathe, make_box, make_octa_puff) -> dict:
    # Dusty pastel sage / mint-green plushie dinosaur palette (boosted green so it pops under the purple aurora!)
    sage_mid    = (0.50, 0.78, 0.56)
    sage_hi     = (0.62, 0.88, 0.67)
    sage_shade  = (0.38, 0.63, 0.44)
    crown_gold  = (0.96, 0.79, 0.26)
    crown_hi    = (1.00, 0.90, 0.48)
    eye_blk     = (0.06, 0.05, 0.07)
    eye_glint   = (0.99, 0.99, 0.99)
    tooth_pink  = (0.96, 0.87, 0.89)
    mouth_line  = (0.08, 0.07, 0.09)
    smash_gold  = (1.00, 0.88, 0.42)
    smash_mint  = (0.68, 0.98, 0.84)
    cloud_wht   = (0.96, 0.98, 0.96)

    # 1. Seamless Pear-Shaped Chubby Dino Bean Body (wide plush bottom -> gently tapering rounded head dome!)
    bean_body = upload_mesh(make_lathe([
        (0.18, 0.00), (0.34, 0.08), (0.42, 0.22), (0.43, 0.38),
        (0.40, 0.56), (0.35, 0.74), (0.30, 0.90), (0.24, 1.04),
        (0.15, 1.13), (0.03, 1.18),
    ], segs=14, color=sage_mid, rx_scale=1.08, rz_scale=0.96))

    # 2. Little 3-Point Plush Gold Crown perched right on top of his head!
    crown_base = upload_mesh(make_lathe([
        (0.115, 0.00), (0.125, 0.05), (0.118, 0.10),
    ], segs=9, color=crown_gold))
    crown_prong = upload_mesh(make_lathe([
        (0.038, 0.00), (0.032, 0.07), (0.016, 0.12), (0.004, 0.14),
    ], segs=6, color=crown_hi))

    # 3. Iconic Derpy Plushie Face: Glossy Doll Bead Eyes w/ Dual Catchlights, Tiny Brows, Nostrils, Wide Flat Smile + 5 Stubby Teeth!
    eye_dot = upload_mesh(make_lathe([(0.008, -0.022), (0.036, 0.0), (0.008, 0.022)], segs=8, color=(0.94, 0.90, 0.98)))
    eye_hi = upload_mesh(make_octa_puff(0.012, eye_glint))
    eye_hi2 = upload_mesh(make_octa_puff(0.006, (0.94, 0.88, 1.00)))
    brow = upload_mesh(make_box(0.048, 0.012, 0.014, eye_blk))
    nostril = upload_mesh(make_octa_puff(0.014, eye_blk))
    mouth_bar = upload_mesh(make_box(0.32, 0.014, 0.018, mouth_line))
    tooth = upload_mesh(make_lathe([
        (0.008, -0.042), (0.028, -0.024), (0.032, 0.00), (0.024, 0.010),
    ], segs=6, color=tooth_pink, rx_scale=1.15, rz_scale=0.55))

    # 4. Stubby Plush Feet + Sakurai Action-Chibi Green Arms (long enough for hilarious wavy rolls!)
    upper_arm = upload_mesh(make_lathe([
        (0.092, 0.0), (0.088, -0.14), (0.078, -0.28),
    ], segs=9, color=sage_hi))
    elbow = upload_mesh(make_octa_puff(0.074, sage_mid))
    forearm = upload_mesh(make_lathe([
        (0.080, 0.0), (0.078, -0.14), (0.068, -0.25),
    ], segs=9, color=sage_hi))
    hand = upload_mesh(make_lathe([
        (0.058, 0.02), (0.082, -0.03), (0.076, -0.09), (0.040, -0.12),
    ], segs=8, color=sage_hi, rx_scale=1.15, rz_scale=0.80))
    # Tiny stubby legs + cute rounded plush feet peeking out underneath!
    thigh = upload_mesh(make_lathe([(0.088, 0.0), (0.082, -0.18)], segs=8, color=sage_shade))
    knee = upload_mesh(make_octa_puff(0.072, sage_shade))
    shin = upload_mesh(make_lathe([(0.080, 0.0), (0.075, -0.16)], segs=8, color=sage_mid))
    stubby_foot = upload_mesh(make_lathe([
        (0.04, -0.04), (0.115, 0.00), (0.120, 0.06), (0.075, 0.10),
    ], segs=9, color=sage_hi, rx_scale=1.12, rz_scale=1.35))

    # 5. Smash Bros. Zoom-Headbutt VFX (Impact Rings, Sakurai Clouds, Crown Stars, Speed Streaks!)
    smash_ring_seg = upload_mesh(make_lathe([
        (0.032, 0.0), (0.038, -0.5), (0.032, -1.0),
    ], segs=6, color=smash_gold))
    smash_ring_mint = upload_mesh(make_lathe([
        (0.028, 0.0), (0.032, -0.5), (0.028, -1.0),
    ], segs=6, color=smash_mint))
    cloud_puff = upload_mesh(make_octa_puff(0.24, cloud_wht))
    star_spark = upload_mesh(make_lathe([
        (0.005, -0.16), (0.055, -0.03), (0.055, 0.03), (0.005, 0.16),
    ], segs=4, color=smash_gold))
    zoom_ghost = upload_mesh(make_lathe([
        (0.18, 0.00), (0.38, 0.24), (0.38, 0.56), (0.28, 0.90), (0.12, 1.12),
    ], segs=10, color=smash_mint))

    # 6. Surreal Dark Abyss Maw & World-Tearing Reality Rift Meshes!
    void_blk    = (0.015, 0.005, 0.025)
    maw_plum    = (0.26, 0.05, 0.24)
    rift_mag    = (0.94, 0.36, 1.00)
    rift_core   = (1.00, 0.94, 1.00)
    rift_indigo = (0.34, 0.08, 0.62)
    maw_void = upload_mesh(make_lathe([
        (0.02, -0.26), (0.24, -0.22), (0.34, -0.10), (0.36, 0.02),
        (0.32, 0.14), (0.22, 0.22), (0.02, 0.26),
    ], segs=12, color=void_blk, rx_scale=1.18, rz_scale=0.52))
    maw_rim = upload_mesh(make_lathe([
        (0.04, -0.30), (0.28, -0.25), (0.39, -0.11), (0.41, 0.02),
        (0.36, 0.16), (0.25, 0.25), (0.04, 0.30),
    ], segs=12, color=maw_plum, rx_scale=1.22, rz_scale=0.38))
    maw_tooth_big = upload_mesh(make_lathe([
        (0.006, -0.11), (0.036, -0.05), (0.046, 0.00), (0.034, 0.02),
    ], segs=6, color=tooth_pink, rx_scale=1.10, rz_scale=0.65))
    rift_shard = upload_mesh(make_lathe([
        (0.005, -0.45), (0.12, -0.12), (0.09, 0.16), (0.005, 0.48),
    ], segs=3, color=void_blk, rx_scale=1.35, rz_scale=0.25))
    rift_crack = upload_mesh(make_lathe([
        (0.014, 0.0), (0.026, -0.48), (0.012, -1.0),
    ], segs=4, color=rift_mag))
    rift_flash = upload_mesh(make_lathe([
        (0.009, 0.0), (0.018, -0.50), (0.008, -1.0),
    ], segs=4, color=rift_core))
    rift_ring_seg = upload_mesh(make_lathe([
        (0.026, 0.0), (0.034, -0.5), (0.026, -1.0),
    ], segs=5, color=rift_indigo))

    return {
        "bean_body": bean_body, "crown_base": crown_base, "crown_prong": crown_prong,
        "eye_dot": eye_dot, "eye_hi": eye_hi, "eye_hi2": eye_hi2, "brow": brow, "nostril": nostril,
        "mouth_bar": mouth_bar, "tooth": tooth,
        "upper_arm": upper_arm, "elbow": elbow, "forearm": forearm, "hand": hand,
        "thigh": thigh, "knee": knee, "shin": shin, "stubby_foot": stubby_foot,
        "smash_ring_seg": smash_ring_seg, "smash_ring_mint": smash_ring_mint,
        "cloud_puff": cloud_puff, "star_spark": star_spark, "zoom_ghost": zoom_ghost,
        "maw_void": maw_void, "maw_rim": maw_rim, "maw_tooth_big": maw_tooth_big,
        "rift_shard": rift_shard, "rift_crack": rift_crack,
        "rift_flash": rift_flash, "rift_ring_seg": rift_ring_seg,
    }


# ---------------------------------------------------------------------------
# VFX Helpers (Smash Bros. Zoom Headbutt Rings + Sakurai Cloud Burst)
# ---------------------------------------------------------------------------

def _draw_smash_ring(draw_fn, meshes: dict, center: np.ndarray, radius: float, emissive: float, alpha: float, rot_x: float = 0.0, mint: bool = False) -> None:
    if radius < 0.05 or alpha <= 0.02:
        return
    n_seg = 12
    rm = mat4_translate(float(center[0]), max(0.08, float(center[1])), float(center[2])) @ mat4_rot_x(rot_x)
    key = "smash_ring_mint" if mint else "smash_ring_seg"
    for si in range(n_seg):
        a0 = (si / float(n_seg)) * 2.0 * np.pi
        a1 = ((si + 1) / float(n_seg)) * 2.0 * np.pi
        p0 = (rm @ np.array([float(np.cos(a0)) * radius, 0.0, float(np.sin(a0)) * radius, 1.0], dtype=np.float32))[:3]
        p1 = (rm @ np.array([float(np.cos(a1)) * radius, 0.0, float(np.sin(a1)) * radius, 1.0], dtype=np.float32))[:3]
        draw_fn(meshes[key], make_limb_mat(p0, p1, 1.0), emissive=emissive, alpha=alpha)


def _draw_smash_burst(draw_fn, meshes: dict, center: np.ndarray, prog: float, t: float) -> None:
    if prog <= 0.0 or prog >= 1.0:
        return
    ease = 1.0 - (1.0 - prog) ** 2.6
    alpha = max(0.0, (1.0 - prog) ** 1.15 * 0.88)
    for ci in range(8):
        ang = (ci / 8.0) * 2.0 * np.pi + 0.3
        r = 0.22 + ease * (1.85 + 0.45 * (ci % 2))
        y = 0.14 + ease * (0.75 + 0.35 * (ci % 3)) - prog * prog * 0.35
        cp = np.array([float(center[0]) + float(np.cos(ang)) * r, max(0.12, float(center[1]) + y), float(center[2]) + float(np.sin(ang)) * r], dtype=np.float32)
        sc = (0.70 + ease * 1.05) * (1.0 - prog * 0.35)
        draw_fn(meshes["cloud_puff"], mat4_translate(float(cp[0]), float(cp[1]), float(cp[2])) @ mat4_rot_y(t * 5.0 + ci) @ mat4_scale(sc, sc * 0.85, sc), emissive=0.45, alpha=alpha)
        sp = cp + np.array([float(np.cos(ang + 0.4)) * 0.38, 0.32, float(np.sin(ang + 0.4)) * 0.38], dtype=np.float32)
        draw_fn(meshes["star_spark"], mat4_translate(float(sp[0]), max(0.16, float(sp[1])), float(sp[2])) @ mat4_rot_y(t * 20.0 + ci), emissive=2.45, alpha=min(0.98, alpha + 0.18))


def _draw_world_tear_rifts(draw_fn, meshes: dict, center: np.ndarray, fwd_w: np.ndarray, right_w: np.ndarray, intensity: float, shatter: float, t: float) -> None:
    """Draws jagged floating obsidian reality-tear rifts, branching white-violet cracks, and dark suction rings!"""
    if intensity <= 0.02:
        return
    up_w = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    # 1. Floating jagged obsidian world-tear slices ripping open around Mr. Big's giant maw!
    n_rifts = 8
    for ri in range(n_rifts):
        ang = (ri / float(n_rifts)) * 2.0 * np.pi + 0.35 + shatter * 0.45
        rad = (0.85 + 0.35 * (ri % 2)) * (0.70 + 0.45 * intensity) + shatter * 1.15
        y_off = 0.28 + 0.58 * float(np.sin(ri * 2.1 + 0.5)) + shatter * 0.25
        rp = (center
              + right_w * (float(np.cos(ang)) * rad)
              + up_w * y_off
              + fwd_w * (0.35 + float(np.sin(ang)) * 0.45))
        rp[1] = max(0.22, float(rp[1]))
        # Twitching Silent-Hill reality glitch jitter on each floating rift shard
        jit = float(np.sin(t * 47.0 + ri * 7.3)) * 0.06 * intensity
        sc_len = (0.65 + 0.55 * intensity) * (1.0 + shatter * 0.45)
        rm = (mat4_translate(float(rp[0]) + jit, float(rp[1]), float(rp[2]))
              @ mat4_rot_y(ang + float(np.sin(t * 9.0 + ri)) * 0.18)
              @ mat4_rot_z(0.42 * float(np.cos(ri * 1.7)) + shatter * 0.55)
              @ mat4_scale(0.85 + 0.45 * intensity, sc_len, 0.90))
        # Pitch-black tear void slice
        draw_fn(meshes["rift_shard"], rm, emissive=0.05, alpha=min(0.95, 0.85 * intensity))
        # Glowing violet/white reality fracture line tracing the tear seam + branching fork!
        p_top = (rm @ np.array([0.0, 0.46, 0.02, 1.0], dtype=np.float32))[:3]
        p_bot = (rm @ np.array([0.0, -0.44, 0.02, 1.0], dtype=np.float32))[:3]
        p_mid = (p_top + p_bot) * 0.5 + right_w * (0.14 * float(np.sin(ri * 3.7)))
        draw_fn(meshes["rift_crack"], make_limb_mat(p_top, p_mid, 1.0), emissive=2.45, alpha=min(0.95, intensity))
        draw_fn(meshes["rift_crack"], make_limb_mat(p_mid, p_bot, 1.0), emissive=2.45, alpha=min(0.95, intensity))
        draw_fn(meshes["rift_flash"], make_limb_mat(p_top, p_mid, 0.72), emissive=2.95, alpha=min(0.95, intensity * 0.92))
        # Secondary spiderweb crack shooting back toward the giant maw
        if ri % 2 == 0:
            p_branch = p_mid + (center - p_mid) * (0.48 + 0.20 * intensity)
            draw_fn(meshes["rift_crack"], make_limb_mat(p_mid, p_branch, 0.75), emissive=1.65, alpha=min(0.85, intensity * 0.80))

    # 2. Swirling dark-indigo vacuum / shatter rings around the abyssal maw!
    for ki in range(2):
        rr = (1.65 - 0.95 * ((t * 2.4 + ki * 0.5) % 1.0)) if shatter < 0.05 else (0.35 + shatter * (1.85 + ki * 0.75))
        r_alpha = (0.78 if shatter < 0.05 else (1.0 - shatter) * 0.92) * intensity
        n_seg = 12
        rc = center + fwd_w * (0.55 - ki * 0.25)
        rm_r = mat4_translate(float(rc[0]), max(0.32, float(rc[1])), float(rc[2])) @ mat4_rot_x(float(np.pi * 0.5)) @ mat4_rot_y(t * 3.5 * (1 if ki == 0 else -1))
        for si in range(n_seg):
            a0 = (si / float(n_seg)) * 2.0 * np.pi
            a1 = ((si + 1) / float(n_seg)) * 2.0 * np.pi
            # Slightly jagged polygonal tear-ring
            j0 = 1.0 + 0.14 * float(np.sin(si * 3.1 + t * 18.0))
            j1 = 1.0 + 0.14 * float(np.sin((si + 1) * 3.1 + t * 18.0))
            q0 = (rm_r @ np.array([float(np.cos(a0)) * rr * j0, 0.0, float(np.sin(a0)) * rr * j0, 1.0], dtype=np.float32))[:3]
            q1 = (rm_r @ np.array([float(np.cos(a1)) * rr * j1, 0.0, float(np.sin(a1)) * rr * j1, 1.0], dtype=np.float32))[:3]
            draw_fn(meshes["rift_ring_seg" if ki == 0 else "rift_crack"], make_limb_mat(q0, q1, 1.0), emissive=1.75, alpha=max(0.0, r_alpha))


# ---------------------------------------------------------------------------
# Action-Chibi Animation Curves (big run.mov Wave Walk + Zoom Headbutt!)
# ---------------------------------------------------------------------------

def eval_mr_big_pose(state: str, u: float, wph: float, t: float) -> tuple:
    """Returns (Pose, py_off, step_d, hit_bone) for Mr. Big."""
    pose = Pose()
    py_off = 0.28
    step_d = 0.0
    hit_bone = None

    if state == "WAVE_WALK":
        # Playful bouncy chibi waddle with gentle side-to-side sway and loose waving arms!
        s = float(np.sin(wph * 1.15))
        c = float(np.cos(wph * 1.15))
        py_off = 0.26 + abs(s) * 0.065
        pose.foot_lunge = True
        pose.torso_lean = 0.08 + abs(s) * 0.04
        pose.rag_roll = s * 0.22
        pose.pelvis_roll = s * 0.14
        pose.waist_x_off = s * 0.06
        pose.torso_twist = s * 0.18
        pose.leg_l_ang, pose.leg_r_ang = -s * 0.42, s * 0.42
        pose.knee_l_ang, pose.knee_r_ang = 0.28 + max(0.0, -s * 0.35), 0.28 + max(0.0, s * 0.35)
        # Alternating wavy chibi arm bob
        pose.arm_r = ArmPose(mode="fk", swing=-0.15 + s * 0.85, yaw=0.35, roll=0.65 + c * 0.35, elbow=0.45 + max(0.0, c * 0.65))
        pose.arm_l = ArmPose(mode="fk", swing=-0.15 - s * 0.85, yaw=-0.35, roll=-0.65 + c * 0.35, elbow=0.45 + max(0.0, -c * 0.65))
        return pose, py_off, step_d, hit_bone

    if state == "WAVE_ZOOM_HEADBUTT":
        # SIGNATURE MOVE (big run.mov!):
        #   0.00 -> 0.62: Rapid zoom forward w/ EXAGGERATED wavy overhead/shoulder arm-flail & huge Sakurai side-to-side sway!
        #   0.62 -> 0.70: Snappy anticipation crouch-squash + crown glint!
        #   0.70 -> 0.86: SUPERSONIC ZOOM HEADBUTT (Luigi Missile / Pikachu Skull Bash!) + massive Smash Bros. explosion!
        #   0.86 -> 1.00: Bouncy elastic tumble recovery back onto stubby feet!
        pose.foot_lunge = True
        if u < 0.62:
            wu = u / 0.62
            # Accelerating wavy zoom cadence (4 full exaggerated side-to-side sways!)
            ph = wu * 4.0 * 2.0 * np.pi
            s = float(np.sin(ph))
            c = float(np.cos(ph))
            step_d = wu * 2.45
            py_off = 0.26 + abs(s) * 0.11
            # HUGE Sakurai side-to-side swaying body!
            pose.rag_roll = s * 0.64
            pose.pelvis_roll = s * 0.44
            pose.waist_x_off = s * 0.28
            pose.torso_twist = s * 0.52
            pose.torso_lean = 0.16 + 0.14 * abs(s)
            # Wide bouncy rapid waddle steps
            pose.leg_l_ang, pose.leg_r_ang = -s * 0.58, s * 0.58
            pose.knee_l_ang, pose.knee_r_ang = 0.42 + max(0.0, -s * 0.45), 0.42 + max(0.0, s * 0.45)
            # Exact big run.mov alternating wavy shoulder/overhead arm-roll!
            # One arm crests high overhead (-1.95) with bent waving elbow while the other sweeps down-and-out!
            sw_r = -0.75 - 1.25 * s
            sw_l = -0.75 + 1.25 * s
            rl_r = 0.92 + 0.48 * c
            rl_l = -0.92 + 0.48 * c
            el_r = 0.65 + 0.68 * max(0.0, c)
            el_l = 0.65 + 0.68 * max(0.0, -c)
            pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=0.28 + 0.32 * c, roll=rl_r, elbow=el_r)
            pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=-0.28 + 0.32 * c, roll=rl_l, elbow=el_l)
        elif u < 0.70:
            # Snappy Sakurai anticipation squash before the zoom headbutt!
            qu = (u - 0.62) / 0.08
            step_d = 2.45 - 0.22 * qu
            py_off = 0.28 - 0.12 * qu
            pose.torso_lean = 0.22 - 0.42 * qu
            pose.pelvis_pitch = -0.25 * qu
            pose.leg_l_ang, pose.leg_r_ang = -0.35, 0.35
            pose.knee_l_ang, pose.knee_r_ang = 0.72, 0.72
            pose.arm_r = ArmPose(mode="fk", swing=0.85, yaw=0.55, roll=0.45, elbow=0.85)
            pose.arm_l = ArmPose(mode="fk", swing=0.85, yaw=-0.55, roll=-0.45, elbow=0.85)
        elif u < 0.88:
            # HEAD-DOWN FORWARD RAMMING CHARGE!! Bent forward ~45 deg charging headfirst on pumping stubby legs!
            zu = (u - 0.70) / 0.18
            step_d = 2.23 + heval(zu, [(0.00, 0.0, 0.0), (0.48, 2.65, 16.0), (0.82, 2.88, 0.0), (1.00, 2.68, 0.0)])
            sprint_s = float(np.sin(zu * 5.0 * np.pi))
            py_off = heval(zu, [(0.00, 0.18, 0.0), (0.35, 0.28, 0.0), (0.80, 0.26, 0.0), (1.00, 0.28, 0.0)]) + abs(sprint_s) * 0.05
            # Bent forward ~45 deg (not totally sideways/horizontal!) with crown & forehead leading the charge!
            pose.pelvis_pitch = heval(zu, [(0.00, 0.56, 0.0), (0.68, 0.68, 0.0), (1.00, 0.28, 0.0)])
            pose.torso_lean = 0.24
            pose.rag_roll = sprint_s * 0.12
            # Stubby legs furiously pumping underneath while charging forward!
            pose.leg_l_ang, pose.leg_r_ang = -sprint_s * 0.65, sprint_s * 0.65
            pose.knee_l_ang, pose.knee_r_ang = 0.38 + max(0.0, -sprint_s * 0.45), 0.38 + max(0.0, sprint_s * 0.45)
            # Arms swept back behind his chubby body like a charging ram!
            pose.arm_r = ArmPose(mode="fk", swing=1.08, yaw=0.28, roll=0.35, elbow=0.25)
            pose.arm_l = ArmPose(mode="fk", swing=1.08, yaw=-0.28, roll=-0.35, elbow=0.25)
            hit_bone = "headbutt"
        else:
            # Comical bouncy recoil hop back onto his stubby feet!
            ru = (u - 0.88) / 0.12
            step_d = 4.88 - 0.32 * ru
            py_off = 0.28 + 0.22 * float(np.sin(ru * np.pi))
            pose.pelvis_pitch = 0.35 * (1.0 - ru)
            pose.torso_lean = -0.25 * float(np.sin(ru * np.pi))
            pose.arm_r = ArmPose(mode="fk", swing=0.25, yaw=0.45, roll=0.65, elbow=0.35)
            pose.arm_l = ArmPose(mode="fk", swing=0.25, yaw=-0.45, roll=-0.65, elbow=0.35)
        return pose, py_off, step_d, hit_bone

    if state == "CROWN_BONK_HOP":
        # Bouncy chibi vertical hop into a snappy forward crown-first bonk!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.28, -0.15, 0.0), (0.48, 1.25, 6.0), (0.68, 1.38, 0.0), (1.00, 1.15, 0.0)])
        py_off = heval(u, [(0.00, 0.28, 0.0), (0.24, 0.16, 0.0), (0.42, 0.82, 0.0), (0.58, 0.24, 0.0), (1.00, 0.28, 0.0)])
        pose.pelvis_pitch = heval(u, [(0.00, 0.0, 0.0), (0.26, -0.25, 0.0), (0.48, 1.05, 8.0), (0.66, 0.88, 0.0), (1.00, 0.0, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=0.85, yaw=0.45, roll=0.55, elbow=0.25)
        pose.arm_l = ArmPose(mode="fk", swing=0.85, yaw=-0.45, roll=-0.55, elbow=0.25)
        if 0.38 <= u <= 0.58:
            hit_bone = "headbutt"
        return pose, py_off, step_d, hit_bone

    if state == "BELLY_WADDLE_SLAP":
        # Close-range wavy chibi arm-slap flurry w/ big side-to-side belly bounce!
        pose.foot_lunge = True
        ph = u * 3.0 * 2.0 * np.pi
        s = float(np.sin(ph))
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.65, 1.15, 2.0), (1.00, 0.95, 0.0)])
        py_off = 0.26 + abs(s) * 0.08
        pose.rag_roll = s * 0.38
        pose.torso_twist = s * 0.65
        pose.torso_lean = 0.18
        pose.arm_r = ArmPose(mode="fk", swing=-0.65 + s * 0.95, yaw=0.25 - s * 0.95, roll=0.75, elbow=0.32)
        pose.arm_l = ArmPose(mode="fk", swing=-0.65 - s * 0.95, yaw=-0.25 - s * 0.95, roll=-0.75, elbow=0.32)
        if 0.20 <= u <= 0.72:
            hit_bone = "slap"
        return pose, py_off, step_d, hit_bone

    if state == "ABYSS_MAW_GRAB":
        # SURREAL DARK GRAB BITE:
        #   0.00 -> 0.28: Eerie freeze + arms open wide like a plushie hug as his smile begins unhinging!
        #   0.28 -> 0.50: Reality-tearing vacuum lunge forward with MASSIVE abyssal maw wide open!
        #   0.50 -> 0.68: COLOSSAL CHOMP & WORLD-TEAR SHATTER! Arms wrap inward to grab the prey!
        #   0.68 -> 0.86: Satisfied elastic plushie chew / belly bounce!
        #   0.86 -> 1.00: Innocent snap back to his tiny derpy 5-tooth smile!
        pose.foot_lunge = True
        if u < 0.28:
            qu = u / 0.28
            step_d = -0.18 * qu
            py_off = 0.28 - 0.07 * qu
            pose.torso_lean = -0.22 * qu
            pose.pelvis_pitch = -0.14 * qu
            # Arms spread wide in an eerie welcoming plushie grab pose
            pose.arm_r = ArmPose(mode="fk", swing=-0.55 * qu, yaw=0.72 * qu, roll=0.95 * qu, elbow=0.35)
            pose.arm_l = ArmPose(mode="fk", swing=-0.55 * qu, yaw=-0.72 * qu, roll=-0.95 * qu, elbow=0.35)
        elif u < 0.50:
            lu = (u - 0.28) / 0.22
            step_d = -0.18 + heval(lu, [(0.00, 0.0, 0.0), (0.75, 1.85, 6.0), (1.00, 2.05, 0.0)])
            py_off = 0.21 + 0.24 * float(np.sin(lu * np.pi))
            pose.torso_lean = -0.22 + 0.58 * lu
            pose.pelvis_pitch = -0.14 + 0.34 * lu
            pose.rag_roll = float(np.sin(lu * 24.0)) * 0.08
            # Arms reaching forward wide to scoop & grab!
            pose.arm_r = ArmPose(mode="fk", swing=-1.28, yaw=0.42, roll=0.68, elbow=0.42)
            pose.arm_l = ArmPose(mode="fk", swing=-1.28, yaw=-0.42, roll=-0.68, elbow=0.42)
            if u >= 0.44:
                hit_bone = "maw_grab"
        elif u < 0.68:
            cu = (u - 0.50) / 0.18
            # BRUTAL CHOMP SNAP! Jaws slam shut, arms hug tight, whole body recoils into the bite!
            step_d = 1.87 + 0.32 * float(np.sin(min(1.0, cu * 2.2) * np.pi * 0.5))
            py_off = 0.24 - 0.08 * float(np.sin(cu * np.pi))
            pose.torso_lean = 0.36 + 0.24 * float(np.sin(cu * np.pi))
            pose.pelvis_pitch = 0.20
            # Arms clamp inward in a bear-hug grab!
            pose.arm_r = ArmPose(mode="fk", swing=-0.95, yaw=-0.38, roll=0.22, elbow=1.18)
            pose.arm_l = ArmPose(mode="fk", swing=-0.95, yaw=0.38, roll=-0.22, elbow=1.18)
            if u <= 0.64:
                hit_bone = "maw_grab"
        else:
            # Satisfied plushie chew wobble -> innocent idle reset!
            ru = (u - 0.68) / 0.32
            chew = float(np.sin(ru * 3.0 * np.pi)) * (1.0 - ru)
            step_d = 2.19 - 0.24 * ru
            py_off = 0.28 + abs(chew) * 0.09
            pose.torso_lean = 0.20 * (1.0 - ru) - 0.12 * chew
            pose.rag_roll = chew * 0.22
            pose.arm_r = ArmPose(mode="fk", swing=-0.45 * (1.0 - ru), yaw=0.35, roll=0.65, elbow=0.55)
            pose.arm_l = ArmPose(mode="fk", swing=-0.45 * (1.0 - ru), yaw=-0.35, roll=-0.65, elbow=0.55)
        return pose, py_off, step_d, hit_bone

    # FLINCH
    pose.foot_lunge = True
    step_d = heval(u, [(0.00, 0.0, 0.0), (0.28, -0.45, 0.0), (1.00, -0.35, 0.0)])
    pose.pelvis_pitch = heval(u, [(0.00, 0.0, 0.0), (0.26, -0.52, 0.0), (1.00, 0.0, 0.0)])
    pose.arm_r = ArmPose(mode="fk", swing=-0.65, yaw=0.55, roll=0.75, elbow=0.35)
    pose.arm_l = ArmPose(mode="fk", swing=-0.65, yaw=-0.55, roll=-0.75, elbow=0.35)
    return pose, py_off, step_d, hit_bone


# ---------------------------------------------------------------------------
# Renderer (Chubby Plushie Bean + Little Gold Crown + Smash Bros. Zoom VFX!)
# ---------------------------------------------------------------------------

def draw_mr_big(draw_fn, joints: dict, meshes: dict, pose: Pose, emissive: float = 0.0, t: float = 0.0, actor: dict = None) -> None:
    p_root = joints["pelvis"]
    st = actor.get("state", "WAVE_WALK") if actor is not None else "WAVE_WALK"
    u_st = float(actor.get("u", 0.0)) if actor is not None else 0.0

    right_w = p_root[:3, 0]
    up_w = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    _fc = np.cross(right_w, up_w)
    _fn = float(np.linalg.norm(_fc))
    fwd_w = (_fc / _fn).astype(np.float32) if _fn > 1e-4 else p_root[:3, 2]

    # Elastic Sakurai squash & stretch during anticipation squash and zoom headbutt!
    sx_b, sy_b, sz_b = 1.0, 1.0, 1.0
    if st == "WAVE_ZOOM_HEADBUTT":
        if 0.62 <= u_st < 0.70:
            sx_b, sy_b, sz_b = 1.18, 0.80, 1.18
        elif 0.70 <= u_st < 0.88:
            sx_b, sy_b, sz_b = 0.88, 1.24, 0.88
    elif st == "CROWN_BONK_HOP" and 0.36 <= u_st <= 0.58:
        sx_b, sy_b, sz_b = 0.92, 1.14, 0.92
    elif st == "ABYSS_MAW_GRAB":
        if 0.14 <= u_st < 0.50:
            # Body bloats & stretches upward as his face splits into the giant dark maw!
            g = min(1.0, (u_st - 0.14) / 0.30)
            sx_b, sy_b, sz_b = 1.0 + 0.24 * g, 1.0 + 0.12 * g, 1.0 + 0.18 * g
        elif 0.50 <= u_st < 0.66:
            # Violent squash-snap on the colossal chomp!
            c = (u_st - 0.50) / 0.16
            snap = float(np.sin(c * np.pi))
            sx_b, sy_b, sz_b = 1.28 + 0.14 * snap, 0.76 - 0.08 * snap, 1.24
        elif 0.66 <= u_st < 0.92:
            # Elastic plushie chew wobble!
            cw = float(np.sin((u_st - 0.66) * 28.0)) * (1.0 - (u_st - 0.66) / 0.26)
            sx_b, sy_b, sz_b = 1.0 + 0.16 * cw, 1.0 - 0.14 * cw, 1.0 + 0.12 * cw

    body_m = p_root @ mat4_scale(sx_b, sy_b, sz_b)

    # 1. Seamless Pear-Shaped Chubby Sage-Green Dino Bean Body!
    draw_fn(meshes["bean_body"], body_m, emissive=emissive + (0.20 if (st == "WAVE_ZOOM_HEADBUTT" and 0.70 <= u_st <= 0.88) else 0.0))

    # 2. Little 3-Point Plush Gold Crown perched right on top of his dome!
    crown_m = body_m @ mat4_translate(0.0, 1.14, 0.0) @ mat4_rot_z(float(np.sin(t * 10.0)) * 0.06)
    c_em = emissive + (1.15 if (st == "WAVE_ZOOM_HEADBUTT" and 0.62 <= u_st <= 0.88) else 0.22)
    draw_fn(meshes["crown_base"], crown_m, emissive=c_em)
    for ca in (-0.52, 0.0, 0.52):
        draw_fn(meshes["crown_prong"], crown_m @ mat4_translate(float(np.sin(ca)) * 0.095, 0.07, float(np.cos(ca)) * 0.02) @ mat4_rot_z(-ca * 0.35), emissive=c_em + 0.15)

    # 3. Iconic Derpy Plushie Face (or GIANT UNHINGED ABYSSAL MAW during ABYSS_MAW_GRAB!)
    maw_open = 0.0
    if st == "ABYSS_MAW_GRAB":
        if 0.08 <= u_st < 0.50:
            maw_open = min(1.0, (u_st - 0.08) / 0.32) ** 0.75
        elif 0.50 <= u_st < 0.57:
            # Violent rapid jaw SLAM shut!
            maw_open = max(0.08, 1.0 - (u_st - 0.50) / 0.07)
        elif 0.57 <= u_st < 0.78:
            # Dark residual grin trembling shut during chew
            maw_open = 0.16 * (1.0 - (u_st - 0.57) / 0.21)

    for sx in (-1.0, 1.0):
        # Eyes creep slightly higher & wider as his giant mouth consumes his face!
        ey_y = 0.96 + maw_open * 0.09
        ey_x = sx * (0.135 + maw_open * 0.065)
        draw_fn(meshes["eye_dot"], body_m @ mat4_translate(ey_x, ey_y, 0.255) @ mat4_rot_x(float(np.pi * 0.5)), tex=meshes.get("plush_eye_tex"), emissive=emissive + 0.10)
        draw_fn(meshes["eye_hi"], body_m @ mat4_translate(ey_x - 0.010, ey_y + 0.013, 0.282), emissive=emissive + 1.10 + maw_open * 0.85)
        draw_fn(meshes["eye_hi2"], body_m @ mat4_translate(ey_x + 0.011, ey_y - 0.010, 0.280), emissive=emissive + 0.85)
        draw_fn(meshes["brow"], body_m @ mat4_translate(ey_x, ey_y + 0.075, 0.225) @ mat4_rot_z(-sx * (0.18 + maw_open * 0.35)), emissive=emissive)
        draw_fn(meshes["nostril"], body_m @ mat4_translate(sx * 0.055, 0.905 + maw_open * 0.08, 0.292), emissive=emissive)

    if maw_open > 0.04:
        # GIANT UNHINGED DARK ABYSSAL MAW swallowing his whole front!
        mw_sx = 0.45 + maw_open * 1.45
        mw_sy = 0.22 + maw_open * 1.65
        mw_sz = 0.75 + maw_open * 0.65
        maw_m = body_m @ mat4_translate(0.0, 0.74 - maw_open * 0.14, 0.30 + maw_open * 0.08) @ mat4_scale(mw_sx, mw_sy, mw_sz)
        draw_fn(meshes["maw_rim"], maw_m @ mat4_translate(0.0, 0.0, -0.02), emissive=emissive + 0.35 * maw_open)
        draw_fn(meshes["maw_void"], maw_m @ mat4_translate(0.0, 0.0, 0.03), emissive=0.0)
        # Rows of HUGE oversized plush teeth ringing the front lip of the gaping void!
        n_teeth = 7
        for ti in range(n_teeth):
            frac = (ti / float(n_teeth - 1)) * 2.0 - 1.0  # -1..+1
            tx = frac * 0.32 * mw_sx
            arch = float(np.sqrt(max(0.12, 1.0 - frac * frac * 0.82)))
            t_sc = 0.95 + maw_open * 1.15
            tz = 0.38 + maw_open * (0.28 + 0.08 * arch)
            # Upper fangs pointing down into the dark void
            ty_top = (0.74 - maw_open * 0.14) + arch * 0.21 * mw_sy
            draw_fn(meshes["maw_tooth_big"], body_m @ mat4_translate(tx, ty_top, tz) @ mat4_scale(t_sc, t_sc, t_sc), emissive=emissive + 0.42)
            # Lower fangs pointing up into the dark void!
            ty_bot = (0.74 - maw_open * 0.14) - arch * 0.21 * mw_sy
            draw_fn(meshes["maw_tooth_big"], body_m @ mat4_translate(tx, ty_bot, tz) @ mat4_rot_z(float(np.pi)) @ mat4_scale(t_sc, t_sc, t_sc), emissive=emissive + 0.42)
    else:
        draw_fn(meshes["mouth_bar"], body_m @ mat4_translate(0.0, 0.825, 0.320), emissive=emissive)
        for tx in (-0.112, -0.056, 0.0, 0.056, 0.112):
            draw_fn(meshes["tooth"], body_m @ mat4_translate(tx, 0.818, 0.324), emissive=emissive + 0.12)

    # 4. Expressive Sakurai Action-Chibi Arms + Stubby Plush Feet!
    draw_limbs(draw_fn, joints, meshes, emissive=emissive)
    for ft_k in ("foot_l", "foot_r"):
        if ft_k in joints:
            draw_fn(meshes["stubby_foot"], joints[ft_k] @ mat4_translate(0.0, -0.01, 0.05), emissive=emissive)

    # 5. MASSIVE SMASH BROS. ZOOM HEADBUTT EFFECTS!
    if st == "WAVE_ZOOM_HEADBUTT":
        crown_w = (crown_m @ np.array([0.0, 0.12, 0.0, 1.0], dtype=np.float32))[:3]
        if 0.62 <= u_st < 0.70:
            # Anticipation golden charge ring tightening around his crown!
            qu = (u_st - 0.62) / 0.08
            _draw_smash_ring(draw_fn, meshes, crown_w, 0.95 * (1.0 - qu * 0.7), emissive=1.65, alpha=0.85, rot_x=float(np.pi * 0.5))
        elif 0.70 <= u_st <= 0.92:
            zu = (u_st - 0.70) / 0.22
            # 3 green/mint zoom afterimage ghosts trailing behind his horizontal rocket body!
            fade_g = max(0.0, 1.0 - zu * 1.1)
            if fade_g > 0.05:
                for gi in range(1, 4):
                    goff = -fwd_w * (gi * 0.55)
                    gm = mat4_translate(float(goff[0]), float(goff[1]), float(goff[2])) @ body_m
                    draw_fn(meshes["zoom_ghost"], gm, emissive=1.35, alpha=(0.52 - gi * 0.12) * fade_g)
                # Sonic speed rings streaking behind him!
                for ri in range(3):
                    rp = p_root[:3, 3] - fwd_w * (0.20 + ri * 0.68)
                    _draw_smash_ring(draw_fn, meshes, rp, 0.42 + ri * 0.18, emissive=1.60, alpha=(0.76 - ri * 0.20) * fade_g, rot_x=float(np.pi * 0.5), mint=(ri % 2 == 1))
            # Huge Smash Bros. impact explosion right at the headbutt peak (0.74 -> 0.92)!
            if u_st >= 0.74:
                ip = (u_st - 0.74) / 0.18
                _draw_smash_burst(draw_fn, meshes, crown_w, ip, t)
                _draw_smash_ring(draw_fn, meshes, crown_w, 0.30 + ip * 2.15, emissive=1.75, alpha=0.90 * (1.0 - ip), rot_x=float(np.pi * 0.5))
                _draw_smash_ring(draw_fn, meshes, np.array([float(crown_w[0]), 0.12, float(crown_w[2])], dtype=np.float32), 0.35 + ip * 2.25, emissive=1.55, alpha=0.82 * (1.0 - ip), mint=True)
    elif st == "CROWN_BONK_HOP" and 0.44 <= u_st <= 0.74:
        bp = (u_st - 0.44) / 0.30
        crown_w = (crown_m @ np.array([0.0, 0.12, 0.0, 1.0], dtype=np.float32))[:3]
        _draw_smash_ring(draw_fn, meshes, crown_w, 0.22 + bp * 1.35, emissive=1.65, alpha=0.85 * (1.0 - bp), rot_x=float(np.pi * 0.5))
    elif st == "ABYSS_MAW_GRAB" and 0.14 <= u_st <= 0.84:
        # WORLD-TEARING REALITY RIFTS & CHOMP SHATTER!
        maw_w = (body_m @ np.array([0.0, 0.65, 0.42, 1.0], dtype=np.float32))[:3]
        if u_st < 0.50:
            r_int = min(1.0, (u_st - 0.14) / 0.28)
            shatter = 0.0
        else:
            shatter = min(1.0, (u_st - 0.50) / 0.34)
            r_int = max(0.0, 1.0 - shatter * 0.95)
        _draw_world_tear_rifts(draw_fn, meshes, maw_w, fwd_w, right_w, r_int, shatter, t)
        if 0.50 <= u_st <= 0.72:
            # Huge Smash + Reality-Shatter cloud & star burst right on the colossal chomp!
            cp = (u_st - 0.50) / 0.22
            _draw_smash_burst(draw_fn, meshes, maw_w, cp, t)


# ---------------------------------------------------------------------------
# AI Move Selector (Favors Signature Wave-Zoom Headbutt at Mid/Far Range!)
# ---------------------------------------------------------------------------

def pick_mr_big_move(actor: dict, dist: float, rng) -> str:
    last = actor.get("last_move", "")
    if dist < 2.65:
        cands = [("ABYSS_MAW_GRAB", 0.36), ("BELLY_WADDLE_SLAP", 0.32), ("CROWN_BONK_HOP", 0.22), ("WAVE_ZOOM_HEADBUTT", 0.10)]
    else:
        cands = [("WAVE_ZOOM_HEADBUTT", 0.52), ("ABYSS_MAW_GRAB", 0.28), ("CROWN_BONK_HOP", 0.14), ("BELLY_WADDLE_SLAP", 0.06)]
    adj = [(m, w * (0.35 if m == last else 1.0)) for m, w in cands]
    tot = sum(w for _, w in adj)
    r = float(rng.random()) * tot
    acc = 0.0
    for m, w in adj:
        acc += w
        if r <= acc:
            actor["last_move"] = m
            return m
    actor["last_move"] = adj[-1][0]
    return adj[-1][0]


# ---------------------------------------------------------------------------
# Exported ActorSpec
# ---------------------------------------------------------------------------

MR_BIG_SPEC = ActorSpec(
    name="mr_big",
    rig=MR_BIG_RIG,
    moves=MR_BIG_MOVES,
    eval_pose=eval_mr_big_pose,
    draw_actor=draw_mr_big,
    pick_move=pick_mr_big_move,
    walk_state="WAVE_WALK",
    flinch_state="FLINCH",
    hit_capsules={
        "headbutt": ("pelvis", (0.0, 0.45, 0.0), "head", (0.0, 0.45, 0.55), 0.56),
        "slap":     ("hand_r", (0.0, 0.0, 0.0),  "hand_l", (0.0, 0.0, 0.0), 0.44),
        "maw_grab": ("pelvis", (0.0, 0.55, 0.25), "head", (0.0, 0.35, 0.95), 0.78),
    },
    body_capsule_radius=0.38,
    shadow_radius=1.05,
    max_hp=155,
    max_poise=58.0,
    is_boss=False,
    display_name="MR. BIG",
    walk_speed_far=2.45,
    walk_speed_mid=1.95,
    walk_phase_rate=6.2,
    turn_rate=5.8,
    preferred_min=2.05,
    preferred_max=4.25,
    strafe_speed=1.10,
    initial_py_off=0.28,
    initial_atk_cd=0.75,
)
