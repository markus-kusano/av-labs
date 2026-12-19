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

    # 3. Iconic Derpy Plushie Face: Bead Eyes w/ Glint, Tiny Brows, Nostrils, Wide Flat Smile + 5 Stubby Teeth!
    eye_dot = upload_mesh(make_octa_puff(0.030, eye_blk))
    eye_hi = upload_mesh(make_octa_puff(0.010, eye_glint))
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

    return {
        "bean_body": bean_body, "crown_base": crown_base, "crown_prong": crown_prong,
        "eye_dot": eye_dot, "eye_hi": eye_hi, "brow": brow, "nostril": nostril,
        "mouth_bar": mouth_bar, "tooth": tooth,
        "upper_arm": upper_arm, "elbow": elbow, "forearm": forearm, "hand": hand,
        "thigh": thigh, "knee": knee, "shin": shin, "stubby_foot": stubby_foot,
        "smash_ring_seg": smash_ring_seg, "smash_ring_mint": smash_ring_mint,
        "cloud_puff": cloud_puff, "star_spark": star_spark, "zoom_ghost": zoom_ghost,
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
        draw_fn(meshes["star_spark"], mat4_translate(float(sp[0]), max(0.16, float(sp[1])), float(sp[2])) @ mat4_rot_y(t * 20.0 + ci), emissive=1.70, alpha=min(0.95, alpha + 0.15))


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
            # SUPERSONIC ZOOM HEADBUTT!! Dead-horizontal rocket launch forward!
            zu = (u - 0.70) / 0.18
            step_d = 2.23 + heval(zu, [(0.00, 0.0, 0.0), (0.45, 2.65, 16.0), (0.80, 2.85, 0.0), (1.00, 2.65, 0.0)])
            py_off = heval(zu, [(0.00, 0.18, 0.0), (0.35, 0.68, 0.0), (0.75, 0.56, 0.0), (1.00, 0.28, 0.0)])
            pose.pelvis_pitch = heval(zu, [(0.00, 1.38, 0.0), (0.72, 1.42, 0.0), (1.00, 0.35, 0.0)])
            pose.torso_lean = 0.0
            pose.leg_l_ang, pose.leg_r_ang = -0.65, -0.58
            pose.knee_l_ang, pose.knee_r_ang = 0.15, 0.15
            # Arms swept straight back like torpedo fins!
            pose.arm_r = ArmPose(mode="fk", swing=1.15, yaw=0.18, roll=0.22, elbow=0.12)
            pose.arm_l = ArmPose(mode="fk", swing=1.15, yaw=-0.18, roll=-0.22, elbow=0.12)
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

    body_m = p_root @ mat4_scale(sx_b, sy_b, sz_b)

    # 1. Seamless Pear-Shaped Chubby Sage-Green Dino Bean Body!
    draw_fn(meshes["bean_body"], body_m, emissive=emissive + (0.20 if (st == "WAVE_ZOOM_HEADBUTT" and 0.70 <= u_st <= 0.88) else 0.0))

    # 2. Little 3-Point Plush Gold Crown perched right on top of his dome!
    crown_m = body_m @ mat4_translate(0.0, 1.14, 0.0) @ mat4_rot_z(float(np.sin(t * 10.0)) * 0.06)
    c_em = emissive + (1.15 if (st == "WAVE_ZOOM_HEADBUTT" and 0.62 <= u_st <= 0.88) else 0.22)
    draw_fn(meshes["crown_base"], crown_m, emissive=c_em)
    for ca in (-0.52, 0.0, 0.52):
        draw_fn(meshes["crown_prong"], crown_m @ mat4_translate(float(np.sin(ca)) * 0.095, 0.07, float(np.cos(ca)) * 0.02) @ mat4_rot_z(-ca * 0.35), emissive=c_em + 0.15)

    # 3. Iconic Derpy Plushie Face (wide bead eyes w/ glint dots, tiny brows, nostrils, wide flat smile + 5 stubby teeth!)
    for sx in (-1.0, 1.0):
        draw_fn(meshes["eye_dot"], body_m @ mat4_translate(sx * 0.135, 0.96, 0.255), emissive=emissive)
        draw_fn(meshes["eye_hi"], body_m @ mat4_translate(sx * 0.135 + 0.008, 0.972, 0.282), emissive=emissive + 0.90)
        draw_fn(meshes["brow"], body_m @ mat4_translate(sx * 0.135, 1.035, 0.225) @ mat4_rot_z(-sx * 0.18), emissive=emissive)
        draw_fn(meshes["nostril"], body_m @ mat4_translate(sx * 0.055, 0.905, 0.292), emissive=emissive)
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


# ---------------------------------------------------------------------------
# AI Move Selector (Favors Signature Wave-Zoom Headbutt at Mid/Far Range!)
# ---------------------------------------------------------------------------

def pick_mr_big_move(actor: dict, dist: float, rng) -> str:
    last = actor.get("last_move", "")
    if dist < 2.65:
        cands = [("BELLY_WADDLE_SLAP", 0.42), ("CROWN_BONK_HOP", 0.38), ("WAVE_ZOOM_HEADBUTT", 0.20)]
    else:
        cands = [("WAVE_ZOOM_HEADBUTT", 0.68), ("CROWN_BONK_HOP", 0.22), ("BELLY_WADDLE_SLAP", 0.10)]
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
