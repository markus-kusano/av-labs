"""Mr. Minion: Gaunt, malnourished pale-yellow minion spearman built on visuals/rig.py.

Design blend:
- Reference plushie silhouette: pale mustard-yellow pill body, olive-green eye-mask
  wrapping huge asymmetrical googly eyes, manic open grin, tiny green head-sprout,
  and star-shaped olive leaf skirt.
- Reimagined as a skinny, decrepit Silent Hill x Sakurai (Melee) x Dark Souls light
  spearman: protruding ribs bulging visibly under tight yellow skin, wiry Sakurai limbs
  with oversized expressive hands/feet, waving SpringChain cape-physics leaf skirt,
  gnarled wooden & chipped-flint spear, bouncy crab-scuttle walk, quick poke, deep
  horizontal diving lunge, and an eerie low-to-the-ground spooky repositioning hop.
"""

import numpy as np
from combat_actor import ActorSpec
from rig import (
    ArmPose,
    Pose,
    RigSpec,
    SpringChain,
    draw_limbs,
    heval,
    mat4_rot_x,
    mat4_rot_y,
    mat4_rot_z,
    mat4_scale,
    mat4_translate,
)


# ---------------------------------------------------------------------------
# Mr. Minion Proportions (Wiry Sakurai light-fighter proportions + nimble crab stance)
# ---------------------------------------------------------------------------

MR_MINION_RIG = RigSpec(
    shoulder_x=0.22,
    shoulder_y=0.68,
    upper_arm_len=0.30,
    forearm_len=0.31,
    ik_l1=0.31,
    ik_l2=0.32,
    hip_x=0.145,
    hip_y=0.04,
    thigh_len=0.34,
    shin_len=0.36,
    waist_y=0.38,
    neck_y=0.86,
    height_scale=0.96,
    root_scale=0.86,
    hand_offset_y=-0.29,
    hand_offset_z=0.04,
    grip_offset_y=-0.28,
    grip_offset_z=0.04,
    weapon_base_pitch=1.05,
    belly_pos=(0.0, 0.36, 0.16),
    back_pos=(0.0, 0.62, -0.15),
)


# ---------------------------------------------------------------------------
# Move Registry (Single Source of Truth)
# ---------------------------------------------------------------------------

MR_MINION_MOVES = {
    "QUICK_POKE": {
        "enabled": True, "dur": 0.66, "demo_dur": 0.95, "track_end": 0.28, "track_speed": 8.5,
        "active": (0.28, 0.46), "threat_range": 2.75, "is_heavy": False, "dmg": 8,
        "category": "close_poke",
        "chains": (
            {"at_u": 0.62, "max_dist": 2.30, "prob": 0.55, "next": "SPOOKY_HOP"},
            {"at_u": 0.64, "max_dist": 2.95, "prob": 0.35, "next": "QUICK_POKE"},
        ),
    },
    "DEEP_LUNGE": {
        "enabled": True, "dur": 1.18, "demo_dur": 1.55, "track_end": 0.38, "track_speed": 7.2,
        "active": (0.40, 0.62), "threat_range": 3.95, "is_heavy": True, "dmg": 15,
        "category": "deep_poke",
        "dust_events": (
            {"u0": 0.37, "u1": 0.44, "socket": "foot_r", "count": 3, "spread": 0.18, "vx": 1.8, "vy": (0.5, 1.3), "life": 0.44, "shake": 0.12},
            {"u0": 0.52, "u1": 0.60, "socket": "foot_l", "count": 2, "spread": 0.16, "vx": 1.4, "vy": (0.4, 1.0), "life": 0.38, "shake": 0.08},
        ),
    },
    "SPOOKY_HOP": {
        "enabled": True, "dur": 0.76, "demo_dur": 1.05, "track_end": 0.24, "track_speed": 9.0,
        "end_cd": 0.10, "active": None, "threat_range": 0.0, "is_heavy": False, "dmg": 0,
        "category": "gap_close",
        "chains": (
            {"at_u": 0.82, "max_dist": 4.10, "prob": 0.72, "next": "DEEP_LUNGE"},
        ),
        "dust_events": (
            {"u0": 0.20, "u1": 0.27, "socket": "foot_l", "count": 3, "spread": 0.22, "vx": 2.0, "vy": (0.4, 1.1), "life": 0.42, "shake": 0.08},
            {"u0": 0.76, "u1": 0.84, "socket": "foot_r", "count": 3, "spread": 0.22, "vx": 1.8, "vy": (0.4, 1.0), "life": 0.40, "shake": 0.10},
        ),
    },
    "FLINCH": {
        "enabled": True, "dur": 0.48, "demo_dur": 0.60, "track_end": 0.0,
        "active": None, "threat_range": 0.0, "is_heavy": False, "dmg": 0,
        "category": "hitreact",
    },
}


# ---------------------------------------------------------------------------
# Procedural Low-Poly Meshes (Gaunt Rib-Bulging Minion + Leaf Skirt + Spear)
# ---------------------------------------------------------------------------

