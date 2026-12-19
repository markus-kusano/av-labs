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
    shoulder_x=0.27,
    shoulder_y=0.45,
    upper_arm_len=0.30,
    forearm_len=0.31,
    ik_l1=0.31,
    ik_l2=0.32,
    hip_x=0.145,
    hip_y=0.04,
    thigh_len=0.34,
    shin_len=0.36,
    waist_y=0.25,
    neck_y=0.52,
    height_scale=0.96,
    root_scale=0.88,
    hand_offset_y=-0.29,
    hand_offset_z=0.04,
    grip_offset_y=-0.28,
    grip_offset_z=0.04,
    weapon_base_pitch=1.05,
    belly_pos=(0.0, 0.24, 0.22),
    back_pos=(0.0, 0.42, -0.20),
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
            {"at_u": 0.62, "max_dist": 2.40, "prob": 0.62, "next": "BACKFLIP"},
            {"at_u": 0.64, "max_dist": 2.95, "prob": 0.28, "next": "QUICK_POKE"},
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
    "BACKFLIP": {
        "enabled": True, "dur": 0.78, "demo_dur": 1.15, "track_end": 0.14, "track_speed": 8.0,
        "end_cd": 0.28, "active": None, "threat_range": 0.0, "is_heavy": False, "dmg": 0,
        "category": "evade",
        "dust_events": (
            {"u0": 0.14, "u1": 0.22, "socket": "foot_l", "count": 3, "spread": 0.20, "vx": 1.8, "vy": (0.4, 1.1), "life": 0.40, "shake": 0.06},
            {"u0": 0.74, "u1": 0.82, "socket": "foot_r", "count": 3, "spread": 0.20, "vx": 1.6, "vy": (0.4, 1.0), "life": 0.38, "shake": 0.08},
        ),
    },
    # Retired low hop (kept disabled in registry per workflow rules, still renderable via --demo-minion=SPOOKY_HOP)
    "SPOOKY_HOP": {
        "enabled": False, "dur": 0.76, "demo_dur": 1.05, "track_end": 0.24, "track_speed": 9.0,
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
    # Active surrealist signature moves (BELLY_BALLOON & POGO_SPEAR_VAULT kept disabled in registry for --demo-minion!)
    "SPROUT_HELICOPTER": {
        "enabled": True, "dur": 1.75, "demo_dur": 2.15, "track_end": 0.48, "track_speed": 8.0,
        "active": (0.48, 0.68), "threat_range": 4.45, "is_heavy": True, "dmg": 17,
        "category": "surreal",
        "dust_events": (
            {"u0": 0.11, "u1": 0.17, "socket": "foot_l", "count": 3, "spread": 0.24, "vx": 2.0, "vy": (0.5, 1.4), "life": 0.42, "shake": 0.10},
            {"u0": 0.59, "u1": 0.74, "socket": "foot_r", "count": 5, "spread": 0.30, "vx": 3.0, "vy": (0.7, 1.9), "life": 0.52, "shake": 0.24},
        ),
    },
    "EYE_POP_STALK": {
        "enabled": True, "dur": 1.65, "demo_dur": 2.05, "track_end": 0.48, "track_speed": 7.8,
        "active": (0.48, 0.72), "threat_range": 4.40, "is_heavy": True, "dmg": 16,
        "category": "surreal",
        "dust_events": (
            {"u0": 0.46, "u1": 0.56, "socket": "foot_r", "count": 4, "spread": 0.24, "vx": 2.4, "vy": (0.6, 1.6), "life": 0.48, "shake": 0.18},
        ),
    },
    "BELLY_BALLOON": {
        "enabled": False, "dur": 2.15, "demo_dur": 2.60, "track_end": 0.52, "track_speed": 6.0,
        "active": (0.54, 0.76), "threat_range": 4.30, "is_heavy": True, "dmg": 18,
        "category": "surreal",
        "dust_events": (
            {"u0": 0.22, "u1": 0.28, "socket": "foot_l", "count": 3, "spread": 0.22, "vx": 1.8, "vy": (0.5, 1.2), "life": 0.42, "shake": 0.12},
            {"u0": 0.42, "u1": 0.48, "socket": "foot_r", "count": 3, "spread": 0.22, "vx": 1.8, "vy": (0.5, 1.2), "life": 0.42, "shake": 0.12},
        ),
    },
    "POGO_SPEAR_VAULT": {
        "enabled": False, "dur": 2.05, "demo_dur": 2.50, "track_end": 0.50, "track_speed": 6.5,
        "active": (0.62, 0.80), "threat_range": 3.90, "is_heavy": True, "dmg": 19,
        "category": "surreal",
        "dust_events": (
            {"u0": 0.72, "u1": 0.82, "socket": "foot_l", "count": 5, "spread": 0.30, "vx": 2.5, "vy": (0.8, 1.9), "life": 0.52, "shake": 0.24},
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
    skin_pale   = (0.99, 0.92, 0.58)  # Dreamy buttercup-pastel yellow chibi plushie skin!
    skin_hollow = (0.88, 0.78, 0.46)  # Warm pastel lemon-butter shade
    skin_rib    = (1.00, 0.96, 0.74)  # Soft pastel cream-buttercup highlight
    mask_olive  = (0.52, 0.78, 0.56)  # Soft pastel sage-mint mask & leaf skirt
    leaf_dark   = (0.38, 0.62, 0.44)  # Dusty pastel fern underside / sprout stem
    leaf_tip    = (0.68, 0.92, 0.72)  # Sunlit pastel mint leaf tip
    eye_white   = (0.99, 0.98, 0.96)  # Huge bulging sclera
    eye_iris    = (0.48, 0.62, 0.78)  # Soft pastel slate-blue iris ring
    eye_pupil   = (0.08, 0.07, 0.12)  # Dilated manic pupil
    mouth_red   = (0.84, 0.42, 0.52)  # Pastel berry open grin cavity
    tongue_pink = (0.98, 0.66, 0.76)  # Cheeky pastel pink tongue
    teeth_ivory = (0.98, 0.97, 0.92)  # Crooked grin teeth
    wood_dark   = (0.72, 0.56, 0.44)  # Warm pastel honey-birch wooden spear shaft
    wood_knot   = (0.58, 0.44, 0.36)  # Soft driftwood spear knots/butt
    stone_flint = (0.74, 0.74, 0.84)  # Pastel lilac-slate flint spearhead
    stone_edge  = (0.90, 0.88, 0.96)  # Bright pastel quartz ridge

    # 1. Chubby, rotund chibi plushie bean body (no ribs — plump mustard-yellow belly & compact torso!)
    torso_lower = upload_mesh(make_lathe([
        (0.14, 0.00), (0.225, 0.08), (0.245, 0.17), (0.235, 0.25), (0.220, 0.29),
    ], segs=12, color=skin_pale, rx_scale=1.12, rz_scale=1.04))

    torso_upper = upload_mesh(make_lathe([
        (0.222, 0.24), (0.242, 0.34), (0.232, 0.45), (0.210, 0.54), (0.175, 0.59),
    ], segs=12, color=skin_pale, rx_scale=1.12, rz_scale=1.02))

    # 2. Big cute chibi pill-dome minion head + olive-green eye-mask + huge googly eyes + manic grin + head sprout!
    head_dome = upload_mesh(make_lathe([
        (0.205, -0.04), (0.224, 0.05), (0.222, 0.16), (0.196, 0.26), (0.135, 0.34), (0.020, 0.38),
    ], segs=12, color=skin_pale, rx_scale=1.10, rz_scale=1.00))

    # Olive-green mask band wrapping around his plump upper face (exact plushie vibe!)
    mask_band = upload_mesh(make_lathe([
        (0.226, 0.11), (0.232, 0.17), (0.224, 0.23), (0.202, 0.28),
    ], segs=12, color=mask_olive, rx_scale=1.12, rz_scale=1.02))
    mask_snout = upload_mesh(make_lathe([
        (0.022, 0.075), (0.105, 0.036), (0.115, -0.018), (0.065, -0.060), (0.016, -0.075),
    ], segs=8, color=mask_olive, rx_scale=1.48, rz_scale=0.70))

    eye_w = upload_mesh(make_lathe([
        (0.014, 0.082), (0.078, 0.036), (0.082, -0.012), (0.062, -0.060), (0.014, -0.078),
    ], segs=10, color=eye_white, rx_scale=1.04, rz_scale=0.62))
    eye_i = upload_mesh(make_lathe([
        (0.012, 0.052), (0.054, 0.018), (0.054, -0.018), (0.012, -0.052),
    ], segs=8, color=eye_iris, rx_scale=1.0, rz_scale=0.50))
    eye_p = upload_mesh(make_lathe([
        (0.010, 0.032), (0.033, 0.012), (0.033, -0.012), (0.010, -0.032),
    ], segs=8, color=eye_pupil, rx_scale=1.0, rz_scale=0.50))
    eye_g = upload_mesh(make_octa_puff(0.012, (1.00, 0.98, 1.00)))
    brow = upload_mesh(make_box(0.125, 0.025, 0.030, leaf_dark))
    eyestalk = upload_mesh(make_lathe([
        (0.026, 0.0), (0.018, 0.50), (0.024, 1.0),
    ], segs=7, color=skin_hollow))

    mouth_cav = upload_mesh(make_lathe([
        (0.012, 0.050), (0.082, 0.024), (0.078, -0.022), (0.012, -0.050),
    ], segs=8, color=mouth_red, rx_scale=1.38, rz_scale=0.38))
    tongue = upload_mesh(make_lathe([
        (0.010, 0.032), (0.048, 0.010), (0.044, -0.020), (0.010, -0.032),
    ], segs=8, color=tongue_pink, rx_scale=1.22, rz_scale=0.40))
    teeth = upload_mesh(make_box(0.115, 0.022, 0.018, teeth_ivory))

    # Little olive-green head sprout (stiffens & vibrates as telegraph!)
    sprout_stem = upload_mesh(make_lathe([(0.016, 0.0), (0.012, 0.10), (0.008, 0.16)], segs=6, color=leaf_dark))
    sprout_leaf = upload_mesh(make_lathe([
        (0.008, 0.0), (0.040, 0.050), (0.030, 0.105), (0.005, 0.150),
    ], segs=6, color=leaf_tip, rx_scale=1.25, rz_scale=0.28))

    # 3. Long athletic Sakurai limbs (agile reach + oversized expressive hands & feet!)
    upper_arm = upload_mesh(make_lathe([
        (0.054, 0.0), (0.046, -0.10), (0.042, -0.22), (0.046, -0.30),
    ], segs=8, color=skin_pale))
    elbow = upload_mesh(make_lathe([
        (0.012, 0.048), (0.048, 0.014), (0.048, -0.014), (0.012, -0.048),
    ], segs=8, color=skin_hollow))
    forearm = upload_mesh(make_lathe([
        (0.048, 0.0), (0.044, -0.12), (0.038, -0.24), (0.048, -0.31),
    ], segs=8, color=skin_pale))
    hand = upload_mesh(make_lathe([
        (0.040, 0.03), (0.068, -0.02), (0.064, -0.075), (0.036, -0.11),
    ], segs=8, color=skin_pale, rx_scale=1.18, rz_scale=1.22))

    thigh = upload_mesh(make_lathe([
        (0.068, 0.0), (0.060, -0.12), (0.050, -0.24), (0.052, -0.34),
    ], segs=8, color=skin_pale, rx_scale=0.98, rz_scale=1.08))
    knee = upload_mesh(make_lathe([
        (0.014, 0.056), (0.056, 0.016), (0.056, -0.016), (0.014, -0.056),
    ], segs=8, color=skin_hollow))
    shin = upload_mesh(make_lathe([
        (0.052, 0.0), (0.056, -0.12), (0.044, -0.26), (0.048, -0.36),
    ], segs=8, color=skin_pale))
    foot = upload_mesh(make_lathe([
        (0.046, -0.05), (0.072, 0.02), (0.078, 0.11), (0.062, 0.19), (0.020, 0.23),
    ], segs=8, color=skin_hollow, rx_scale=1.18, rz_scale=0.58))

    # 4. Olive-green leaf belt + waving cape-physics SpringChain leaf skirt fronds around his chubby waist!
    leaf_belt = upload_mesh(make_lathe([(0.238, 0.20), (0.248, 0.24), (0.236, 0.28)], segs=12, color=leaf_dark, rx_scale=1.13, rz_scale=1.05))
    leaf_seg_top = upload_mesh(make_lathe([
        (0.052, 0.00), (0.078, -0.07), (0.068, -0.15),
    ], segs=6, color=mask_olive, rx_scale=1.38, rz_scale=0.22))
    leaf_seg_tip = upload_mesh(make_lathe([
        (0.064, 0.00), (0.044, -0.08), (0.008, -0.16),
    ], segs=6, color=leaf_tip, rx_scale=1.32, rz_scale=0.20))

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
        "head_dome": head_dome, "mask_band": mask_band, "mask_snout": mask_snout,
        "eye_white": eye_w, "eye_iris": eye_i, "eye_pupil": eye_p, "eye_glint": eye_g, "brow": brow, "eyestalk": eyestalk,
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

    def _aim_spear(target_pitch: float, lean: float, sw: float, el: float, pelvis_p: float = 0.0) -> float:
        """Exact wrist_pitch solver so the +Y spear points at `target_pitch` (+1.57 = dead-horizontal +Z!)."""
        return target_pitch - (pelvis_p + lean + (-0.85 + sw) - el + MR_MINION_RIG.weapon_base_pitch)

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
        # Right arm holds spear angled forward-ready & bouncing playfully; left arm flared out crab-style!
        _sw_c = 0.20 + b2 * 0.14
        _el_c = 0.88 - b2 * 0.12
        _wp_c = _aim_spear(0.95 + b2 * 0.10, pose.torso_lean, _sw_c, _el_c, pose.pelvis_pitch)
        pose.arm_r = ArmPose(mode="fk", swing=_sw_c, yaw=-0.18, roll=0.18, elbow=_el_c, wrist_pitch=_wp_c)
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
        # Spear rockets DEAD-HORIZONTAL straight forward in 3 frames!
        sw_r = heval(u, [(0.00, 0.20, 0.0), (0.24, 0.42, 0.0), (0.34, -0.58, 0.0), (0.48, -0.52, 0.0), (1.00, 0.20, 0.0)])
        el_r = heval(u, [(0.00, 0.88, 0.0), (0.24, 1.38, 0.0), (0.34, 0.06, 0.0), (0.48, 0.10, 0.0), (1.00, 0.88, 0.0)])
        tz_r = heval(u, [(0.00, 0.00, 0.0), (0.24, -0.08, 0.0), (0.36, 0.12, 0.0), (0.50, 0.10, 0.0), (1.00, 0.00, 0.0)])
        sp_tgt = heval(u, [(0.00, 1.00, 0.0), (0.22, 1.48, 0.0), (0.32, 1.57, 0.0), (0.52, 1.57, 0.0), (1.00, 1.00, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.08, roll=0.10, elbow=el_r, thrust_z=tz_r, wrist_pitch=_aim_spear(sp_tgt, pose.torso_lean, sw_r, el_r))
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
        sp_tgt = heval(u, [(0.00, 1.00, 0.0), (0.32, 1.52, 0.0), (0.42, 1.57, 0.0), (0.66, 1.57, 0.0), (1.00, 1.00, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.05, roll=0.06, elbow=el_r, thrust_z=tz_r, wrist_pitch=_aim_spear(sp_tgt, pose.torso_lean, sw_r, el_r))
        pose.arm_l = ArmPose(mode="fk", swing=0.72, yaw=0.40, roll=-0.95, elbow=0.45)
        if 0.40 <= u <= 0.62:
            hit_bone = "spear"
        return pose, py_off, step_d, hit_bone

    if state == "BACKFLIP":
        # Cute tucked chibi 360-deg backward somersault evasive dodge!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.16, 0.08, 0.0), (0.48, -1.45, -4.2), (0.78, -2.55, -0.6), (1.00, -2.65, 0.0)])
        py_off = heval(u, [(0.00, 0.45, 0.0), (0.16, 0.24, 0.0), (0.48, 1.18, 0.0), (0.78, 0.24, 0.0), (1.00, 0.45, 0.0)])
        pose.rag_pitch = heval(u, [(0.00, 0.00, 0.0), (0.16, 0.18, 0.0), (0.76, -2.0 * np.pi, 0.0), (1.00, -2.0 * np.pi, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.28, 0.0), (0.16, 0.52, 0.0), (0.48, -0.25, 0.0), (0.78, 0.56, 0.0), (1.00, 0.28, 0.0)])
        # Tight adorable knee tuck mid-flip -> frog-squash landing!
        pose.leg_l_roll, pose.leg_r_roll = -0.24, 0.24
        pose.leg_l_ang = heval(u, [(0.00, -0.20, 0.0), (0.16, -0.72, 0.0), (0.46, -1.55, 0.0), (0.78, -0.76, 0.0), (1.00, -0.20, 0.0)])
        pose.leg_r_ang = heval(u, [(0.00, -0.20, 0.0), (0.16, -0.72, 0.0), (0.46, -1.55, 0.0), (0.78, -0.76, 0.0), (1.00, -0.20, 0.0)])
        pose.knee_l_ang = heval(u, [(0.00, 0.55, 0.0), (0.16, 1.55, 0.0), (0.46, 2.25, 0.0), (0.78, 1.62, 0.0), (1.00, 0.55, 0.0)])
        pose.knee_r_ang = heval(u, [(0.00, 0.55, 0.0), (0.16, 1.55, 0.0), (0.46, 2.25, 0.0), (0.78, 1.62, 0.0), (1.00, 0.55, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=0.45, yaw=-0.15, roll=0.22, elbow=1.25, wrist_pitch=-0.35)
        pose.arm_l = ArmPose(mode="fk", swing=0.45, yaw=0.25, roll=-0.45, elbow=1.35)
        return pose, py_off, step_d, hit_bone

    if state == "SPROUT_HELICOPTER":
        # Reverse Marth Dolphin Slash rocket from the sky!
        # 1) Brief sprout telegraph (0..0.12) -> rapid evasive rocket UP (0.12..0.34)
        # 2) Slow-drift apex hover cocking spear way back with charge tremor (0.34..0.48)
        # 3) EXPLOSIVE 5-frame rocket dive straight down & forward (0.48..0.60)
        # 4) Elastic ground-impact skid + huge forward spear recoil & damped leg-jiggle (0.60..0.82) -> spring back!
        pose.foot_lunge = True
        kick = float(np.sin(t * 36.0))
        chg = float(np.sin(t * 88.0)) * (1.0 if 0.34 <= u <= 0.48 else 0.0)
        jig = (float(np.exp(-11.0 * (u - 0.60))) * float(np.sin((u - 0.60) * 68.0))) if u > 0.60 else 0.0
        # Fast explosive dive (0.48 -> 0.60) + elastic forward skid overshoot on touchdown (0.60 -> 0.76 -> 1.00)!
        step_d = heval(u, [
            (0.00, 0.00, 0.0), (0.12, -0.06, 0.0), (0.34, -0.50, 0.0), (0.48, -0.52, 0.0),
            (0.60, 2.55, 14.0), (0.72, 3.35, 1.2), (0.82, 3.22, -0.8), (1.00, 3.10, 0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.45, 0.0), (0.11, 0.24, 0.0), (0.34, 2.35, 1.2), (0.48, 2.42, 0.0),
            (0.60, 0.26, -12.0), (0.70, 0.22, 0.0), (0.84, 0.46, 0.0), (1.00, 0.45, 0.0),
        ])
        # Deep elastic forward lunge-recoil on landing (torso surges to 1.08 + spear recoils forward!)
        pose.torso_lean = heval(u, [
            (0.00, 0.25, 0.0), (0.12, 0.38, 0.0), (0.36, -0.10, 0.0), (0.48, 0.18, 0.0),
            (0.58, 0.82, 0.0), (0.68, 1.08, 0.0), (0.82, 0.42, 0.0), (1.00, 0.25, 0.0),
        ]) + 0.04 * chg + 0.06 * jig
        pose.torso_twist = heval(u, [
            (0.00, -0.20, 0.0), (0.34, -0.15, 0.0), (0.48, -0.90, 0.0),
            (0.58, 0.56, 0.0), (0.70, 0.72, 0.0), (0.84, 0.18, 0.0), (1.00, -0.20, 0.0),
        ]) + 0.05 * chg
        pose.head_yaw = -pose.torso_twist * 0.78
        pose.head_pitch = heval(u, [(0.00, -0.15, 0.0), (0.36, 0.12, 0.0), (0.66, -0.78, 0.0), (1.00, -0.15, 0.0)])
        # Stretch sleek during rocket ascent/dive -> elastic pancake-squash & forward stretch on landing skid!
        if 0.12 <= u <= 0.34:
            pose.stretch_vec = (0.86, 1.22, 0.86)
        elif 0.48 <= u < 0.60:
            pose.stretch_vec = (0.78, 0.86, 1.42)
        elif 0.60 <= u <= 0.76:
            _sq_k = float(np.sin(min(1.0, (u - 0.60) / 0.16) * np.pi))
            pose.stretch_vec = (1.0 + 0.30 * _sq_k, 1.0 - 0.28 * _sq_k, 1.0 + 0.26 * _sq_k)
        pose.leg_l_roll, pose.leg_r_roll = -0.32, 0.32
        if 0.13 <= u <= 0.48:
            pose.leg_l_ang = -0.15 + kick * 0.65
            pose.leg_r_ang = -0.15 - kick * 0.65
            pose.knee_l_ang = 0.55 + max(0.0, kick) * 0.72
            pose.knee_r_ang = 0.55 + max(0.0, -kick) * 0.72
        else:
            # Front leg braces hard against skid; back leg whips & jiggles from elastic deceleration!
            pose.leg_l_ang = heval(u, [(0.48, -0.20, 0.0), (0.60, -0.82, 0.0), (0.72, -0.95, 0.0), (1.00, -0.20, 0.0)])
            pose.leg_r_ang = heval(u, [(0.48, 0.20, 0.0), (0.60, 0.92, 0.0), (0.72, 1.12, 0.0), (1.00, 0.20, 0.0)]) + 0.18 * jig
            pose.knee_l_ang = heval(u, [(0.48, 0.65, 0.0), (0.62, 1.38, 0.0), (0.74, 1.25, 0.0), (1.00, 0.55, 0.0)])
            pose.knee_r_ang = heval(u, [(0.48, 0.55, 0.0), (0.62, 0.22, 0.0), (0.74, 0.28, 0.0), (1.00, 0.55, 0.0)]) + 0.14 * abs(jig)
        # Cocks spear WAY back at apex (0.48) -> snaps dead-horizontal on rocket dive (0.54) -> recoils EXTRA FAR forward on touchdown (0.60..0.74)!
        sw_r = heval(u, [
            (0.00, 0.20, 0.0), (0.34, 0.35, 0.0), (0.48, 0.94, 0.0),
            (0.55, -0.78, 0.0), (0.68, -0.92, 0.0), (0.82, -0.35, 0.0), (1.00, 0.20, 0.0),
        ]) + 0.05 * chg
        el_r = heval(u, [(0.00, 0.88, 0.0), (0.48, 1.66, 0.0), (0.55, 0.03, 0.0), (0.74, 0.04, 0.0), (1.00, 0.88, 0.0)])
        tz_r = heval(u, [(0.00, 0.00, 0.0), (0.48, -0.10, 0.0), (0.56, 0.12, 0.0), (0.68, 0.15, 0.0), (0.84, 0.04, 0.0), (1.00, 0.00, 0.0)])
        sp_tgt = heval(u, [(0.00, 0.95, 0.0), (0.36, 0.85, 0.0), (0.48, 1.82, 0.0), (0.55, 1.72, 0.0), (0.64, 1.57, 0.0), (0.76, 1.57, 0.0), (1.00, 0.95, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.06, roll=0.06, elbow=el_r, thrust_z=tz_r, wrist_pitch=_aim_spear(sp_tgt, pose.torso_lean, sw_r, el_r))
        pose.arm_l = ArmPose(mode="fk", swing=0.72, yaw=0.38, roll=-0.92, elbow=0.45)
        if 0.48 <= u <= 0.68:
            hit_bone = "spear"
        return pose, py_off, step_d, hit_bone

    if state == "EYE_POP_STALK":
        # Surreal 2: Googly eyes shoot way forward on eyestalks -> body slingshots forward along stalks poking dead-horizontal with his spear!
        pose.foot_lunge = True
        chg = float(np.sin(t * 78.0)) * (1.0 if 0.14 <= u <= 0.46 else 0.0)
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.46, -0.28, 0.0), (0.60, 2.75, 5.5), (0.76, 2.90, 0.0), (1.00, 2.60, 0.0)])
        py_off = heval(u, [(0.00, 0.45, 0.0), (0.46, 0.30, 0.0), (0.60, 0.38, 0.0), (1.00, 0.45, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.28, 0.0), (0.46, 0.45, 0.0), (0.58, 0.88, 0.0), (0.76, 0.78, 0.0), (1.00, 0.28, 0.0)]) + 0.03 * chg
        pose.torso_twist = heval(u, [(0.00, -0.20, 0.0), (0.46, -0.80, 0.0), (0.58, 0.55, 0.0), (1.00, -0.20, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.85
        pose.head_pitch = heval(u, [(0.00, -0.15, 0.0), (0.46, -0.35, 0.0), (0.58, -0.72, 0.0), (1.00, -0.15, 0.0)])
        pose.stretch_vec = (0.82, 0.88, 1.38) if (0.48 <= u <= 0.68) else (1.0, 1.0, 1.0)
        pose.leg_l_roll, pose.leg_r_roll = -0.28, 0.28
        pose.leg_l_ang = heval(u, [(0.00, -0.22, 0.0), (0.46, -0.58, 0.0), (0.58, -0.90, 0.0), (1.00, -0.22, 0.0)])
        pose.leg_r_ang = heval(u, [(0.00, 0.20, 0.0), (0.46, 0.45, 0.0), (0.58, 1.08, 0.0), (1.00, 0.20, 0.0)])
        pose.knee_l_ang = heval(u, [(0.00, 0.55, 0.0), (0.46, 1.25, 0.0), (0.58, 1.12, 0.0), (1.00, 0.55, 0.0)])
        pose.knee_r_ang = heval(u, [(0.00, 0.55, 0.0), (0.46, 1.12, 0.0), (0.58, 0.22, 0.0), (1.00, 0.55, 0.0)])
        # Snaps spear DEAD-HORIZONTAL straight ahead along his stretched eyestalks!
        sw_r = heval(u, [(0.00, 0.20, 0.0), (0.44, 0.72, 0.0), (0.54, -0.68, 0.0), (0.74, -0.62, 0.0), (1.00, 0.20, 0.0)])
        el_r = heval(u, [(0.00, 0.88, 0.0), (0.44, 1.62, 0.0), (0.54, 0.04, 0.0), (0.74, 0.08, 0.0), (1.00, 0.88, 0.0)])
        sp_tgt = heval(u, [(0.00, 1.00, 0.0), (0.42, 1.54, 0.0), (0.52, 1.57, 0.0), (0.76, 1.57, 0.0), (1.00, 1.00, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.04, roll=0.05, elbow=el_r, thrust_z=0.12 if 0.48 <= u <= 0.72 else -0.10, wrist_pitch=_aim_spear(sp_tgt, pose.torso_lean, sw_r, el_r))
        pose.arm_l = ArmPose(mode="fk", swing=0.75, yaw=0.45, roll=-0.95, elbow=0.40)
        if 0.48 <= u <= 0.72:
            hit_bone = "spear"
        return pose, py_off, step_d, hit_bone

    if state == "BELLY_BALLOON":
        # Surreal 3: Inflates chubby belly 1.9x wide like a pufferfish, bounces twice off dirt, then deflates violently into a horizontal spear rocket!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.50, -0.15, 0.0), (0.68, 2.85, 4.5), (0.82, 3.05, 0.0), (1.00, 2.85, 0.0)])
        # Two bouncy pufferfish hops (0.14..0.32 and 0.32..0.50) -> low horizontal balloon rocket!
        py_off = heval(u, [
            (0.00, 0.45, 0.0), (0.14, 0.30, 0.0), (0.24, 0.86, 0.0), (0.34, 0.26, 0.0),
            (0.43, 0.92, 0.0), (0.52, 0.32, 0.0), (0.66, 0.52, 0.0), (0.82, 0.32, 0.0), (1.00, 0.45, 0.0),
        ])
        # Dramatic inflation (1.92x wide!) -> violent thin deflation rocket (0.68x wide, 1.38x long)!
        inf = heval(u, [(0.00, 1.0, 0.0), (0.18, 1.65, 0.0), (0.48, 1.95, 0.0), (0.56, 0.70, 0.0), (0.76, 0.78, 0.0), (1.00, 1.0, 0.0)])
        sy_b = heval(u, [(0.00, 1.0, 0.0), (0.48, 1.38, 0.0), (0.56, 1.35, 0.0), (1.00, 1.0, 0.0)])
        pose.stretch_vec = (inf, sy_b, inf)
        pose.torso_lean = heval(u, [(0.00, 0.25, 0.0), (0.48, -0.18, 0.0), (0.60, 1.25, 0.0), (0.78, 1.10, 0.0), (1.00, 0.25, 0.0)])
        pose.head_pitch = heval(u, [(0.00, -0.15, 0.0), (0.60, -0.92, 0.0), (1.00, -0.15, 0.0)])
        pose.rag_roll = float(np.sin(t * 24.0)) * (0.22 if 0.54 <= u <= 0.76 else 0.08)
        pose.leg_l_roll, pose.leg_r_roll = -0.38, 0.38
        pose.leg_l_ang = heval(u, [(0.00, -0.20, 0.0), (0.48, -0.55, 0.0), (0.62, 0.95, 0.0), (1.00, -0.20, 0.0)])
        pose.leg_r_ang = heval(u, [(0.00, -0.20, 0.0), (0.48, -0.55, 0.0), (0.62, 1.05, 0.0), (1.00, -0.20, 0.0)])
        pose.knee_l_ang = heval(u, [(0.00, 0.55, 0.0), (0.48, 1.35, 0.0), (0.62, 0.35, 0.0), (1.00, 0.55, 0.0)])
        pose.knee_r_ang = heval(u, [(0.00, 0.55, 0.0), (0.48, 1.35, 0.0), (0.62, 0.35, 0.0), (1.00, 0.55, 0.0)])
        sw_r = heval(u, [(0.00, 0.20, 0.0), (0.48, 0.35, 0.0), (0.58, -1.05, 0.0), (0.78, -0.95, 0.0), (1.00, 0.20, 0.0)])
        el_r = heval(u, [(0.00, 0.88, 0.0), (0.58, 0.05, 0.0), (0.78, 0.08, 0.0), (1.00, 0.88, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.04, roll=0.05, elbow=el_r, wrist_pitch=-0.35)
        pose.arm_l = ArmPose(mode="fk", swing=0.78, yaw=0.35, roll=-0.85, elbow=0.45)
        if 0.54 <= u <= 0.76:
            hit_bone = "spear"
        return pose, py_off, step_d, hit_bone

    if state == "POGO_SPEAR_VAULT":
        # Surreal 4: Jams spear into dirt, vaults up onto shaft squashing flat like a spring -> boings into spinning downward slam!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.28, 0.35, 0.0), (0.54, 1.20, 2.2), (0.76, 2.45, 1.5), (1.00, 2.45, 0.0)])
        py_off = heval(u, [(0.00, 0.45, 0.0), (0.24, 1.25, 0.0), (0.36, 1.05, 0.0), (0.56, 2.05, 0.0), (0.76, 0.26, 0.0), (1.00, 0.45, 0.0)])
        # Cartoon pancake-squash perched on spear (u=0.28..0.40) -> stretched boing -> forward 360 spin slam!
        if 0.24 <= u <= 0.40:
            pose.stretch_vec = (1.42, 0.62, 1.42)
        elif 0.40 < u <= 0.60:
            pose.stretch_vec = (0.82, 1.28, 0.82)
        elif 0.74 <= u <= 0.86:
            pose.stretch_vec = (1.28, 0.74, 1.28)
        pose.rag_pitch = heval(u, [(0.00, 0.00, 0.0), (0.42, 0.00, 0.0), (0.74, 2.0 * np.pi, 0.0), (1.00, 2.0 * np.pi, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.25, 0.0), (0.34, 0.45, 0.0), (0.76, 0.65, 0.0), (1.00, 0.25, 0.0)])
        pose.leg_l_roll, pose.leg_r_roll = -0.30, 0.30
        pose.leg_l_ang = heval(u, [(0.00, -0.20, 0.0), (0.34, -1.25, 0.0), (0.56, -0.35, 0.0), (0.76, -0.78, 0.0), (1.00, -0.20, 0.0)])
        pose.leg_r_ang = heval(u, [(0.00, -0.20, 0.0), (0.34, -1.25, 0.0), (0.56, 0.45, 0.0), (0.76, 0.68, 0.0), (1.00, -0.20, 0.0)])
        pose.knee_l_ang = heval(u, [(0.00, 0.55, 0.0), (0.34, 2.05, 0.0), (0.56, 0.65, 0.0), (0.76, 1.45, 0.0), (1.00, 0.55, 0.0)])
        pose.knee_r_ang = heval(u, [(0.00, 0.55, 0.0), (0.34, 2.05, 0.0), (0.56, 0.55, 0.0), (0.76, 1.25, 0.0), (1.00, 0.55, 0.0)])
        # Points spear straight down during pogo perch (0.16..0.44), then slams forward!
        sw_r = heval(u, [(0.00, 0.20, 0.0), (0.24, 1.35, 0.0), (0.40, 1.35, 0.0), (0.64, -0.95, 0.0), (0.80, -0.65, 0.0), (1.00, 0.20, 0.0)])
        el_r = heval(u, [(0.00, 0.88, 0.0), (0.28, 0.15, 0.0), (0.64, 0.08, 0.0), (1.00, 0.88, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=0.0, roll=0.08, elbow=el_r, wrist_pitch=0.65 if 0.16 <= u <= 0.42 else -0.28)
        pose.arm_l = ArmPose(mode="fk", swing=0.45, yaw=0.35, roll=-0.75, elbow=0.75)
        if 0.62 <= u <= 0.80:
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

    # 1. Chubby, rotund chibi bean pelvis & torso + olive leaf belt (supports stretch_vec squash-and-stretch!)
    _sx, _sy, _sz = pose.stretch_vec
    _has_st = (_sx != 1.0 or _sy != 1.0 or _sz != 1.0)
    _st_m = mat4_scale(_sx, _sy, _sz) if _has_st else None
    p_draw = (p_root @ _st_m) if _has_st else p_root
    u_draw = (u_torso @ _st_m) if _has_st else u_torso
    draw_fn(meshes["torso_lower"], p_draw, emissive=emissive)
    draw_fn(meshes["torso_upper"], u_draw, emissive=emissive)
    draw_fn(meshes["leaf_belt"], p_draw, emissive=emissive)

    # 2. Waving Cape-Physics Leaf Skirt (7 olive-green leaf fronds hugging his chubby waist!)
    if actor is not None:
        l_chains = actor.get("leaf_skirt_chains")
        if l_chains is None:
            l_chains = [SpringChain(num_nodes=3, seg_len=0.145, gravity=-10.0, drag=0.82, constraint_iters=3) for _ in range(7)]
            actor["leaf_skirt_chains"] = l_chains
        _p_rot = p_root[:3, :3]
        for lci in range(7):
            ang_l = (lci / 7.0) * 2.0 * np.pi + 0.22
            lx = float(np.sin(ang_l)) * 0.255
            lz = float(np.cos(ang_l)) * 0.235
            anch = (p_root @ np.array([lx, 0.23, lz, 1.0], dtype=np.float32))[:3]
            # Radial outward leaf flare so fronds billow cleanly around his plump belly like a cape!
            out_local = np.array([float(np.sin(ang_l)) * 3.2, -0.4, float(np.cos(ang_l)) * 3.2], dtype=np.float32)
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

    # 5. Chubby Pill-Dome Minion Head + Olive-Green Mask + Huge Asymmetrical Googly Eyes + Manic Grin + Telegraph Sprout!
    draw_fn(meshes["head_dome"], h_root, emissive=emissive)
    draw_fn(meshes["mask_band"], h_root, emissive=emissive)
    draw_fn(meshes["mask_snout"], h_root @ mat4_translate(0.0, 0.155, 0.205), emissive=emissive)

    # Expressive huge googly eyes (with surreal EYE_POP_STALK telescope eyestalks!)
    _eye_pop_z = 0.0
    if st == "EYE_POP_STALK":
        _eye_pop_z = heval(u_st, [(0.00, 0.0, 0.0), (0.14, 0.0, 0.0), (0.34, 1.35, 0.0), (0.50, 1.42, 0.0), (0.64, 0.0, 0.0), (1.00, 0.0, 0.0)])
    _e_sc = 1.28 if (is_hurt or (st == "SPROUT_HELICOPTER" and 0.48 <= u_st <= 0.62) or _eye_pop_z > 0.2) else (1.06 if is_aggro else 1.0)
    _jit_x = float(np.sin(t * 52.0)) * (0.012 if (is_aggro or is_telegraph or _eye_pop_z > 0.1) else 0.004)
    _jit_y = float(np.cos(t * 41.0)) * (0.008 if (is_aggro or is_telegraph or _eye_pop_z > 0.1) else 0.003)
    _br_y = 0.305 if is_hurt else (0.262 if is_aggro else 0.280)
    _br_z = 0.24 if is_hurt else (-0.42 if is_aggro else -0.10)
    _se_tex = meshes.get("surreal_eye_tex")
    for s_eye, sc_e, px_off in ((-1.0, 1.08, -0.007), (1.0, 0.96, 0.009)):
        if _eye_pop_z > 0.04:
            # Draw fleshy rubber eyestalk bridging mask socket -> popped eyeball!
            st_m = h_root @ mat4_translate(s_eye * 0.088, 0.210, 0.185) @ mat4_rot_x(float(np.pi * 0.5)) @ mat4_scale(1.0, _eye_pop_z, 1.0)
            draw_fn(meshes["eyestalk"], st_m, emissive=emissive + 0.06)
        ey_m = h_root @ mat4_translate(s_eye * 0.088, 0.210, 0.195 + _eye_pop_z) @ mat4_scale(sc_e * _e_sc, sc_e * 1.06 * _e_sc, sc_e)
        draw_fn(meshes["eye_white"], ey_m, tex=_se_tex, emissive=emissive + 0.16)
        draw_fn(meshes["eye_iris"], ey_m @ mat4_translate(px_off + _jit_x * s_eye, -0.004 + _jit_y, 0.044), emissive=emissive + 0.22)
        draw_fn(meshes["eye_pupil"], ey_m @ mat4_translate((px_off + _jit_x * s_eye) * 1.2, -0.006 + _jit_y, 0.058), emissive=emissive)
        draw_fn(meshes["eye_glint"], ey_m @ mat4_translate((px_off + _jit_x * s_eye) * 1.0 - 0.018, 0.018 + _jit_y, 0.064), emissive=1.45)
        draw_fn(meshes["brow"], h_root @ mat4_translate(s_eye * 0.090, _br_y, 0.210) @ mat4_rot_z(s_eye * _br_z), emissive=emissive)

    # Wide manic toothy grin + pink tongue
    _m_sc = 1.25 if is_hurt else (1.12 if is_aggro else 1.0)
    m_mat = h_root @ mat4_translate(0.0, 0.055, 0.212) @ mat4_scale(_m_sc, _m_sc, 1.0)
    draw_fn(meshes["mouth_cav"], m_mat, emissive=emissive + 0.06)
    draw_fn(meshes["tongue"], m_mat @ mat4_translate(0.0, -0.018, 0.016), emissive=emissive + 0.08)
    draw_fn(meshes["teeth"], m_mat @ mat4_translate(0.0, 0.020, 0.018), emissive=emissive + 0.10)

    # Twitching olive-green head sprout (brief vibrate telegraph 0..0.14 -> scales 3.2x & spins like a propeller flying up & forward through 0.78!)
    _heli_tele = (st == "SPROUT_HELICOPTER" and u_st < 0.14)
    _heli_on = (st == "SPROUT_HELICOPTER" and 0.14 <= u_st <= 0.78)
    _sp_sc = heval(u_st, [(0.00, 1.0, 0.0), (0.14, 1.4, 0.0), (0.22, 3.2, 0.0), (0.72, 3.2, 0.0), (0.86, 1.0, 0.0), (1.00, 1.0, 0.0)]) if st == "SPROUT_HELICOPTER" else 1.0
    _sp_spin = (t * 46.0) if _heli_on else 0.0
    _sp_vib = 0.0 if _heli_on else (float(np.sin(t * 84.0)) * 0.34 if (is_telegraph or _heli_tele) else float(np.sin(t * 6.5)) * 0.10)
    _sp_m = h_root @ mat4_translate(0.0, 0.37, -0.01) @ mat4_rot_y(_sp_spin) @ mat4_rot_z(_sp_vib) @ mat4_rot_x(-0.12 if (is_telegraph or _heli_tele) else 0.08) @ mat4_scale(_sp_sc, _sp_sc, _sp_sc)
    _sp_em = emissive + (0.45 if _heli_on else (0.38 if (is_telegraph or _heli_tele) else 0.04))
    draw_fn(meshes["sprout_stem"], _sp_m, emissive=_sp_em)
    draw_fn(meshes["sprout_leaf"], _sp_m @ mat4_translate(0.0, 0.10, 0.0) @ mat4_rot_z(1.25 if _heli_on else 0.68) @ mat4_rot_x(0.25), emissive=_sp_em)
    draw_fn(meshes["sprout_leaf"], _sp_m @ mat4_translate(0.0, 0.11, 0.0) @ mat4_rot_z(-1.25 if _heli_on else -0.74) @ mat4_rot_x(-0.20), emissive=_sp_em)


# ---------------------------------------------------------------------------
# AI Move Selector (Bouncy Crab Skirmisher: Quick Poke, Deep Lunge, Spooky Hop)
# ---------------------------------------------------------------------------

def pick_mr_minion_move(actor: dict, dist: float, rng) -> str:
    """Randomized 5-move nimble skirmisher AI with anti-repeat memory across overlapping ranges:
      - BACKFLIP:           Evasive chibi ground dodge
      - SPROUT_HELICOPTER:  Evasive aerial sprout-dodge -> spear-cocked forward helicopter attack
      - QUICK_POKE:         Fast close-range spear jab
      - DEEP_LUNGE:         Mid-range low ground skewer
      - EYE_POP_STALK:      Mid/far surreal eyestalk lock-on -> slingshot spear poke
    """
    ctx = actor.get("target_ctx", {})
    target_atk = bool(ctx.get("target_attacking", False))
    last_m = actor.get("_last_move")

    def _choose(options):
        # options = [(move_name, weight), ...]; down-weight immediate repeat for lively variety!
        adj = [(m, w * (0.25 if m == last_m else 1.0)) for m, w in options if MR_MINION_MOVES.get(m, {}).get("enabled", True)]
        tot = sum(w for _, w in adj)
        r = float(rng.random()) * tot
        acc = 0.0
        picked = adj[0][0]
        for m, w in adj:
            acc += w
            if r <= acc:
                picked = m
                break
        actor["_last_move"] = picked
        return picked

    # 1. Reactive Dodge when player swings close: mix BACKFLIP and aerial SPROUT_HELICOPTER!
    if target_atk and dist < 3.10 and float(rng.random()) < 0.72:
        return _choose([("BACKFLIP", 0.55), ("SPROUT_HELICOPTER", 0.45)])

    # 2. Close range (< 2.55m): fast poke, backflip evade, or helicopter dodge-counter
    if dist < 2.55:
        return _choose([("QUICK_POKE", 0.42), ("BACKFLIP", 0.32), ("SPROUT_HELICOPTER", 0.26)])

    # 3. Mid range (2.55m - 4.20m): rich random mix across all overlapping gap-closers & pokes!
    if dist < 4.20:
        return _choose([("EYE_POP_STALK", 0.34), ("DEEP_LUNGE", 0.30), ("SPROUT_HELICOPTER", 0.24), ("QUICK_POKE", 0.12)])

    # 4. Far range (>= 4.20m): telescope eyestalk skewer, helicopter swoop, or deep lunge
    return _choose([("EYE_POP_STALK", 0.48), ("SPROUT_HELICOPTER", 0.28), ("DEEP_LUNGE", 0.24)])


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