def build_mr_minion_meshes(upload_mesh, make_lathe, make_box, make_octa_puff) -> dict:
    """Builds all GPU meshes for Mr. Minion using shadow_forest's smooth lathe primitives."""
    skin_pale   = (0.88, 0.78, 0.43)  # Sickly pale mustard-yellow minion skin
    skin_hollow = (0.71, 0.60, 0.30)  # Sunken malnourished yellow-ochre
    skin_rib    = (0.95, 0.86, 0.56)  # Tight skin stretched taut over protruding ribs!
    mask_olive  = (0.33, 0.42, 0.19)  # Reference plushie olive-green mask & leaf skirt
    leaf_dark   = (0.23, 0.31, 0.13)  # Deep olive leaf underside / sprout stem
    leaf_tip    = (0.45, 0.56, 0.24)  # Brighter sunlit leaf tip
    eye_white   = (0.98, 0.97, 0.94)  # Huge bulging sclera
    eye_iris    = (0.32, 0.38, 0.46)  # Slate-gray/blue-black minion iris ring
    eye_pupil   = (0.04, 0.04, 0.06)  # Dilated manic pupil
    mouth_red   = (0.62, 0.15, 0.22)  # Open grin cavity
    tongue_pink = (0.92, 0.48, 0.58)  # Cheeky pink tongue
    teeth_ivory = (0.96, 0.94, 0.86)  # Crooked grin teeth
    wood_dark   = (0.43, 0.27, 0.16)  # Gnarled wooden spear shaft
    wood_knot   = (0.34, 0.20, 0.12)  # Wooden spear knots/butt
    stone_flint = (0.60, 0.62, 0.66)  # Chipped flint/stone spearhead
    stone_edge  = (0.78, 0.80, 0.84)  # Sharp flaked stone ridge

    # 1. Gaunt, skinny hollowed-out pelvis + undulating rib-bulging pill torso!
    torso_lower = upload_mesh(make_lathe([
        (0.11, 0.00), (0.145, 0.12), (0.14, 0.24), (0.105, 0.35), (0.095, 0.40),
    ], segs=10, color=skin_hollow, rx_scale=1.08, rz_scale=0.86))

    # Undulating malnourished torso: pinched sunken gut -> 4 protruding rib-bulges under taut skin!
    torso_upper = upload_mesh(make_lathe([
        (0.092, 0.38),
        (0.105, 0.44),
        (0.152, 0.49), (0.128, 0.53),   # Lower rib ridge + intercostal hollow
        (0.172, 0.58), (0.142, 0.62),   # Mid rib ridge + hollow
        (0.184, 0.67), (0.156, 0.71),   # Upper rib ridge + hollow
        (0.190, 0.76), (0.165, 0.83), (0.115, 0.88),
    ], segs=12, color=skin_pale, rx_scale=1.10, rz_scale=0.84))

    # Flush rib-bulge rings hugging tightly under his taut yellow skin (no spikes poking into the air!)
    rib_welt = upload_mesh(make_lathe([
        (0.140, -0.020), (0.172, 0.000), (0.140, 0.020),
    ], segs=12, color=skin_rib, rx_scale=1.12, rz_scale=0.88))
    spine_bump = upload_mesh(make_lathe([
        (0.010, 0.028), (0.024, 0.0), (0.010, -0.028),
    ], segs=6, color=skin_rib))

    # 2. Pill-dome minion head + olive-green eye-mask + huge googly eyes + manic grin + head sprout!
    head_dome = upload_mesh(make_lathe([
        (0.145, -0.02), (0.172, 0.05), (0.176, 0.15), (0.154, 0.25), (0.105, 0.32), (0.018, 0.35),
    ], segs=12, color=skin_pale, rx_scale=1.08, rz_scale=0.90))

    # Olive-green mask band wrapping around his upper face (exact plushie vibe!)
    mask_band = upload_mesh(make_lathe([
        (0.178, 0.10), (0.184, 0.16), (0.180, 0.22), (0.164, 0.26),
    ], segs=12, color=mask_olive, rx_scale=1.10, rz_scale=0.93))
    mask_snout = upload_mesh(make_lathe([
        (0.018, 0.068), (0.088, 0.032), (0.095, -0.015), (0.052, -0.055), (0.012, -0.068),
    ], segs=8, color=mask_olive, rx_scale=1.45, rz_scale=0.68))

    eye_w = upload_mesh(make_lathe([
        (0.012, 0.068), (0.064, 0.030), (0.068, -0.010), (0.050, -0.052), (0.012, -0.066),
    ], segs=10, color=eye_white, rx_scale=1.02, rz_scale=0.62))
    eye_i = upload_mesh(make_lathe([
        (0.010, 0.044), (0.045, 0.015), (0.045, -0.015), (0.010, -0.044),
    ], segs=8, color=eye_iris, rx_scale=1.0, rz_scale=0.50))
    eye_p = upload_mesh(make_lathe([
        (0.008, 0.026), (0.027, 0.010), (0.027, -0.010), (0.008, -0.026),
    ], segs=8, color=eye_pupil, rx_scale=1.0, rz_scale=0.50))
    brow = upload_mesh(make_box(0.105, 0.022, 0.028, leaf_dark))

    mouth_cav = upload_mesh(make_lathe([
        (0.010, 0.042), (0.068, 0.020), (0.064, -0.018), (0.010, -0.042),
    ], segs=8, color=mouth_red, rx_scale=1.35, rz_scale=0.38))
    tongue = upload_mesh(make_lathe([
        (0.008, 0.026), (0.040, 0.008), (0.036, -0.016), (0.008, -0.026),
    ], segs=8, color=tongue_pink, rx_scale=1.20, rz_scale=0.40))
    teeth = upload_mesh(make_box(0.095, 0.020, 0.016, teeth_ivory))

    # Little olive-green head sprout (stiffens & vibrates as telegraph!)
    sprout_stem = upload_mesh(make_lathe([(0.014, 0.0), (0.010, 0.09), (0.006, 0.14)], segs=6, color=leaf_dark))
    sprout_leaf = upload_mesh(make_lathe([
        (0.006, 0.0), (0.034, 0.045), (0.026, 0.095), (0.004, 0.135),
    ], segs=6, color=leaf_tip, rx_scale=1.2, rz_scale=0.28))

    # 3. Wiry Sakurai limbs (skinny bone-thin arms & legs + oversized expressive hands & feet!)
    upper_arm = upload_mesh(make_lathe([
        (0.046, 0.0), (0.038, -0.10), (0.034, -0.22), (0.040, -0.30),
    ], segs=8, color=skin_pale))
    elbow = upload_mesh(make_lathe([
        (0.010, 0.044), (0.044, 0.012), (0.044, -0.012), (0.010, -0.044),
    ], segs=8, color=skin_hollow))
    forearm = upload_mesh(make_lathe([
        (0.042, 0.0), (0.036, -0.12), (0.030, -0.24), (0.042, -0.31),
    ], segs=8, color=skin_pale))
    hand = upload_mesh(make_lathe([
        (0.036, 0.03), (0.062, -0.02), (0.058, -0.075), (0.032, -0.11),
    ], segs=8, color=skin_pale, rx_scale=1.18, rz_scale=1.22))

    thigh = upload_mesh(make_lathe([
        (0.060, 0.0), (0.052, -0.12), (0.042, -0.24), (0.046, -0.34),
    ], segs=8, color=skin_pale, rx_scale=0.96, rz_scale=1.08))
    knee = upload_mesh(make_lathe([
        (0.012, 0.052), (0.052, 0.015), (0.052, -0.015), (0.012, -0.052),
    ], segs=8, color=skin_hollow))
    shin = upload_mesh(make_lathe([
        (0.046, 0.0), (0.050, -0.12), (0.036, -0.26), (0.042, -0.36),
    ], segs=8, color=skin_pale))
    foot = upload_mesh(make_lathe([
        (0.042, -0.05), (0.066, 0.02), (0.072, 0.11), (0.058, 0.19), (0.018, 0.23),
    ], segs=8, color=skin_hollow, rx_scale=1.16, rz_scale=0.58))

    # 4. Olive-green leaf belt + waving cape-physics SpringChain leaf skirt fronds!
    leaf_belt = upload_mesh(make_lathe([(0.132, 0.34), (0.138, 0.38), (0.126, 0.41)], segs=10, color=leaf_dark, rx_scale=1.10, rz_scale=0.90))
    leaf_seg_top = upload_mesh(make_lathe([
        (0.044, 0.00), (0.066, -0.07), (0.058, -0.15),
    ], segs=6, color=mask_olive, rx_scale=1.35, rz_scale=0.22))
    leaf_seg_tip = upload_mesh(make_lathe([
        (0.056, 0.00), (0.038, -0.08), (0.006, -0.16),
    ], segs=6, color=leaf_tip, rx_scale=1.30, rz_scale=0.20))

    # 5. Primitive Gnarled Wooden & Chipped-Flint Stone Spear!
    spear_shaft = upload_mesh(make_lathe([
        (0.018, -0.42), (0.024, -0.10), (0.022, 0.35), (0.026, 0.78), (0.020, 1.18), (0.016, 1.26),
    ], segs=7, color=wood_dark))
    spear_butt = upload_mesh(make_lathe([
        (0.012, -0.48), (0.026, -0.42), (0.022, -0.36),
    ], segs=6, color=wood_knot))
    spear_lash = upload_mesh(make_lathe([
        (0.028, 1.12), (0.034, 1.19), (0.030, 1.27),
    ], segs=7, color=mask_olive))
    spear_head = upload_mesh(make_lathe([
        (0.024, 1.24), (0.064, 1.32), (0.054, 1.46), (0.028, 1.60), (0.004, 1.72),
    ], segs=5, color=stone_flint, rx_scale=1.30, rz_scale=0.40))
    spear_ridge = upload_mesh(make_lathe([
        (0.010, 1.28), (0.022, 1.44), (0.004, 1.70),
    ], segs=4, color=stone_edge, rx_scale=0.75, rz_scale=0.60))

    return {
        "torso_lower": torso_lower, "torso_upper": torso_upper,
        "rib_welt": rib_welt, "spine_bump": spine_bump,
        "head_dome": head_dome, "mask_band": mask_band, "mask_snout": mask_snout,
        "eye_white": eye_w, "eye_iris": eye_i, "eye_pupil": eye_p, "brow": brow,
        "mouth_cav": mouth_cav, "tongue": tongue, "teeth": teeth,
        "sprout_stem": sprout_stem, "sprout_leaf": sprout_leaf,
        "upper_arm": upper_arm, "elbow": elbow, "forearm": forearm, "hand": hand,
        "thigh": thigh, "knee": knee, "shin": shin, "foot": foot,
        "leaf_belt": leaf_belt, "leaf_seg_top": leaf_seg_top, "leaf_seg_tip": leaf_seg_tip,
        "spear_shaft": spear_shaft, "spear_butt": spear_butt, "spear_lash": spear_lash,
        "spear_head": spear_head, "spear_ridge": spear_ridge,
    }


# ---------------------------------------------------------------------------
# Pose Evaluator (Bouncy Crab-Walk, Quick Poke, Deep Lunge, Spooky Low Hop)
# ---------------------------------------------------------------------------

def eval_mr_minion_pose(state: str, u: float, wph: float, t: float) -> tuple:
    """Returns (Pose, py_off, step_d, hit_bone)."""
    pose = Pose()
    py_off = 0.48
    step_d = 0.0
    hit_bone = None

    if state == "CRAB_WALK":
        # Playful, bouncy wide-kneed crab scuttle!
        b = float(np.sin(wph * 1.45))
        b2 = abs(float(np.sin(wph * 1.45)))
        py_off = 0.43 + b2 * 0.085
        pose.foot_lunge = True
        pose.torso_lean = 0.28 + b2 * 0.08
        pose.pelvis_pitch = -0.14
        pose.torso_twist = -0.22 + b * 0.20
        pose.rag_roll = b * 0.16
        pose.head_yaw = -pose.torso_twist * 0.72 + float(np.sin(t * 5.2)) * 0.10
        pose.head_pitch = -0.16 - b2 * 0.06
        pose.head_roll = -b * 0.14
        # Wide bouncy crab legs!
        pose.leg_l_roll = -0.34 - b2 * 0.10
        pose.leg_r_roll = 0.34 + b2 * 0.10
        pose.leg_l_ang = -0.18 - b * 0.42
        pose.leg_r_ang = -0.18 + b * 0.42
        pose.knee_l_ang = 0.58 + max(0.0, b) * 0.48
        pose.knee_r_ang = 0.58 + max(0.0, -b) * 0.48
        # Right arm holds spear cocked & bouncing playfully; left arm flared out crab-style!
        pose.arm_r = ArmPose(mode="fk", swing=0.20 + b2 * 0.14, yaw=-0.18, roll=0.18, elbow=0.88 - b2 * 0.12, wrist_pitch=0.18)
        pose.arm_l = ArmPose(mode="fk", swing=0.35 - b * 0.28, yaw=0.25, roll=-0.62 - b2 * 0.18, elbow=0.95)
        return pose, py_off, step_d, hit_bone

    if state == "QUICK_POKE":
        # Snappy short-range Sakurai 3-frame snap spear jab!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.24, -0.18, 0.0), (0.36, 0.82, 2.5), (0.48, 0.90, 0.0), (1.00, 0.55, 0.0)])
        py_off = heval(u, [(0.00, 0.45, 0.0), (0.24, 0.40, 0.0), (0.38, 0.44, 0.0), (1.00, 0.45, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.28, 0.0), (0.24, 0.14, 0.0), (0.36, 0.52, 0.0), (0.50, 0.46, 0.0), (1.00, 0.28, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.22, 0.0), (0.24, -0.68, 0.0), (0.36, 0.44, 0.0), (0.52, 0.36, 0.0), (1.00, -0.22, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.78
        pose.head_pitch = -0.18
        pose.leg_l_roll, pose.leg_r_roll = -0.26, 0.26
        pose.leg_l_ang = heval(u, [(0.00, -0.20, 0.0), (0.24, -0.12, 0.0), (0.38, -0.58, 0.0), (1.00, -0.20, 0.0)])
        pose.leg_r_ang = heval(u, [(0.00, 0.18, 0.0), (0.24, 0.32, 0.0), (0.38, 0.52, 0.0), (1.00, 0.18, 0.0)])
        pose.knee_l_ang = heval(u, [(0.00, 0.55, 0.0), (0.38, 0.85, 0.0), (1.00, 0.55, 0.0)])
        pose.knee_r_ang = heval(u, [(0.00, 0.55, 0.0), (0.38, 0.32, 0.0), (1.00, 0.55, 0.0)])
        # Spear rockets straight forward horizontally in 3 frames!
        sw_r = heval(u, [(0.00, 0.20, 0.0), (0.24, 0.42, 0.0), (0.34, -0.58, 0.0), (0.48, -0.52, 0.0), (1.00, 0.20, 0.0)])
        el_r = heval(u, [(0.00, 0.88, 0.0), (0.24, 1.38, 0.0), (0.34, 0.06, 0.0), (0.48, 0.10, 0.0), (1.00, 0.88, 0.0)])
        tz_r = heval(u, [(0.00, 0.00, 0.0), (0.24, -0.08, 0.0), (0.36, 0.12, 0.0), (0.50, 0.10, 0.0), (1.00, 0.00, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.08, roll=0.10, elbow=el_r, thrust_z=tz_r, wrist_pitch=-0.18)
        pose.arm_l = ArmPose(mode="fk", swing=0.45, yaw=0.35, roll=-0.78, elbow=0.85)
        if 0.28 <= u <= 0.46:
            hit_bone = "spear"
        return pose, py_off, step_d, hit_bone

    if state == "DEEP_LUNGE":
        # Coils way down low to the dirt (with charge tremor!) -> full-body horizontal diving spear skewer!
        pose.foot_lunge = True
        chg = float(np.clip((u - 0.12) / 0.22, 0.0, 1.0)) * float(np.clip((0.39 - u) / 0.03, 0.0, 1.0)) * float(np.sin(t * 86.0))
        jig = (float(np.exp(-9.0 * (u - 0.56))) * float(np.sin((u - 0.56) * 58.0))) if u > 0.56 else 0.0
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.34, -0.32, 0.0), (0.48, 2.15, 3.0), (0.66, 2.38, 0.0), (1.00, 2.05, 0.0)])
        py_off = heval(u, [(0.00, 0.45, 0.0), (0.34, 0.28, 0.0), (0.48, 0.34, 0.0), (0.68, 0.38, 0.0), (1.00, 0.46, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.28, 0.0), (0.34, 0.48, 0.0), (0.48, 0.92, 0.0), (0.66, 0.84, 0.0), (1.00, 0.28, 0.0)]) + 0.04 * chg
        pose.torso_twist = heval(u, [(0.00, -0.22, 0.0), (0.34, -0.92, 0.0), (0.48, 0.58, 0.0), (0.66, 0.48, 0.0), (1.00, -0.22, 0.0)]) + 0.05 * chg
        pose.head_yaw = -pose.torso_twist * 0.82
        pose.head_pitch = heval(u, [(0.00, -0.18, 0.0), (0.34, -0.35, 0.0), (0.48, -0.68, 0.0), (1.00, -0.18, 0.0)])
        pose.leg_l_roll, pose.leg_r_roll = -0.28, 0.28
        pose.leg_l_ang = heval(u, [(0.00, -0.20, 0.0), (0.34, -0.62, 0.0), (0.48, -0.88, 0.0), (0.68, -0.78, 0.0), (1.00, -0.20, 0.0)])
        pose.leg_r_ang = heval(u, [(0.00, 0.20, 0.0), (0.34, 0.48, 0.0), (0.48, 1.05, 0.0), (0.68, 0.92, 0.0), (1.00, 0.20, 0.0)]) + 0.16 * jig
        pose.knee_l_ang = heval(u, [(0.00, 0.55, 0.0), (0.34, 1.32, 0.0), (0.48, 1.15, 0.0), (1.00, 0.55, 0.0)])
        pose.knee_r_ang = heval(u, [(0.00, 0.55, 0.0), (0.34, 1.18, 0.0), (0.48, 0.18, 0.0), (1.00, 0.55, 0.0)]) + 0.12 * abs(jig)
        sw_r = heval(u, [(0.00, 0.20, 0.0), (0.34, 0.65, 0.0), (0.44, -0.82, 0.0), (0.64, -0.74, 0.0), (1.00, 0.20, 0.0)]) + 0.05 * chg
        el_r = heval(u, [(0.00, 0.88, 0.0), (0.34, 1.65, 0.0), (0.44, 0.04, 0.0), (0.64, 0.08, 0.0), (1.00, 0.88, 0.0)])
        tz_r = heval(u, [(0.00, 0.00, 0.0), (0.34, -0.10, 0.0), (0.46, 0.12, 0.0), (0.64, 0.10, 0.0), (1.00, 0.00, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.05, roll=0.06, elbow=el_r, thrust_z=tz_r, wrist_pitch=-0.38)
        pose.arm_l = ArmPose(mode="fk", swing=0.72, yaw=0.40, roll=-0.95, elbow=0.45)
        if 0.40 <= u <= 0.62:
            hit_bone = "spear"
        return pose, py_off, step_d, hit_bone

    if state == "SPOOKY_HOP":
        # Long, eerie low-to-the-ground horizontal spider/frog leap for spooky repositioning!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.22, -0.12, 0.0), (0.50, 1.55, 4.8), (0.78, 2.85, 0.8), (1.00, 2.95, 0.0)])
        # Stays spookily LOW to the grass (peaks at only 0.64m while covering ~3m horizontally!)
        py_off = heval(u, [(0.00, 0.45, 0.0), (0.20, 0.23, 0.0), (0.48, 0.64, 0.0), (0.78, 0.24, 0.0), (1.00, 0.45, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.28, 0.0), (0.20, 0.68, 0.0), (0.48, 1.12, 0.0), (0.78, 0.62, 0.0), (1.00, 0.28, 0.0)])
        pose.head_pitch = heval(u, [(0.00, -0.18, 0.0), (0.20, -0.45, 0.0), (0.48, -0.82, 0.0), (0.78, -0.40, 0.0), (1.00, -0.18, 0.0)])
        pose.leg_l_roll, pose.leg_r_roll = -0.32, 0.32
        # Frog crouch -> legs trailing eerily straight behind mid-glide -> landing squash!
        pose.leg_l_ang = heval(u, [(0.00, -0.22, 0.0), (0.20, -0.85, 0.0), (0.48, 0.88, 0.0), (0.78, -0.72, 0.0), (1.00, -0.22, 0.0)])
        pose.leg_r_ang = heval(u, [(0.00, -0.22, 0.0), (0.20, -0.85, 0.0), (0.48, 0.96, 0.0), (0.78, -0.68, 0.0), (1.00, -0.22, 0.0)])
        pose.knee_l_ang = heval(u, [(0.00, 0.58, 0.0), (0.20, 1.65, 0.0), (0.48, 0.35, 0.0), (0.78, 1.50, 0.0), (1.00, 0.58, 0.0)])
        pose.knee_r_ang = heval(u, [(0.00, 0.58, 0.0), (0.20, 1.65, 0.0), (0.48, 0.42, 0.0), (0.78, 1.48, 0.0), (1.00, 0.58, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=0.65, yaw=-0.25, roll=0.35, elbow=0.55, wrist_pitch=-0.35)
        pose.arm_l = ArmPose(mode="fk", swing=0.72, yaw=0.30, roll=-0.65, elbow=0.55)
        return pose, py_off, step_d, hit_bone

    # FLINCH (light glass-cannon dramatic stagger!)
    pose.foot_lunge = True
    step_d = heval(u, [(0.00, 0.0, 0.0), (0.28, -0.62, 0.0), (1.00, -0.50, 0.0)])
    py_off = 0.44
    pose.torso_lean = heval(u, [(0.00, 0.10, 0.0), (0.25, -0.58, 0.0), (1.00, 0.20, 0.0)])
    pose.torso_twist = heval(u, [(0.00, 0.0, 0.0), (0.25, 0.52, 0.0), (1.00, 0.0, 0.0)])
    pose.head_pitch = -0.35 * float(np.sin(u * np.pi))
    pose.leg_l_roll, pose.leg_r_roll = -0.24, 0.24
    pose.leg_l_ang, pose.leg_r_ang = -0.25, 0.32
    pose.knee_l_ang, pose.knee_r_ang = 0.52, 0.60
    pose.arm_r = ArmPose(mode="fk", swing=-0.85, yaw=-0.45, roll=0.65, elbow=0.35)
    pose.arm_l = ArmPose(mode="fk", swing=-0.75, yaw=0.45, roll=-0.65, elbow=0.35)
    return pose, py_off, step_d, hit_bone


# ---------------------------------------------------------------------------
# Renderer (Gaunt Rib-Bulging Body + SpringChain Leaf Skirt + Stone Spear)
# ---------------------------------------------------------------------------

def draw_mr_minion(draw_fn, joints: dict, meshes: dict, pose: Pose, emissive: float = 0.0, t: float = 0.0, actor: dict = None) -> None:
    """Draws Mr. Minion's gaunt ribbed pill torso, waving SpringChain leaf skirt, expressive mask/eyes, head sprout, and wooden/stone spear."""
    p_root = joints["pelvis"]
    u_torso = joints["torso"]
    h_root = joints["head"]

    st = actor.get("state", "CRAB_WALK") if actor is not None else "CRAB_WALK"
    u_st = float(actor.get("u", 0.0)) if actor is not None else 0.0
    hb = actor.get("hit_bone") if actor is not None else None
    is_aggro = st in ("QUICK_POKE", "DEEP_LUNGE")
    is_hurt = st in ("FLINCH", "LAUNCHED")
    is_telegraph = (st == "DEEP_LUNGE" and 0.08 <= u_st <= 0.40) or (st == "SPOOKY_HOP" and 0.04 <= u_st <= 0.24)
    spear_pop = 1.30 if (hb == "spear" or (st == "DEEP_LUNGE" and 0.38 <= u_st <= 0.62) or (st == "QUICK_POKE" and 0.28 <= u_st <= 0.46)) else 1.0

    # 1. Gaunt hollowed-out pelvis + rib-bulging yellow pill torso
    draw_fn(meshes["torso_lower"], p_root, emissive=emissive)
    draw_fn(meshes["torso_upper"], u_torso, emissive=emissive)
    draw_fn(meshes["leaf_belt"], p_root, emissive=emissive)

    # Flush protruding rib rings bulging right under his tight pale-yellow skin + bony spine bumps!
    for ri, (ry, rsc) in enumerate(((0.49, 0.88), (0.58, 0.98), (0.67, 1.04), (0.76, 1.02))):
        draw_fn(meshes["rib_welt"], u_torso @ mat4_translate(0.0, ry, 0.01) @ mat4_scale(rsc, 1.0, rsc), emissive=emissive + 0.04)
        draw_fn(meshes["spine_bump"], u_torso @ mat4_translate(0.0, ry + 0.01, -0.145), emissive=emissive + 0.03)

    # 2. Waving Cape-Physics Leaf Skirt (7 olive-green leaf fronds driven by SpringChain!)
    if actor is not None:
        l_chains = actor.get("leaf_skirt_chains")
        if l_chains is None:
            l_chains = [SpringChain(num_nodes=3, seg_len=0.145, gravity=-10.0, drag=0.82, constraint_iters=3) for _ in range(7)]
            actor["leaf_skirt_chains"] = l_chains
        _p_rot = p_root[:3, :3]
        for lci in range(7):
            ang_l = (lci / 7.0) * 2.0 * np.pi + 0.22
            lx = float(np.sin(ang_l)) * 0.135
            lz = float(np.cos(ang_l)) * 0.115
            anch = (p_root @ np.array([lx, 0.36, lz, 1.0], dtype=np.float32))[:3]
            # Subtle radial outward leaf flare so fronds billow cleanly like a fluttering cape!
            out_local = np.array([float(np.sin(ang_l)) * 2.4, -0.5, float(np.cos(ang_l)) * 2.4], dtype=np.float32)
            wind_w = _p_rot @ out_local
            l_chains[lci].step(anch, 1.0 / 30.0, wind_vec=wind_w)
            for si, sm in enumerate(l_chains[lci].segment_matrices(0.155)):
                draw_fn(meshes["leaf_seg_top" if si == 0 else "leaf_seg_tip"], sm, emissive=emissive + 0.03)

    # 3. Wiry Sakurai limbs + oversized expressive hands & feet!
    draw_limbs(draw_fn, joints, meshes, emissive=emissive)
    for k in ("r", "l"):
        draw_fn(meshes["foot"], joints[f"foot_{k}"] @ mat4_translate(0.0, 0.030, 0.02) @ mat4_rot_x(float(np.pi * 0.5)), emissive=emissive)

    # 4. Wooden & Chipped-Flint Stone Spear in Right Hand (with Sakurai active-frame spearhead pop!)
    sp_m = joints["weapon_r"]
    draw_fn(meshes["spear_shaft"], sp_m, emissive=emissive)
    draw_fn(meshes["spear_butt"], sp_m, emissive=emissive)
    draw_fn(meshes["spear_lash"], sp_m, emissive=emissive)
    _sh_m = (sp_m @ mat4_translate(0.0, 1.24, 0.0) @ mat4_scale(spear_pop, spear_pop, spear_pop) @ mat4_translate(0.0, -1.24, 0.0)) if spear_pop != 1.0 else sp_m
    _sh_em = emissive + (0.42 if spear_pop > 1.0 else (0.18 if is_telegraph else 0.04))
    draw_fn(meshes["spear_head"], _sh_m, emissive=_sh_em)
    draw_fn(meshes["spear_ridge"], _sh_m, emissive=_sh_em + 0.08)

    # 5. Pill-Dome Minion Head + Olive-Green Mask + Huge Asymmetrical Googly Eyes + Manic Grin + Telegraph Sprout!
    draw_fn(meshes["head_dome"], h_root, emissive=emissive)
    draw_fn(meshes["mask_band"], h_root, emissive=emissive)
    draw_fn(meshes["mask_snout"], h_root @ mat4_translate(0.0, 0.145, 0.148), emissive=emissive)

    # Expressive huge googly eyes (asymmetrical plushie charm + manic twitch!)
    _e_sc = 1.22 if is_hurt else (1.06 if is_aggro else 1.0)
    _jit_x = float(np.sin(t * 52.0)) * (0.012 if (is_aggro or is_telegraph) else 0.004)
    _jit_y = float(np.cos(t * 41.0)) * (0.008 if (is_aggro or is_telegraph) else 0.003)
    _br_y = 0.285 if is_hurt else (0.242 if is_aggro else 0.260)
    _br_z = 0.24 if is_hurt else (-0.42 if is_aggro else -0.10)
    for s_eye, sc_e, px_off in ((-1.0, 1.08, -0.006), (1.0, 0.96, 0.008)):
        ey_m = h_root @ mat4_translate(s_eye * 0.068, 0.195, 0.142) @ mat4_scale(sc_e * _e_sc, sc_e * 1.06 * _e_sc, sc_e)
        draw_fn(meshes["eye_white"], ey_m, emissive=emissive + 0.16)
        draw_fn(meshes["eye_iris"], ey_m @ mat4_translate(px_off + _jit_x * s_eye, -0.004 + _jit_y, 0.036), emissive=emissive + 0.12)
        draw_fn(meshes["eye_pupil"], ey_m @ mat4_translate((px_off + _jit_x * s_eye) * 1.2, -0.006 + _jit_y, 0.048), emissive=emissive)
        draw_fn(meshes["brow"], h_root @ mat4_translate(s_eye * 0.072, _br_y, 0.155) @ mat4_rot_z(s_eye * _br_z), emissive=emissive)

    # Wide manic toothy grin + pink tongue
    _m_sc = 1.25 if is_hurt else (1.12 if is_aggro else 1.0)
    m_mat = h_root @ mat4_translate(0.0, 0.055, 0.152) @ mat4_scale(_m_sc, _m_sc, 1.0)
    draw_fn(meshes["mouth_cav"], m_mat, emissive=emissive + 0.06)
    draw_fn(meshes["tongue"], m_mat @ mat4_translate(0.0, -0.016, 0.014), emissive=emissive + 0.08)
    draw_fn(meshes["teeth"], m_mat @ mat4_translate(0.0, 0.018, 0.016), emissive=emissive + 0.10)

    # Twitching olive-green head sprout (stiffens & vibrates rapidly during DEEP_LUNGE / SPOOKY_HOP telegraph!)
    _sp_vib = float(np.sin(t * 78.0)) * 0.28 if is_telegraph else float(np.sin(t * 6.5)) * 0.10
    _sp_m = h_root @ mat4_translate(0.0, 0.34, -0.01) @ mat4_rot_z(_sp_vib) @ mat4_rot_x(-0.12 if is_telegraph else 0.08)
    _sp_em = emissive + (0.35 if is_telegraph else 0.04)
    draw_fn(meshes["sprout_stem"], _sp_m, emissive=_sp_em)
    draw_fn(meshes["sprout_leaf"], _sp_m @ mat4_translate(0.0, 0.10, 0.0) @ mat4_rot_z(0.68) @ mat4_rot_x(0.25), emissive=_sp_em)
    draw_fn(meshes["sprout_leaf"], _sp_m @ mat4_translate(0.0, 0.11, 0.0) @ mat4_rot_z(-0.74) @ mat4_rot_x(-0.20), emissive=_sp_em)


# ---------------------------------------------------------------------------
# AI Move Selector (Bouncy Crab Skirmisher: Quick Poke, Deep Lunge, Spooky Hop)
# ---------------------------------------------------------------------------

def pick_mr_minion_move(actor: dict, dist: float, rng) -> str:
    ctx = actor.get("target_ctx", {})
    closing_vel = float(ctx.get("closing_vel", 0.0))
    target_atk = bool(ctx.get("target_attacking", False))
    r = float(rng.random())

    # Slippery evasive hop if player swings right in his face!
    if target_atk and dist < 2.80 and r < 0.50:
        return "SPOOKY_HOP"

    # Close range (< 2.55m): fast QUICK_POKE or spooky hop reposition
    if dist < 2.55:
        if r < 0.68:
            return "QUICK_POKE"
        return "SPOOKY_HOP"

    # Mid range (2.55m - 4.20m): deep-reach skewer lunge or spooky low hop ambush
    if dist < 4.20:
        if closing_vel < -0.5 or r < 0.56:
            return "DEEP_LUNGE"
        if r < 0.84:
            return "SPOOKY_HOP"
        return "QUICK_POKE"

    # Far range (>= 4.20m): spooky low hop to close distance fast!
    if r < 0.78:
        return "SPOOKY_HOP"
    return "DEEP_LUNGE"


MR_MINION_SPEC = ActorSpec(
    name="mr_minion",
    rig=MR_MINION_RIG,
    moves=MR_MINION_MOVES,
    eval_pose=eval_mr_minion_pose,
    draw_actor=draw_mr_minion,
    pick_move=pick_mr_minion_move,
    walk_state="CRAB_WALK",
    flinch_state="FLINCH",
    hit_capsules={
        "spear": ("weapon_r", (0.0, 0.55, 0.0), "weapon_r", (0.0, 1.72, 0.0), 0.18),
    },
    body_capsule_radius=0.24,
    shadow_radius=0.78,
    max_hp=85,
    max_poise=28.0,
    is_boss=False,
    display_name="MR. MINION",
    walk_speed_far=4.45,
    walk_speed_mid=3.65,
    walk_phase_rate=10.2,
    turn_rate=8.8,
    preferred_min=1.65,
    preferred_max=2.55,
    strafe_speed=2.85,
    initial_py_off=0.45,
    initial_atk_cd=0.40,
)
