"""Mr. Mole (BOSS): Huge, Sexy, Muscular Monty Mole wielding Two Colossal Greatswords.

Built cleanly on visuals/rig.py + visuals/combat_actor.py, exporting MR_MOLE_SPEC (is_boss=True):
  - Huge heroic V-taper muscular Monty Mole (golden-ochre fur, sculpted cream pecs/abs,
    iconic puffy white cheeks, glossy black button nose, buck teeth, smug ^ ^ squint eyes,
    black whiskers, and digging claws).
  - Dark Souls Pastel-Pink "Fishnet" Armor: open-weave criss-cross rose-gold/pink chainmail
    mesh across his chest, asymmetrical filigree pauldron, rose-steel gauntlets & greaves,
    and a fluttering SpringChain pastel-pink waist sash.
  - Dual Colossal Rose-Steel Greatswords swung like lightweight weapons (Radahn x Ringed
    Knight Paired Greatswords x Melee Marth/Peach/Falcon/Ganondorf):
      * SCISSOR_CLAP     - Radahn dual-blade shear clap + huge Sakurai cloud burst & pink sparkles
      * PAIRED_FLURRY    - Effortless 4-hit Marth/Radahn ballet flurry w/ dramatic snap acceleration
      * SPARKLE_DRAG     - Ringed Knight twin ground-drag charge -> soaring sparkle uppercut
      * BURROW_UPPERCUT  - Classic Monty Mole nose-dive burrow -> erupting glitter volcano
      * FLEX_SHOCKWAVE   - Smug double-bicep bodybuilder flex -> pastel-pink sparkle shockwave
  - Phase 2 Surreal Form (<55% HP or force_phase2):
      * Covered in dangling SpringChain Ham-Bear Tops (shoulders) & Bottoms (hips) that drag
        and bob organically with hair/cape physics!
      * HAM_BITE_LASH    - Shoulder Ham-Bear tops launch on stretchy flesh-tendrils to chomp & snap back
      * HAM_KICK_VOLLEY  - Hip Ham-Bear bottoms launch Mario-64 stretch kicks while Mr. Mole flexes!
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
    make_limb_mat,
    mat4_rot_x,
    mat4_rot_y,
    mat4_rot_z,
    mat4_scale,
    mat4_translate,
)


# ---------------------------------------------------------------------------
# Huge Heroic V-Taper Muscular Monty Mole Boss Rig
# ---------------------------------------------------------------------------

MR_MOLE_RIG = RigSpec(
    shoulder_x=0.34,
    shoulder_y=0.98,
    upper_arm_len=0.40,
    forearm_len=0.38,
    ik_l1=0.42,
    ik_l2=0.40,
    hip_x=0.19,
    hip_y=0.04,
    thigh_len=0.44,
    shin_len=0.42,
    waist_y=0.48,
    neck_y=1.10,
    height_scale=2.15,
    root_scale=2.02,
    hand_offset_y=-0.36,
    hand_offset_z=0.05,
    grip_offset_y=-0.35,
    grip_offset_z=0.05,
    weapon_base_pitch=1.45,
    belly_pos=(0.0, 0.56, 0.24),
    back_pos=(0.0, 0.82, -0.22),
)


# ---------------------------------------------------------------------------
# Boss Move Registry (Phase 1 Dual Greatswords + Phase 2 Ham-Bear Armor!)
# ---------------------------------------------------------------------------

MR_MOLE_MOVES = {
    "SCISSOR_CLAP": {
        "enabled": True, "dur": 1.68, "demo_dur": 2.05, "track_end": 0.40, "track_speed": 8.2,
        "active": (0.36, 0.58), "threat_range": 4.65, "is_heavy": True, "dmg": 24, "hyper_armor": True,
        "category": "dual_heavy",
        "dust_events": (
            {"u0": 0.40, "u1": 0.54, "socket": "hand_r", "count": 8, "spread": 0.48, "vx": 3.8, "vy": (1.0, 2.8), "life": 0.65, "shake": 0.36},
        ),
        "chains": (
            {"at_u": 0.64, "max_dist": 4.75, "prob": 0.50, "next": "PAIRED_FLURRY"},
        ),
    },
    "PAIRED_FLURRY": {
        "enabled": True, "dur": 2.15, "demo_dur": 2.45, "track_end": 0.80, "track_speed": 8.6,
        "active": (0.16, 0.86), "threat_range": 4.65, "is_heavy": True, "dmg": 19, "hyper_armor": True,
        "category": "dual_fast",
        "dust_events": (
            {"u0": 0.58, "u1": 0.68, "socket": "hand_r", "count": 6, "spread": 0.40, "vx": 3.2, "vy": (0.9, 2.2), "life": 0.52, "shake": 0.24},
            {"u0": 0.74, "u1": 0.86, "socket": "hand_l", "count": 8, "spread": 0.48, "vx": 3.8, "vy": (1.1, 2.8), "life": 0.65, "shake": 0.34},
        ),
    },
    "SPARKLE_DRAG": {
        "enabled": True, "dur": 1.92, "demo_dur": 2.25, "track_end": 0.62, "track_speed": 8.4,
        "active": (0.28, 0.74), "threat_range": 4.85, "is_heavy": True, "dmg": 25,
        "hyper_armor": True, "launcher": True,
        "category": "dual_charge",
        "dust_events": (
            {"u0": 0.32, "u1": 0.46, "socket": "hand_r", "count": 6, "spread": 0.42, "vx": 3.2, "vy": (0.9, 2.4), "life": 0.55, "shake": 0.24},
            {"u0": 0.56, "u1": 0.70, "socket": "hand_l", "count": 8, "spread": 0.48, "vx": 3.8, "vy": (1.2, 3.0), "life": 0.68, "shake": 0.36},
        ),
    },
    "BURROW_UPPERCUT": {
        "enabled": True, "dur": 2.15, "demo_dur": 2.55, "track_end": 0.60, "track_speed": 8.5,
        "active": (0.56, 0.80), "threat_range": 5.05, "is_heavy": True, "dmg": 28,
        "hyper_armor": True, "launcher": True,
        "category": "surreal_mole",
        "dust_events": (
            {"u0": 0.16, "u1": 0.28, "socket": "pelvis", "count": 6, "spread": 0.42, "vx": 2.8, "vy": (0.8, 2.0), "life": 0.55, "shake": 0.22},
            {"u0": 0.56, "u1": 0.72, "socket": "pelvis", "count": 10, "spread": 0.56, "vx": 4.2, "vy": (1.4, 3.4), "life": 0.75, "shake": 0.42},
        ),
    },
    "FLEX_SHOCKWAVE": {
        "enabled": True, "dur": 1.65, "demo_dur": 2.00, "track_end": 0.30, "track_speed": 4.8,
        "active": (0.42, 0.68), "threat_range": 4.10, "is_heavy": True, "dmg": 20, "hyper_armor": True,
        "category": "boss_flex",
        "dust_events": (
            {"u0": 0.44, "u1": 0.60, "socket": "pelvis", "count": 8, "spread": 0.52, "vx": 4.0, "vy": (1.0, 2.4), "life": 0.65, "shake": 0.34},
        ),
    },
    # Phase 2 Surreal Ham-Bear Armor Attacks!
    "HAM_BITE_LASH": {
        "enabled": True, "dur": 1.75, "demo_dur": 2.15, "track_end": 0.34, "track_speed": 5.8,
        "active": (0.36, 0.68), "threat_range": 4.85, "is_heavy": True, "dmg": 22, "hyper_armor": True,
        "category": "phase2_ham",
    },
    "HAM_KICK_VOLLEY": {
        "enabled": True, "dur": 1.80, "demo_dur": 2.20, "track_end": 0.36, "track_speed": 5.6,
        "active": (0.38, 0.72), "threat_range": 4.95, "is_heavy": True, "dmg": 25,
        "hyper_armor": True, "launcher": True,
        "category": "phase2_ham",
        "dust_events": (
            {"u0": 0.42, "u1": 0.64, "socket": "pelvis", "count": 6, "spread": 0.44, "vx": 3.4, "vy": (0.9, 2.2), "life": 0.56, "shake": 0.28},
        ),
    },
    "FLINCH": {
        "enabled": True, "dur": 0.52, "demo_dur": 0.68, "track_end": 0.0,
        "active": None, "threat_range": 0.0, "is_heavy": False, "dmg": 0,
        "category": "hitreact",
    },
}


# ---------------------------------------------------------------------------
# Procedural Low-Poly Meshes (Muscular Monty Mole + Pastel-Pink Fishnet +
# Dual Colossal Rose-Steel Greatswords + Phase 2 Ham-Bear Tops & Bottoms)
# ---------------------------------------------------------------------------

def build_mr_mole_meshes(upload_mesh, make_lathe, make_box, make_octa_puff) -> dict:
    # Dreamy pastel blue-grey Monty Mole palette (pops against the purple aurora & pink/red pustules!)
    mole_gold   = (0.56, 0.65, 0.78)
    mole_hi     = (0.68, 0.76, 0.88)
    mole_shade  = (0.40, 0.47, 0.59)
    mole_belly  = (0.84, 0.89, 0.96)
    mole_cream  = (0.97, 0.94, 0.88)
    cheek_white = (0.99, 0.98, 0.97)
    nose_black  = (0.08, 0.07, 0.10)
    claw_black  = (0.14, 0.12, 0.16)
    paw_pad     = (0.84, 0.89, 0.96)

    # Dark Souls Pastel-Pink "Fishnet" & Rose-Steel Greatsword palette
    pink_steel  = (0.96, 0.74, 0.86)
    pink_bright = (1.00, 0.86, 0.94)
    pink_deep   = (0.76, 0.40, 0.60)
    rose_gold   = (0.94, 0.68, 0.72)
    fishnet_c   = (0.86, 0.52, 0.72)
    cloud_pink  = (0.98, 0.88, 0.94)
    sparkle_c   = (1.00, 0.78, 0.96)

    # Phase 2 Ham-Bear Armor colors (matches visuals/ham_bear.py!)
    hb_fur      = (0.78, 0.76, 0.82)
    hb_dark     = (0.52, 0.49, 0.58)
    hb_snout    = (0.90, 0.76, 0.80)
    hb_iris     = (0.96, 0.30, 0.56)
    hb_blood    = (0.68, 0.06, 0.14)
    hb_flesh    = (0.58, 0.14, 0.22)

    # 1. Smooth Muscular Golden Monty Mole Body (no armor/fishnet/chest plates!) + Pastel-Pink & Red Pustules!
    pelvis = upload_mesh(make_lathe([
        (0.18, -0.06), (0.24, 0.04), (0.25, 0.20), (0.21, 0.40), (0.19, 0.48),
    ], segs=12, color=mole_gold, rx_scale=1.18, rz_scale=0.92))
    torso_upper = upload_mesh(make_lathe([
        (0.19, 0.46), (0.27, 0.64), (0.36, 0.84), (0.37, 0.96), (0.26, 1.06), (0.18, 1.12),
    ], segs=12, color=mole_hi, rx_scale=1.22, rz_scale=0.88))
    # Smooth lighter pastel ice-blue circular belly patch (classic Monty Mole texture!) + stubby bobbing tail!
    belly_circle = upload_mesh(make_lathe([
        (0.06, -0.22), (0.18, -0.14), (0.24, -0.02), (0.23, 0.12), (0.15, 0.22), (0.04, 0.27),
    ], segs=12, color=mole_belly, rx_scale=1.08, rz_scale=0.38))
    mole_tail = upload_mesh(make_lathe([
        (0.085, 0.0), (0.068, -0.12), (0.036, -0.24), (0.008, -0.32),
    ], segs=8, color=mole_gold))
    squint_eye_p2 = upload_mesh(make_box(0.078, 0.022, 0.022, (1.00, 0.55, 0.86)))
    slash_ribbon = upload_mesh(make_lathe([
        (0.024, 0.0), (0.036, -0.5), (0.020, -1.0),
    ], segs=5, color=(1.00, 0.72, 0.94), rx_scale=1.35, rz_scale=0.32))
    spore_mote_g = upload_mesh(make_octa_puff(0.045, (0.68, 0.98, 0.72)))
    spore_mote_p = upload_mesh(make_octa_puff(0.045, (1.00, 0.62, 0.88)))

    # Glossy pulsing pastel-pink & crimson-red pustules covering his smooth muscular body!
    pustule_pink = upload_mesh(make_lathe([
        (0.015, -0.035), (0.055, -0.010), (0.062, 0.018), (0.044, 0.048), (0.012, 0.060),
    ], segs=8, color=(0.98, 0.62, 0.80)))
    pustule_red = upload_mesh(make_lathe([
        (0.015, -0.035), (0.052, -0.010), (0.058, 0.018), (0.040, 0.046), (0.012, 0.056),
    ], segs=8, color=(0.86, 0.16, 0.28)))
    pustule_tip = upload_mesh(make_octa_puff(0.022, (1.00, 0.94, 0.72)))

    # Pustule-burst puffs: crimson blood + pastel sickly-mint green + pastel butter-yellow!
    puff_blood  = upload_mesh(make_octa_puff(0.16, (0.72, 0.06, 0.14)))
    puff_green  = upload_mesh(make_octa_puff(0.17, (0.66, 0.96, 0.68)))
    puff_yellow = upload_mesh(make_octa_puff(0.16, (0.98, 0.94, 0.56)))

    # 2. Iconic Monty Mole Head: Dome + Huge Puffy White Cheeks + Glossy Black Nose + Buck Teeth + Smug ^ ^ Eyes!
    head = upload_mesh(make_lathe([
        (0.16, -0.04), (0.23, 0.06), (0.24, 0.18), (0.21, 0.30), (0.14, 0.38), (0.03, 0.42),
    ], segs=12, color=mole_hi, rx_scale=1.08, rz_scale=1.02))
    cheek = upload_mesh(make_lathe([
        (0.04, -0.075), (0.105, -0.03), (0.115, 0.02), (0.095, 0.07), (0.03, 0.09),
    ], segs=9, color=cheek_white, rx_scale=1.18, rz_scale=0.92))
    nose = upload_mesh(make_lathe([
        (0.02, -0.045), (0.065, -0.01), (0.072, 0.02), (0.055, 0.055), (0.02, 0.068),
    ], segs=8, color=nose_black, rx_scale=1.18, rz_scale=0.95))
    nose_glint = upload_mesh(make_lathe([
        (0.004, -0.014), (0.018, 0.0), (0.004, 0.014),
    ], segs=6, color=(0.98, 0.99, 1.00), rx_scale=1.55, rz_scale=0.55))
    nose_glint2 = upload_mesh(make_octa_puff(0.007, (0.96, 0.98, 1.00)))
    tooth = upload_mesh(make_box(0.042, 0.078, 0.028, cheek_white))
    squint_eye = upload_mesh(make_box(0.076, 0.018, 0.020, nose_black))
    brow_ridge = upload_mesh(make_box(0.088, 0.022, 0.028, mole_shade))
    eye_glint_dot = upload_mesh(make_octa_puff(0.008, (1.00, 0.92, 0.98)))
    whisker = upload_mesh(make_lathe([(0.009, 0.0), (0.006, 0.09), (0.003, 0.16)], segs=5, color=nose_black))
    whisker_tip = upload_mesh(make_lathe([(0.005, 0.0), (0.003, 0.06), (0.0012, 0.12)], segs=5, color=(0.16, 0.14, 0.20)))

    # 3. Smooth Muscular Arms & Legs (warm golden Monty Mole fur, no armor!) + Digging Claws!
    upper_arm = upload_mesh(make_lathe([
        (0.115, 0.0), (0.135, -0.14), (0.125, -0.28), (0.098, -0.40),
    ], segs=10, color=mole_hi))
    elbow = upload_mesh(make_lathe([
        (0.02, 0.09), (0.095, 0.02), (0.095, -0.02), (0.02, -0.09),
    ], segs=8, color=mole_shade))
    forearm = upload_mesh(make_lathe([
        (0.100, 0.0), (0.118, -0.14), (0.108, -0.28), (0.092, -0.38),
    ], segs=10, color=mole_hi))
    hand = upload_mesh(make_lathe([
        (0.075, 0.02), (0.105, -0.04), (0.098, -0.11), (0.052, -0.15),
    ], segs=8, color=mole_gold, rx_scale=1.18, rz_scale=0.88))
    claw = upload_mesh(make_lathe([(0.020, 0.0), (0.012, -0.05), (0.003, -0.10)], segs=5, color=claw_black))
    thigh = upload_mesh(make_lathe([
        (0.135, 0.0), (0.145, -0.16), (0.125, -0.34), (0.105, -0.44),
    ], segs=10, color=mole_gold))
    knee = upload_mesh(make_octa_puff(0.098, mole_shade))
    shin = upload_mesh(make_lathe([
        (0.108, 0.0), (0.115, -0.18), (0.102, -0.34), (0.095, -0.42),
    ], segs=10, color=mole_gold))
    foot = upload_mesh(make_lathe([
        (0.06, -0.04), (0.135, 0.00), (0.145, 0.06), (0.09, 0.11),
    ], segs=8, color=mole_gold, rx_scale=1.12, rz_scale=1.65))
    foot_pad = upload_mesh(make_octa_puff(0.075, paw_pad))

    # 4. BALANCED ROSE-STEEL GREATSWORDS (trimmed ~22% so they feel crisp & heroic on his colossal body!)
    gs_hilt = upload_mesh(make_lathe([
        (0.038, -0.24), (0.026, -0.19), (0.022, -0.02), (0.030, 0.04),
    ], segs=7, color=pink_deep))
    gs_guard = upload_mesh(make_box(0.075, 0.060, 0.30, rose_gold))
    gs_blade = upload_mesh(make_lathe([
        (0.094, 0.04), (0.098, 0.34), (0.088, 0.76), (0.074, 1.12), (0.050, 1.34), (0.008, 1.48),
    ], segs=6, color=pink_steel, rx_scale=0.24, rz_scale=1.18, uv_u_repeat=2.0))
    gs_fuller = upload_mesh(make_box(0.028, 1.18, 0.044, pink_bright))

    # 5. Sakurai Cloud Bursts + Captain-Falcon F-Smash 4-Point Cross Glint Shimmer!
    cloud_puff = upload_mesh(make_octa_puff(0.28, cloud_pink))
    glint_ray = upload_mesh(make_lathe([
        (0.003, -0.36), (0.024, 0.0), (0.003, 0.36),
    ], segs=4, color=(1.00, 0.94, 1.00)))
    sparkle_star = upload_mesh(make_lathe([
        (0.004, -0.10), (0.034, -0.02), (0.034, 0.02), (0.004, 0.10),
    ], segs=4, color=sparkle_c))
    pink_ring_seg = upload_mesh(make_lathe([
        (0.034, 0.0), (0.040, -0.5), (0.034, -1.0),
    ], segs=6, color=sparkle_c))
    burrow_mound = upload_mesh(make_lathe([
        (0.68, 0.00), (0.56, 0.16), (0.34, 0.34), (0.08, 0.44),
    ], segs=9, color=mole_shade))
    hb_tendril = upload_mesh(make_lathe([
        (0.048, 0.0), (0.032, -0.25), (0.050, -0.50), (0.032, -0.75), (0.048, -1.0),
    ], segs=6, color=hb_flesh))

    return {
        "pelvis": pelvis, "torso_upper": torso_upper, "belly_circle": belly_circle, "mole_tail": mole_tail,
        "squint_eye_p2": squint_eye_p2, "slash_ribbon": slash_ribbon,
        "spore_mote_g": spore_mote_g, "spore_mote_p": spore_mote_p,
        "pustule_pink": pustule_pink, "pustule_red": pustule_red, "pustule_tip": pustule_tip,
        "puff_blood": puff_blood, "puff_green": puff_green, "puff_yellow": puff_yellow,
        "head": head, "cheek": cheek, "nose": nose, "nose_glint": nose_glint, "nose_glint2": nose_glint2,
        "tooth": tooth, "squint_eye": squint_eye, "brow_ridge": brow_ridge, "eye_glint_dot": eye_glint_dot,
        "whisker": whisker, "whisker_tip": whisker_tip,
        "upper_arm": upper_arm, "elbow": elbow, "forearm": forearm, "hand": hand, "claw": claw,
        "thigh": thigh, "knee": knee, "shin": shin, "foot": foot, "foot_pad": foot_pad,
        "gs_hilt": gs_hilt, "gs_guard": gs_guard, "gs_blade": gs_blade, "gs_fuller": gs_fuller,
        "cloud_puff": cloud_puff, "glint_ray": glint_ray, "sparkle_star": sparkle_star,
        "pink_ring_seg": pink_ring_seg, "burrow_mound": burrow_mound, "hb_tendril": hb_tendril,
    }


# ---------------------------------------------------------------------------
# Phase 2 Detection & VFX Helpers
# ---------------------------------------------------------------------------

def _is_phase2(actor: dict) -> bool:
    if actor is None:
        return False
    if actor.get("force_phase2", False):
        actor["phase2"] = True
        return True
    if actor.get("hp", 360) <= actor.get("max_hp", 360) * 0.58:
        actor["phase2"] = True
    return bool(actor.get("phase2", False))


def _draw_pink_ring(draw_fn, meshes: dict, center: np.ndarray, radius: float, emissive: float, alpha: float, rot_x: float = 0.0) -> None:
    if radius < 0.06 or alpha <= 0.02:
        return
    n_seg = 12
    rm = mat4_translate(float(center[0]), max(0.08, float(center[1])), float(center[2])) @ mat4_rot_x(rot_x)
    for si in range(n_seg):
        a0 = (si / float(n_seg)) * 2.0 * np.pi
        a1 = ((si + 1) / float(n_seg)) * 2.0 * np.pi
        p0 = (rm @ np.array([float(np.cos(a0)) * radius, 0.0, float(np.sin(a0)) * radius, 1.0], dtype=np.float32))[:3]
        p1 = (rm @ np.array([float(np.cos(a1)) * radius, 0.0, float(np.sin(a1)) * radius, 1.0], dtype=np.float32))[:3]
        draw_fn(meshes["pink_ring_seg"], make_limb_mat(p0, p1, 1.0), emissive=emissive, alpha=alpha)


def _draw_cloud_burst(draw_fn, meshes: dict, center: np.ndarray, prog: float, count: int, max_rad: float, t: float) -> None:
    """Sakurai-style dramatic billowing pastel-pink & white impact cloud burst!"""
    if prog <= 0.0 or prog >= 1.0:
        return
    ease = 1.0 - (1.0 - prog) ** 2.6
    alpha = max(0.0, (1.0 - prog) ** 1.2 * 0.85)
    for ci in range(count):
        ang = (ci / float(count)) * 2.0 * np.pi + 0.35
        r = 0.25 + ease * max_rad * (0.82 + 0.32 * (ci % 2))
        y = 0.16 + ease * (0.65 + 0.45 * (ci % 3)) - prog * prog * 0.35
        cp = np.array([float(center[0]) + float(np.cos(ang)) * r, max(0.14, float(center[1]) + y), float(center[2]) + float(np.sin(ang)) * r], dtype=np.float32)
        sc = (0.75 + ease * 1.15) * (1.0 - prog * 0.35)
        draw_fn(meshes["cloud_puff"], mat4_translate(float(cp[0]), float(cp[1]), float(cp[2])) @ mat4_rot_y(t * 4.0 + ci) @ mat4_scale(sc, sc * 0.85, sc), emissive=0.45, alpha=alpha)
        # Sparkling HDR diamond star motes shooting out of the cloud burst!
        sp = cp + np.array([float(np.cos(ang + 0.3)) * 0.35, 0.35 + 0.25 * float(np.sin(t * 22.0 + ci)), float(np.sin(ang + 0.3)) * 0.35], dtype=np.float32)
        draw_fn(meshes["sparkle_star"], mat4_translate(float(sp[0]), max(0.18, float(sp[1])), float(sp[2])) @ mat4_rot_y(t * 16.0 + ci) @ mat4_scale(1.18, 1.18, 1.18), emissive=2.45, alpha=min(0.98, alpha + 0.20))


def _mole_hash01(k: int, seed: int = 0) -> float:
    n = (k * 374761393 + seed * 668265263) ^ ((k * 1274126177) >> 13)
    n = (n * 1274126177) & 0xFFFFFFFF
    return (n & 0xFFFF) / 65535.0


def _mole_sh_glitch(t: float, slot_dur: float = 0.24, prob: float = 0.34, seed: int = 29) -> tuple:
    """Brief Silent Hill / PS1 snap-twitch + chromatic glitch trigger."""
    slot = int(t / slot_dur)
    u = (t / slot_dur) - slot
    if _mole_hash01(slot, seed) > prob:
        return 0.0, 0.0
    sign = 1.0 if _mole_hash01(slot, seed + 7) > 0.5 else -1.0
    # Crisp 2-3 frame snap pulse
    env = 1.0 if u < 0.28 else max(0.0, 1.0 - (u - 0.28) / 0.22)
    return sign * env, float(np.sin(t * 95.0)) * env


def _rogue_ham_u(t: float, idx: int, is_top: bool) -> float:
    """Deterministic async eruption timer (returns lu in [0, 1] when firing, else -1.0)."""
    seed_i = idx if is_top else (idx + 4)
    period = 4.4 + (seed_i * 0.53) % 2.1
    cyc = (t / period + seed_i * 0.27) % 1.0
    win = 0.165  # ~0.75s independent launch + snapback
    return (cyc / win) if cyc < win else -1.0


def _draw_falcon_glint(draw_fn, meshes: dict, pos: np.ndarray, scale: float, t: float, alpha: float = 0.95) -> None:
    """Cinema HDR Captain-Falcon 8-point prismatic lens-flare burst + glowing core & halo ring!"""
    if scale <= 0.05 or alpha <= 0.02:
        return
    px, py, pz = float(pos[0]), max(0.14, float(pos[1])), float(pos[2])
    gm = mat4_translate(px, py, pz) @ mat4_rot_y(t * 3.2) @ mat4_scale(scale, scale, scale)
    # Primary blinding HDR white-gold cross spikes
    draw_fn(meshes["glint_ray"], gm, emissive=2.85, alpha=alpha)
    draw_fn(meshes["glint_ray"], gm @ mat4_rot_z(float(np.pi * 0.5)), emissive=2.85, alpha=alpha)
    draw_fn(meshes["glint_ray"], gm @ mat4_rot_x(float(np.pi * 0.5)), emissive=2.55, alpha=alpha * 0.88)
    # Counter-rotating 45-deg prismatic secondary star spikes + bright HDR diamond core!
    gm2 = mat4_translate(px, py, pz) @ mat4_rot_y(-t * 4.6) @ mat4_rot_z(float(np.pi * 0.25)) @ mat4_scale(scale * 0.68, scale * 0.68, scale * 0.68)
    draw_fn(meshes["glint_ray"], gm2, emissive=2.40, alpha=alpha * 0.82)
    draw_fn(meshes["glint_ray"], gm2 @ mat4_rot_z(float(np.pi * 0.5)), emissive=2.40, alpha=alpha * 0.82)
    draw_fn(meshes["sparkle_star"], mat4_translate(px, py, pz) @ mat4_rot_y(t * 12.0) @ mat4_scale(scale * 0.95, scale * 0.95, scale * 0.95), emissive=3.10, alpha=alpha)
    if scale > 0.65:
        _draw_pink_ring(draw_fn, meshes, pos, 0.28 + scale * 0.42, emissive=2.35, alpha=alpha * 0.62, rot_x=float(np.pi * 0.5))


def _draw_pustule_burst(draw_fn, meshes: dict, center: np.ndarray, prog: float, t: float) -> None:
    """Erupting puffs of crimson blood, pastel green, and pastel yellow bursting out of Mr. Mole's pustules!"""
    if prog <= 0.0 or prog >= 1.0:
        return
    ease = 1.0 - (1.0 - prog) ** 2.2
    alpha = max(0.0, (1.0 - prog) ** 1.1 * 0.90)
    puff_keys = ("puff_blood", "puff_green", "puff_yellow")
    for pi in range(9):
        ang = (pi / 9.0) * 2.0 * np.pi + 0.25 * pi
        r = 0.14 + ease * (0.85 + 0.45 * (pi % 3))
        dy = (0.35 - 0.55 * prog) * (0.4 + 0.3 * (pi % 2)) + 0.22 * float(np.sin(pi * 1.7))
        pp = np.array([
            float(center[0]) + float(np.cos(ang)) * r,
            max(0.12, float(center[1]) + dy),
            float(center[2]) + float(np.sin(ang)) * r,
        ], dtype=np.float32)
        sc = (0.65 + ease * 0.95) * (1.0 - prog * 0.30)
        draw_fn(meshes[puff_keys[pi % 3]], mat4_translate(float(pp[0]), float(pp[1]), float(pp[2])) @ mat4_rot_y(t * 6.0 + pi) @ mat4_scale(sc, sc, sc), emissive=0.55, alpha=alpha)


def _draw_ham_bear_top(draw_fn, meshes: dict, mat: np.ndarray, emissive: float, t: float, chomp: float = 0.0) -> None:
    """Draws the REAL Ham-Bear upper torso + roaring severed head & arms from ham_bear_meshes!"""
    hb = meshes.get("hb_real")
    if hb is None:
        return
    # Shift down so torso_upper (y=0.62..0.96) is centered cleanly at the attachment origin!
    tm = mat @ mat4_scale(0.85, 0.85, 0.85) @ mat4_translate(0.0, -0.78, 0.0)
    draw_fn(hb["torso_upper"], tm, emissive=emissive)
    draw_fn(hb["chest_gore_rim"], tm, emissive=emissive + 0.18)
    draw_fn(hb["rib_back"], tm, emissive=emissive + 0.08)
    hm = tm @ mat4_translate(0.0, 0.96, 0.02) @ mat4_rot_x(0.10 + chomp * 0.26)
    draw_fn(hb["head_cranium"], hm, emissive=emissive)
    draw_fn(hb["snout_hole_void"], hm @ mat4_translate(0.0, 0.08, 0.14), emissive=emissive)
    draw_fn(hb["snout_gore_rim"], hm @ mat4_translate(0.0, 0.08, 0.14), emissive=emissive + 0.18)
    for sx in (-1.0, 1.0):
        draw_fn(hb["ear_outer"], hm @ mat4_translate(sx * 0.14, 0.24, -0.02), emissive=emissive)
        draw_fn(hb["ear_inner"], hm @ mat4_translate(sx * 0.14, 0.24, 0.01), emissive=emissive + 0.08)
        draw_fn(hb["eye_white"], hm @ mat4_translate(sx * 0.072, 0.16, 0.145), emissive=emissive + 0.25)
        draw_fn(hb["eye_ring"], hm @ mat4_translate(sx * 0.072, 0.16, 0.168), emissive=emissive + 0.95)
        draw_fn(hb["eye_dot"], hm @ mat4_translate(sx * 0.072, 0.16, 0.182), emissive=emissive)
        arm_sw = -0.35 + float(np.sin(t * 14.0 + sx)) * 0.35 - chomp * 0.85
        am = tm @ mat4_translate(sx * 0.24, 0.86, 0.02) @ mat4_rot_x(arm_sw) @ mat4_rot_z(-sx * 0.38)
        draw_fn(hb["upper_arm"], am, emissive=emissive)
        fm = am @ mat4_translate(0.0, -0.34, 0.0) @ mat4_rot_x(-0.45 - chomp * 0.45)
        draw_fn(hb["forearm"], fm, emissive=emissive)
        draw_fn(hb["hand"], fm @ mat4_translate(0.0, -0.32, 0.0), emissive=emissive)


def _draw_ham_bear_bottom(draw_fn, meshes: dict, mat: np.ndarray, emissive: float, t: float, kick: float = 0.0) -> None:
    """Draws the REAL Ham-Bear severed pelvis + furiously kicking bear legs & paws from ham_bear_meshes!"""
    hb = meshes.get("hb_real")
    if hb is None:
        return
    bm = mat @ mat4_scale(0.85, 0.85, 0.85) @ mat4_translate(0.0, -0.14, 0.0)
    draw_fn(hb["torso_lower"], bm, emissive=emissive)
    draw_fn(hb["pelvis_gore_rim"], bm, emissive=emissive + 0.18)
    draw_fn(hb["tail_puff"], bm @ mat4_translate(0.0, 0.06, -0.19), emissive=emissive)
    for sx, ph in ((-1.0, 0.0), (1.0, 3.14)):
        k_ang = float(np.sin(t * (22.0 if kick > 0.1 else 9.0) + ph)) * (0.65 if kick > 0.1 else 0.30) - kick * 1.15
        lm = bm @ mat4_translate(sx * 0.12, 0.02, 0.02) @ mat4_rot_x(k_ang)
        draw_fn(hb["thigh"], lm, emissive=emissive)
        sm = lm @ mat4_translate(0.0, -0.36, 0.0) @ mat4_rot_x(0.25 if kick > 0.1 else 0.45)
        draw_fn(hb["shin"], sm, emissive=emissive)
        draw_fn(hb["foot_paw"], sm @ mat4_translate(0.0, -0.36, 0.04), emissive=emissive)


# ---------------------------------------------------------------------------
# Boss Pose Evaluator (Falcon/Ganondorf Bravado x Marth/Radahn Speed!)
# ---------------------------------------------------------------------------

def eval_mr_mole_pose(state: str, u: float, wph: float, t: float) -> tuple:
    """Returns (Pose, py_off, step_d, hit_bone) for Mr. Mole."""
    pose = Pose()
    py_off = 0.56
    step_d = 0.0
    hit_bone = None

    if state == "STRUT_WALK":
        # Loose, bouncy, heavy-shouldered Donkey Kong (Melee) bobbing walk!
        # Arms swing wide & loose OUT at his sides with blades hovering cleanly above the ground!
        s = float(np.sin(wph * 0.92))
        b = abs(float(np.sin(wph * 0.92)))
        py_off = 0.50 + b * 0.085
        pose.foot_lunge = True
        pose.torso_lean = 0.14 + b * 0.06
        pose.torso_twist = s * 0.20
        pose.rag_roll = s * 0.12
        pose.head_yaw = -pose.torso_twist * 0.55
        pose.head_pitch = -0.10
        pose.leg_l_ang, pose.leg_r_ang = -s * 0.38, s * 0.38
        pose.knee_l_ang, pose.knee_r_ang = 0.24 + max(0.0, -s * 0.38), 0.24 + max(0.0, s * 0.38)
        # Wide, loose outward arms (yaw +R / -L = OUTWARD!) angled slightly forward so blades never touch the dirt!
        pose.arm_r = ArmPose(mode="fk", swing=0.26 + s * 0.24, yaw=0.28, roll=0.48, elbow=0.44)
        pose.arm_l = ArmPose(mode="fk", swing=0.26 - s * 0.24, yaw=-0.28, roll=-0.48, elbow=0.44)
        return pose, py_off, step_d, hit_bone

    if state == "SCISSOR_CLAP":
        # Radahn dual-greatsword shear clap: deep chest-puff windup -> blades snap ALL THE WAY across centerline (no dead-zone!) -> recoil!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.28, -0.38, 0.0), (0.40, 0.88, 6.0), (0.50, 0.98, 0.0), (0.62, 0.84, 0.0), (1.00, 0.70, 0.0)])
        py_off = heval(u, [(0.00, 0.56, 0.0), (0.28, 0.42, 0.0), (0.40, 0.36, -4.0), (0.52, 0.50, 0.0), (0.64, 0.46, 0.0), (1.00, 0.56, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.04, 0.0), (0.28, -0.36, 0.0), (0.40, 0.52, 6.0), (0.52, 0.28, 0.0), (0.64, 0.36, 0.0), (1.00, 0.04, 0.0)])
        pose.rag_roll = heval(u, [(0.00, 0.0, 0.0), (0.28, -0.10, 0.0), (0.40, 0.14, 0.0), (0.54, -0.06, 0.0), (1.00, 0.0, 0.0)])
        pose.leg_l_ang = heval(u, [(0.00, -0.10, 0.0), (0.28, 0.28, 0.0), (0.40, -0.58, 0.0), (0.60, -0.46, 0.0), (1.00, -0.10, 0.0)])
        pose.leg_r_ang = heval(u, [(0.00, 0.10, 0.0), (0.28, -0.35, 0.0), (0.40, 0.56, 0.0), (0.60, 0.44, 0.0), (1.00, 0.10, 0.0)])
        pose.knee_l_ang = heval(u, [(0.00, 0.22, 0.0), (0.28, 0.52, 0.0), (0.40, 0.62, 0.0), (0.54, 0.42, 0.0), (1.00, 0.22, 0.0)])
        pose.knee_r_ang = heval(u, [(0.00, 0.22, 0.0), (0.28, 0.46, 0.0), (0.40, 0.52, 0.0), (0.54, 0.36, 0.0), (1.00, 0.22, 0.0)])
        # Outward (+1.48) -> deep centerline-overlapping snap (-0.58) -> elastic recoil (-0.24 -> -0.34)!
        yw = heval(u, [(0.00, 0.28, 0.0), (0.28, 1.48, 0.0), (0.40, -0.58, -15.0), (0.50, -0.24, 0.0), (0.62, -0.34, 0.0), (1.00, 0.28, 0.0)])
        sw = heval(u, [(0.00, 0.26, 0.0), (0.28, -0.42, 0.0), (0.40, -0.34, 0.0), (0.52, -0.22, 0.0), (1.00, 0.26, 0.0)])
        el = heval(u, [(0.00, 0.44, 0.0), (0.28, 0.14, 0.0), (0.40, 0.14, 0.0), (0.52, 0.34, 0.0), (1.00, 0.44, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw, yaw=yw, roll=0.18, elbow=el)
        pose.arm_l = ArmPose(mode="fk", swing=sw, yaw=-yw, roll=-0.18, elbow=el)
        if 0.36 <= u <= 0.58:
            hit_bone = "dual_swords"
        return pose, py_off, step_d, hit_bone

    if state == "PAIRED_FLURRY":
        # 100% Single-Arm Polyrhythmic 4-Hit Ballet (ZERO symmetric railroading!):
        #   Hit 1 (0.12-0.28): Wide RIGHT horizontal cleave across centerline
        #   Hit 2 (0.30-0.46): Syncopated LEFT horizontal cleave across centerline
        #   Hit 3 (0.50-0.66): Leaping RIGHT overhead guillotine chop straight down centerline
        #   Hit 4 (0.68-0.86): Delayed syncopated LEFT crushing slam catching early rolls!
        pose.foot_lunge = True
        step_d = heval(u, [
            (0.00, 0.00, 0.0), (0.12, -0.20, 0.0), (0.24, 0.48, 4.0), (0.30, 0.42, 0.0),
            (0.42, 0.92, 4.0), (0.48, 0.86, 0.0), (0.62, 1.38, 4.5),
            (0.70, 1.32, 0.0), (0.80, 1.82, 5.0), (0.88, 1.72, 0.0), (1.00, 1.50, 0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.56, 0.0), (0.12, 0.42, 0.0), (0.22, 0.38, 0.0), (0.30, 0.50, 0.0),
            (0.42, 0.37, 0.0), (0.52, 0.82, 4.0), (0.62, 0.36, -10.0),
            (0.70, 0.72, 4.0), (0.80, 0.34, -12.0), (0.88, 0.48, 0.0), (1.00, 0.56, 0.0),
        ])
        pose.torso_twist = heval(u, [
            (0.00, 0.0, 0.0), (0.12, -0.96, 0.0), (0.22, 0.94, 12.0), (0.29, 0.68, 0.0),
            (0.34, 0.98, 0.0), (0.43, -0.96, -12.0), (0.52, -0.58, 0.0),
            (0.62, 0.68, 8.0), (0.72, 0.58, 0.0), (0.80, -0.68, -8.0), (1.00, 0.0, 0.0),
        ])
        pose.torso_lean = heval(u, [
            (0.00, 0.04, 0.0), (0.12, 0.12, 0.0), (0.22, 0.40, 0.0), (0.30, 0.16, 0.0),
            (0.43, 0.42, 0.0), (0.52, -0.34, 0.0), (0.62, 0.54, 8.0),
            (0.72, -0.30, 0.0), (0.80, 0.62, 10.0), (0.88, 0.38, 0.0), (1.00, 0.04, 0.0),
        ])
        pose.rag_roll = heval(u, [
            (0.00, 0.0, 0.0), (0.12, -0.24, 0.0), (0.22, 0.28, 0.0), (0.34, 0.26, 0.0),
            (0.43, -0.28, 0.0), (0.62, 0.26, 0.0), (0.80, -0.26, 0.0), (1.00, 0.0, 0.0),
        ])
        pose.head_yaw = -pose.torso_twist * 0.65
        pose.leg_l_ang = heval(u, [
            (0.00, -0.10, 0.0), (0.12, -0.42, 0.0), (0.22, 0.56, 0.0),
            (0.43, -0.54, 0.0), (0.62, 0.52, 0.0), (0.80, -0.58, 0.0), (1.00, -0.10, 0.0),
        ])
        pose.leg_r_ang = heval(u, [
            (0.00, 0.10, 0.0), (0.12, 0.44, 0.0), (0.22, -0.52, 0.0),
            (0.43, 0.58, 0.0), (0.62, -0.50, 0.0), (0.80, 0.56, 0.0), (1.00, 0.10, 0.0),
        ])
        pose.knee_l_ang = heval(u, [(0.00, 0.22, 0.0), (0.22, 0.58, 0.0), (0.43, 0.48, 0.0), (0.62, 0.64, 0.0), (0.80, 0.68, 0.0), (1.00, 0.22, 0.0)])
        pose.knee_r_ang = heval(u, [(0.00, 0.22, 0.0), (0.22, 0.48, 0.0), (0.43, 0.60, 0.0), (0.62, 0.60, 0.0), (0.80, 0.62, 0.0), (1.00, 0.22, 0.0)])
        # Staggered single-arm choreography: Right chops on Hit 3 while Left coils high, then Left slams on Hit 4!
        sw_r = heval(u, [
            (0.00, 0.26, 0.0), (0.12, -0.48, 0.0), (0.22, -0.36, 0.0), (0.29, -0.44, 0.0),
            (0.40, 0.30, 0.0), (0.52, -2.02, 0.0), (0.62, -0.20, 12.0), (0.72, 0.24, 0.0), (1.00, 0.26, 0.0),
        ])
        sw_l = heval(u, [
            (0.00, 0.26, 0.0), (0.22, 0.30, 0.0), (0.34, -0.48, 0.0),
            (0.43, -0.36, 0.0), (0.58, -1.65, 0.0), (0.70, -2.08, 0.0),
            (0.80, -0.20, 12.0), (0.88, -0.34, 0.0), (1.00, 0.26, 0.0),
        ])
        yw_r = heval(u, [
            (0.00, 0.28, 0.0), (0.12, 1.35, 0.0), (0.22, -0.76, -12.0), (0.29, -0.42, 0.0),
            (0.40, 0.78, 0.0), (0.52, 0.35, 0.0), (0.62, -0.18, 0.0), (0.78, 0.62, 0.0), (1.00, 0.28, 0.0),
        ])
        yw_l = heval(u, [
            (0.00, -0.28, 0.0), (0.22, -0.78, 0.0), (0.34, -1.35, 0.0),
            (0.43, 0.76, 12.0), (0.58, -0.55, 0.0), (0.70, -0.35, 0.0),
            (0.80, 0.18, 0.0), (1.00, -0.28, 0.0),
        ])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=yw_r, roll=0.18, elbow=0.14)
        pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=yw_l, roll=-0.18, elbow=0.14)
        if (0.16 <= u <= 0.29) or (0.54 <= u <= 0.68):
            hit_bone = "sword_r"
        elif (0.34 <= u <= 0.48) or (0.72 <= u <= 0.86):
            hit_bone = "sword_l"
        return pose, py_off, step_d, hit_bone

    if state == "SPARKLE_DRAG":
        # Staggered Twin Rising Stabs (replaces railroaded double-drag!):
        #   Beat 1 (0.24-0.48): Scrapes RIGHT blade low -> drives upward centerline stab!
        #   Beat 2 (0.48-0.74): Twists hips across -> leaps into soaring LEFT follow-up rising stab!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.20, -0.25, 0.0), (0.42, 0.95, 5.2), (0.50, 0.88, 0.0), (0.64, 1.65, 5.5), (0.78, 1.52, 0.0), (1.00, 1.35, 0.0)])
        py_off = heval(u, [(0.00, 0.56, 0.0), (0.24, 0.36, 0.0), (0.42, 0.68, 4.0), (0.50, 0.42, 0.0), (0.64, 1.02, 7.0), (0.78, 0.40, -6.0), (1.00, 0.56, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.04, 0.0), (0.24, 0.48, 0.0), (0.42, -0.24, 0.0), (0.50, 0.32, 0.0), (0.64, -0.44, -8.0), (0.78, 0.22, 0.0), (1.00, 0.04, 0.0)])
        pose.torso_twist = heval(u, [(0.00, 0.0, 0.0), (0.24, -0.68, 0.0), (0.42, 0.74, 8.0), (0.50, 0.65, 0.0), (0.64, -0.82, -10.0), (1.00, 0.0, 0.0)])
        pose.rag_roll = heval(u, [(0.00, 0.0, 0.0), (0.24, -0.20, 0.0), (0.42, 0.24, 0.0), (0.64, -0.28, 0.0), (1.00, 0.0, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.65
        pose.leg_l_ang = heval(u, [(0.00, -0.10, 0.0), (0.24, -0.46, 0.0), (0.42, 0.52, 0.0), (0.64, -0.52, 0.0), (1.00, -0.10, 0.0)])
        pose.leg_r_ang = heval(u, [(0.00, 0.10, 0.0), (0.24, 0.46, 0.0), (0.42, -0.48, 0.0), (0.64, 0.54, 0.0), (1.00, 0.10, 0.0)])
        pose.knee_l_ang = heval(u, [(0.00, 0.22, 0.0), (0.24, 0.62, 0.0), (0.42, 0.46, 0.0), (0.64, 0.68, 0.0), (1.00, 0.22, 0.0)])
        pose.knee_r_ang = heval(u, [(0.00, 0.22, 0.0), (0.24, 0.56, 0.0), (0.42, 0.54, 0.0), (0.64, 0.62, 0.0), (1.00, 0.22, 0.0)])
        # Staggered rising stabs crossing centerline (-0.22 R / +0.22 L)!
        sw_r = heval(u, [(0.00, 0.26, 0.0), (0.24, 0.06, 0.0), (0.42, -1.78, -14.0), (0.56, -0.45, 0.0), (0.72, 0.22, 0.0), (1.00, 0.26, 0.0)])
        sw_l = heval(u, [(0.00, 0.26, 0.0), (0.42, 0.24, 0.0), (0.50, 0.06, 0.0), (0.64, -1.96, -15.0), (0.78, -1.52, 0.0), (1.00, 0.26, 0.0)])
        yw_r = heval(u, [(0.00, 0.28, 0.0), (0.24, 0.55, 0.0), (0.42, -0.22, 0.0), (0.64, 0.68, 0.0), (1.00, 0.28, 0.0)])
        yw_l = heval(u, [(0.00, -0.28, 0.0), (0.42, -0.68, 0.0), (0.50, -0.55, 0.0), (0.64, 0.22, 0.0), (1.00, -0.28, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=yw_r, roll=0.22, elbow=0.14)
        pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=yw_l, roll=-0.22, elbow=0.14)
        if 0.28 <= u <= 0.50:
            hit_bone = "sword_r"
        elif 0.52 <= u <= 0.74:
            hit_bone = "sword_l"
        return pose, py_off, step_d, hit_bone

    if state == "BURROW_UPPERCUT":
        # Surreal Monty Mole Burrow: tucks arms & swords tight to chest like a streamlined diver -> slips cleanly underground -> erupts spinning!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.22, 0.18, 0.0), (0.54, 1.85, 5.5), (0.74, 2.05, 0.0), (1.00, 1.85, 0.0)])
        py_off = heval(u, [
            (0.00, 0.56, 0.0), (0.12, 0.72, 0.0), (0.24, -1.65, -14.0),
            (0.52, -1.65, 0.0), (0.64, 1.62, 16.0), (0.78, 0.46, 0.0), (1.00, 0.56, 0.0),
        ])
        pose.pelvis_pitch = heval(u, [(0.00, 0.0, 0.0), (0.14, 1.48, 0.0), (0.24, 1.55, 0.0), (0.30, 0.0, 0.0), (1.00, 0.0, 0.0)])
        pose.spin_yaw = heval(u, [(0.00, 0.0, 0.0), (0.52, 0.0, 0.0), (0.76, 12.56, 0.0), (1.00, 12.56, 0.0)])
        # Tight dive tuck (0.00->0.26: elbows bent & pinned to chest/ribs) -> explosive asymmetric eruption at 0.54!
        sw_r = heval(u, [(0.00, 0.26, 0.0), (0.12, 0.62, 0.0), (0.26, 0.68, 0.0), (0.52, 0.50, 0.0), (0.58, -2.18, 0.0), (0.76, -1.95, 0.0), (1.00, 0.26, 0.0)])
        sw_l = heval(u, [(0.00, 0.26, 0.0), (0.12, 0.62, 0.0), (0.26, 0.68, 0.0), (0.52, 0.50, 0.0), (0.58, -0.38, 0.0), (0.76, -0.32, 0.0), (1.00, 0.26, 0.0)])
        yw_r = heval(u, [(0.00, 0.28, 0.0), (0.12, 0.06, 0.0), (0.26, 0.06, 0.0), (0.54, 0.14, 0.0), (1.00, 0.28, 0.0)])
        yw_l = heval(u, [(0.00, -0.28, 0.0), (0.12, -0.06, 0.0), (0.26, -0.06, 0.0), (0.54, -1.18, 0.0), (0.78, -1.10, 0.0), (1.00, -0.28, 0.0)])
        el_b = heval(u, [(0.00, 0.44, 0.0), (0.12, 1.38, 0.0), (0.26, 1.42, 0.0), (0.54, 0.10, 0.0), (1.00, 0.44, 0.0)])
        rl_b = heval(u, [(0.00, 0.48, 0.0), (0.12, 0.06, 0.0), (0.26, 0.06, 0.0), (0.54, 0.28, 0.0), (1.00, 0.48, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=yw_r, roll=rl_b, elbow=el_b)
        pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=yw_l, roll=-rl_b, elbow=el_b)
        if 0.56 <= u <= 0.76:
            hit_bone = "burrow_erupt"
        return pose, py_off, step_d, hit_bone

    if state == "FLEX_SHOCKWAVE":
        # Smug Double-Bicep Bodybuilder Flex (^ ^) + sassy "Hmph!" -> blinding pastel-pink sparkle shockwave!
        pose.foot_lunge = True
        chg = float(np.sin(t * 78.0)) * (1.0 if 0.22 <= u <= 0.42 else 0.0)
        py_off = heval(u, [(0.00, 0.56, 0.0), (0.36, 0.46, 0.0), (0.46, 0.64, 0.0), (1.00, 0.56, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.04, 0.0), (0.36, 0.20, 0.0), (0.46, -0.26, 0.0), (0.72, -0.22, 0.0), (1.00, 0.04, 0.0)]) + 0.03 * chg
        pose.leg_l_ang, pose.leg_r_ang = -0.24, 0.24
        pose.knee_l_ang, pose.knee_r_ang = 0.28, 0.28
        # Classic double-bicep pose with arms flared OUTWARD (+1.28 / -1.28) so swords point proudly outward!
        sw = heval(u, [(0.00, 0.26, 0.0), (0.36, 0.05, 0.0), (0.46, -0.82, 0.0), (0.74, -0.78, 0.0), (1.00, 0.26, 0.0)])
        yw = heval(u, [(0.00, 0.28, 0.0), (0.46, 1.28, 0.0), (0.74, 1.28, 0.0), (1.00, 0.28, 0.0)])
        el = heval(u, [(0.00, 0.44, 0.0), (0.46, 1.72, 0.0), (0.74, 1.72, 0.0), (1.00, 0.44, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw, yaw=yw, roll=0.38, elbow=el)
        pose.arm_l = ArmPose(mode="fk", swing=sw, yaw=-yw, roll=-0.38, elbow=el)
        if 0.42 <= u <= 0.68:
            hit_bone = "flex"
        return pose, py_off, step_d, hit_bone

    if state == "HAM_BITE_LASH":
        # Phase 2: 4 erratic Ham-Bear TOPS explode off Mr. Mole at staggered times (0.16, 0.30, 0.44, 0.58)!
        # Each eruption violently jerks & recoils Mr. Mole's torso, then yanks him forward as the tendril snaps back!
        pose.foot_lunge = True
        _jolt_ts = ((0.16, 1.0), (0.30, -1.0), (0.44, 1.0), (0.58, -1.0))
        j_twist, j_roll, j_lean, j_py, j_step = 0.0, 0.0, 0.0, 0.0, 0.0
        for jt, js in _jolt_ts:
            dt_j = u - jt
            if 0.0 <= dt_j <= 0.24:
                # Sharp recoil back on launch (0.00->0.07) -> elastic yank forward on extension/snapback (0.08->0.22)!
                burst_recoil = float(np.exp(-((dt_j - 0.03) / 0.032) ** 2))
                yank_pull = float(np.exp(-((dt_j - 0.13) / 0.055) ** 2))
                j_twist += js * (-0.52 * burst_recoil + 0.46 * yank_pull)
                j_roll += js * (-0.28 * burst_recoil + 0.24 * yank_pull)
                j_lean += (-0.36 * burst_recoil + 0.44 * yank_pull)
                j_py += (-0.11 * burst_recoil + 0.08 * yank_pull)
                j_step += (-0.18 * burst_recoil + 0.32 * yank_pull)
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.68, 0.72, 0.0), (1.00, 0.50, 0.0)]) + j_step
        py_off = 0.52 + j_py
        pose.torso_lean = 0.12 + j_lean
        pose.torso_twist = j_twist
        pose.rag_roll = j_roll
        pose.head_yaw = -j_twist * 0.55
        pose.leg_l_ang = -0.34 + j_roll * 0.8
        pose.leg_r_ang = 0.36 - j_roll * 0.8
        pose.knee_l_ang = 0.44 + max(0.0, -j_py * 2.5)
        pose.knee_r_ang = 0.42 + max(0.0, -j_py * 2.5)
        pose.arm_r = ArmPose(mode="fk", swing=0.22 - j_lean * 0.45, yaw=0.78 + abs(j_roll) * 0.4, roll=0.48, elbow=0.42)
        pose.arm_l = ArmPose(mode="fk", swing=0.22 - j_lean * 0.45, yaw=-0.78 - abs(j_roll) * 0.4, roll=-0.48, elbow=0.42)
        if 0.18 <= u <= 0.80:
            hit_bone = "ham_lash"
        return pose, py_off, step_d, hit_bone

    if state == "HAM_KICK_VOLLEY":
        # Phase 2: 4 erratic Ham-Bear BOTTOMS explode off his hips/flanks at staggered times (0.16, 0.30, 0.44, 0.58)
        # delivering stretch kicks while jolting & yanking Mr. Mole's flexing body with every eruption!
        pose.foot_lunge = True
        _jolt_ts = ((0.16, -1.0), (0.30, 1.0), (0.44, -1.0), (0.58, 1.0))
        j_twist, j_roll, j_lean, j_py, j_step = 0.0, 0.0, 0.0, 0.0, 0.0
        for jt, js in _jolt_ts:
            dt_j = u - jt
            if 0.0 <= dt_j <= 0.24:
                burst_recoil = float(np.exp(-((dt_j - 0.03) / 0.032) ** 2))
                yank_pull = float(np.exp(-((dt_j - 0.13) / 0.055) ** 2))
                j_twist += js * (-0.48 * burst_recoil + 0.42 * yank_pull)
                j_roll += js * (-0.30 * burst_recoil + 0.26 * yank_pull)
                j_lean += (-0.32 * burst_recoil + 0.42 * yank_pull)
                j_py += (-0.12 * burst_recoil + 0.10 * yank_pull)
                j_step += (-0.16 * burst_recoil + 0.34 * yank_pull)
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.72, 0.78, 0.0), (1.00, 0.55, 0.0)]) + j_step
        py_off = 0.54 + j_py
        pose.torso_lean = -0.14 + j_lean
        pose.torso_twist = j_twist
        pose.rag_roll = j_roll
        pose.head_yaw = -j_twist * 0.55
        pose.leg_l_ang = -0.28 + j_roll * 0.85
        pose.leg_r_ang = 0.28 - j_roll * 0.85
        pose.knee_l_ang = 0.36 + max(0.0, -j_py * 2.5)
        pose.knee_r_ang = 0.36 + max(0.0, -j_py * 2.5)
        pose.arm_r = ArmPose(mode="fk", swing=-0.76 - j_lean * 0.35, yaw=1.22, roll=0.38, elbow=1.68)
        pose.arm_l = ArmPose(mode="fk", swing=-0.76 - j_lean * 0.35, yaw=-1.22, roll=-0.38, elbow=1.68)
        if 0.18 <= u <= 0.82:
            hit_bone = "ham_lash"
        return pose, py_off, step_d, hit_bone

    # FLINCH
    pose.foot_lunge = True
    step_d = heval(u, [(0.00, 0.0, 0.0), (0.28, -0.40, 0.0), (1.00, -0.30, 0.0)])
    pose.torso_lean = heval(u, [(0.00, 0.04, 0.0), (0.26, -0.32, 0.0), (1.00, 0.04, 0.0)])
    pose.arm_r = ArmPose(mode="fk", swing=0.25, yaw=-0.45, roll=0.35, elbow=0.65)
    pose.arm_l = ArmPose(mode="fk", swing=0.25, yaw=0.45, roll=-0.35, elbow=0.65)
    return pose, py_off, step_d, hit_bone


# ---------------------------------------------------------------------------
# Boss Renderer (Muscular Monty Mole + Pastel-Pink Fishnet + Dual Greatswords
# + Sakurai Cloud Bursts + Phase 2 SpringChain Ham-Bear Tops & Bottoms!)
# ---------------------------------------------------------------------------

def _ensure_mole_springs(actor: dict, p_root: np.ndarray, u_torso: np.ndarray) -> dict:
    if actor is None:
        return {}
    sp = actor.get("_mole_springs")
    if sp is None:
        sp = {
            f"hb_top_{i}": SpringChain(3, 0.19 + 0.03 * (i % 2), gravity=-7.2 - 0.5 * i, drag=0.84)
            for i in range(4)
        }
        for i in range(4):
            sp[f"hb_bot_{i}"] = SpringChain(3, 0.20 + 0.03 * (i % 2), gravity=-7.8 - 0.4 * i, drag=0.84)
        actor["_mole_springs"] = sp
    return sp


def draw_mr_mole(draw_fn, joints: dict, meshes: dict, pose: Pose, emissive: float = 0.0, t: float = 0.0, actor: dict = None) -> None:
    p_root = joints["pelvis"]
    u_torso = joints["torso"]
    h_root = joints["head"]
    hr = joints["hand_r"]
    hl = joints["hand_l"]
    st = actor.get("state", "STRUT_WALK") if actor is not None else "STRUT_WALK"
    u_st = float(actor.get("u", 0.0)) if actor is not None else 0.0
    phase2 = _is_phase2(actor)

    right_w = p_root[:3, 0]
    up_w = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    _fc = np.cross(right_w, up_w)
    _fn = float(np.linalg.norm(_fc))
    fwd_w = (_fc / _fn).astype(np.float32) if _fn > 1e-4 else p_root[:3, 2]
    _gnd_y = min(float(joints["foot_l"][1, 3]), float(joints["foot_r"][1, 3])) - 0.03 if ("foot_l" in joints and "foot_r" in joints) else 0.0
    gnd_ctr = np.array([float(p_root[0, 3]), _gnd_y, float(p_root[2, 3])], dtype=np.float32)

    # Burrow Mound VFX when underground during BURROW_UPPERCUT (truly hides body & swords underground!)
    if st == "BURROW_UPPERCUT" and 0.18 <= u_st <= 0.60:
        m_sc = 1.15 + 0.22 * float(np.sin(t * 28.0))
        draw_fn(meshes["burrow_mound"], mat4_translate(float(gnd_ctr[0]), _gnd_y - 0.02, float(gnd_ctr[2])) @ mat4_scale(m_sc, m_sc, m_sc), emissive=emissive + 0.08)
        for bi in range(4):
            ba = t * 14.0 + bi * 1.57
            bp = gnd_ctr + np.array([float(np.cos(ba)) * 0.68, 0.20 + 0.20 * abs(float(np.sin(t * 22.0 + bi))), float(np.sin(ba)) * 0.68], dtype=np.float32)
            draw_fn(meshes["sparkle_star"], mat4_translate(float(bp[0]), float(bp[1]), float(bp[2])) @ mat4_rot_y(t * 18.0), emissive=1.55, alpha=0.88)
        if 0.24 <= u_st <= 0.53:
            # Completely submerged underground beneath the rumbling dirt mound!
            return

    # Additive disruptive recoil jolt when independent Phase 2 Ham-Bears explode off him mid-move!
    rogue_twist, rogue_roll, rogue_lean = 0.0, 0.0, 0.0
    _allow_rogue = phase2 and (st not in ("HAM_BITE_LASH", "HAM_KICK_VOLLEY", "BURROW_UPPERCUT"))
    if _allow_rogue:
        for _ri in range(4):
            for _is_t, _sgn in ((True, 1.0 if _ri % 2 == 0 else -1.0), (False, -1.0 if _ri % 2 == 0 else 1.0)):
                _rlu = _rogue_ham_u(t, _ri, _is_t)
                if _rlu >= 0.0:
                    _rec = float(np.exp(-((_rlu - 0.14) / 0.12) ** 2))
                    _ynk = float(np.exp(-((_rlu - 0.62) / 0.18) ** 2))
                    rogue_twist += _sgn * (-0.28 * _rec + 0.24 * _ynk)
                    rogue_roll += _sgn * (-0.16 * _rec + 0.14 * _ynk)
                    rogue_lean += (-0.22 * _rec + 0.26 * _ynk)
    if abs(rogue_twist) + abs(rogue_roll) + abs(rogue_lean) > 0.01:
        _jolt_m = mat4_rot_y(rogue_twist) @ mat4_rot_z(rogue_roll) @ mat4_rot_x(rogue_lean)
        u_torso = u_torso @ _jolt_m
        h_root = h_root @ _jolt_m

    # 1. Smooth Muscular Monty Mole Body w/ Undulating Peristaltic Flesh-Waves + Silent Hill Glitch Ghosts!
    wave_amp = 1.38 if phase2 else 1.0
    # Peristaltic crawling bulge waves traveling vertically up his pelvis & torso!
    pel_sx = 1.0 + 0.085 * wave_amp * float(np.sin(t * 6.8))
    pel_sz = 1.0 + 0.095 * wave_amp * float(np.cos(t * 5.6 + 0.7))
    tor_sx = 1.0 + 0.105 * wave_amp * float(np.sin(t * 6.8 - 1.3))
    tor_sz = 1.0 + 0.115 * wave_amp * float(np.cos(t * 5.6 - 0.9))
    tor_sy = 1.0 + 0.045 * wave_amp * float(np.sin(t * 8.2))
    # Traveling vertical fever-pulse wave (y_band sweeping 0.0 -> 1.2)
    fever_y = (t * (1.15 if phase2 else 0.75)) % 1.45 - 0.10
    fever_em = 0.14 * wave_amp * (0.5 + 0.5 * float(np.sin(t * 9.5)))
    _vtex = meshes.get("velvet_tex")
    draw_fn(meshes["pelvis"], p_root @ mat4_scale(pel_sx, 1.0, pel_sz), tex=_vtex, emissive=emissive + fever_em, fur="mole")
    draw_fn(meshes["torso_upper"], u_torso @ mat4_scale(tor_sx, tor_sy, tor_sz), tex=_vtex, emissive=emissive + fever_em, fur="mole")
    # Flush lighter pastel ice-blue circular belly patch breathing with the peristaltic wave!
    draw_fn(meshes["belly_circle"], u_torso @ mat4_scale(tor_sx, tor_sy, tor_sz) @ mat4_translate(0.0, 0.64, 0.22), tex=_vtex, emissive=emissive + 0.06 + fever_em * 0.5)
    # Stubby bobbing Monty Mole tail behind his pelvis!
    tail_wag = float(np.sin(t * (9.5 if st == "STRUT_WALK" else 5.0))) * 0.34
    draw_fn(meshes["mole_tail"], p_root @ mat4_translate(0.0, 0.14, -0.22) @ mat4_rot_y(tail_wag) @ mat4_rot_x(-0.88), tex=_vtex, emissive=emissive, fur="mole")

    # Phase 2 Escalation: continuous drifting pastel-green & hot-pink spore mist rising off his boiling body!
    if phase2:
        for spi in range(6):
            sp_ph = (t * 0.85 + spi * 0.17) % 1.0
            sp_ang = t * 1.4 + spi * 1.05
            sp_r = 0.52 + 0.24 * float(np.sin(t * 3.0 + spi))
            sp_pos = np.array([
                float(p_root[0, 3]) + float(np.cos(sp_ang)) * sp_r,
                max(0.20, float(p_root[1, 3]) - 0.10 + sp_ph * 2.15),
                float(p_root[2, 3]) + float(np.sin(sp_ang)) * sp_r,
            ], dtype=np.float32)
            sp_sc = 0.75 + 0.55 * float(np.sin(sp_ph * np.pi))
            draw_fn(meshes["spore_mote_g" if spi % 2 == 0 else "spore_mote_p"], mat4_translate(float(sp_pos[0]), float(sp_pos[1]), float(sp_pos[2])) @ mat4_scale(sp_sc, sp_sc, sp_sc), emissive=1.35, alpha=0.80 * (1.0 - sp_ph))

    # Silent Hill / PS1 Chromatic Glitch-Ghost silhouettes flickering briefly around his body!
    gl_val, gl_shud = _mole_sh_glitch(t, slot_dur=0.26 if not phase2 else 0.19, prob=0.34 if not phase2 else 0.52, seed=41)
    if abs(gl_val) > 0.25:
        gx = gl_val * 0.16 + gl_shud * 0.05
        gz = gl_shud * 0.10
        draw_fn(meshes["torso_upper"], u_torso @ mat4_translate(gx, 0.04, gz) @ mat4_scale(tor_sx * 1.05, tor_sy, tor_sz * 1.05), emissive=1.35, alpha=0.32 * abs(gl_val))
        draw_fn(meshes["head"], h_root @ mat4_translate(-gx * 1.2, 0.02, -gz), emissive=1.45, alpha=0.34 * abs(gl_val))

    # Dense organic cluster of 34 BOILING, CONTINUOUSLY-POPPING pustules + Fever-Pulse + Pustule Peekers!
    _sh_r = joints.get("shoulder_r", u_torso)
    _sh_l = joints.get("shoulder_l", u_torso)
    _th_r = joints.get("thigh_r", p_root)
    _th_l = joints.get("thigh_l", p_root)
    _pustule_spots = (
        # Front chest & belly
        (u_torso, (0.24, 0.92, 0.20), 1.25, 0), (u_torso, (-0.25, 0.90, 0.18), 1.32, 1),
        (u_torso, (0.04, 0.86, 0.28), 1.05, 1), (u_torso, (-0.11, 0.78, 0.27), 1.18, 0),
        (u_torso, (0.17, 0.72, 0.25), 0.95, 1), (u_torso, (-0.02, 0.62, 0.26), 1.28, 0),
        (u_torso, (0.21, 0.56, 0.22), 1.02, 0), (u_torso, (-0.20, 0.54, 0.21), 1.15, 1),
        (u_torso, (0.09, 0.98, 0.22), 0.88, 0), (u_torso, (-0.14, 0.98, 0.20), 0.92, 1),
        # Flanks & shoulders
        (u_torso, (0.36, 0.94, 0.04), 1.35, 0), (u_torso, (-0.36, 0.92, 0.02), 1.30, 1),
        (u_torso, (0.32, 0.76, -0.06), 1.12, 1), (u_torso, (-0.33, 0.72, -0.04), 1.18, 0),
        (u_torso, (0.28, 0.60, 0.10), 0.96, 1), (u_torso, (-0.27, 0.64, 0.12), 1.05, 0),
        # Back
        (u_torso, (0.20, 0.90, -0.22), 1.28, 0), (u_torso, (-0.18, 0.84, -0.24), 1.24, 1),
        (u_torso, (0.02, 0.72, -0.24), 1.16, 0), (u_torso, (0.16, 0.62, -0.22), 1.08, 1),
        (u_torso, (-0.14, 0.58, -0.21), 1.20, 0), (u_torso, (0.00, 0.96, -0.20), 0.94, 1),
        # Pelvis & hips
        (p_root,  (0.24, 0.34, 0.16), 1.22, 1), (p_root,  (-0.24, 0.32, 0.15), 1.18, 0),
        (p_root,  (0.10, 0.24, 0.22), 1.05, 0), (p_root,  (-0.12, 0.18, 0.21), 1.12, 1),
        (p_root,  (0.26, 0.36, -0.15), 1.28, 0), (p_root,  (-0.26, 0.34, -0.15), 1.30, 1),
        (p_root,  (0.04, 0.22, -0.22), 1.15, 1), (p_root,  (-0.10, 0.38, -0.21), 0.98, 0),
        # Arms & thighs
        (_sh_r,   (0.08, -0.14, 0.08), 0.95, 1), (_sh_l,   (-0.08, -0.18, 0.07), 1.02, 0),
        (_th_r,   (0.09, -0.16, 0.09), 0.98, 0), (_th_l,   (-0.09, -0.20, 0.08), 1.04, 1),
    )
    hb_real = meshes.get("hb_real")
    puff_keys_pop = ("puff_blood", "puff_green", "puff_yellow")
    pop_speed = 1.48 if phase2 else 1.0
    for pi, (j_m, (px_p, py_p, pz_p), p_sc, p_kind) in enumerate(_pustule_spots):
        # Async boiling-skin pop cycle: swell (0->0.72) -> POP & spit droplets (0.72->0.86) -> regrow (0.86->1.0)!
        period = (2.2 + (pi * 0.43) % 1.9) / pop_speed
        cyc = (t / period + pi * 0.31) % 1.0
        if cyc < 0.72:
            swell = 0.62 + 1.18 * (cyc / 0.72) ** 1.4
            is_popping = False
        elif cyc < 0.86:
            swell = 0.26
            is_popping = True
        else:
            swell = 0.26 + 0.36 * ((cyc - 0.86) / 0.14)
            is_popping = False

        # Fever-pulse emissive wave sweeping up his body!
        f_dist = abs(py_p - fever_y)
        fever_flare = max(0.0, 1.0 - f_dist / 0.24) * (1.25 if phase2 else 0.85)
        throb = p_sc * swell * (1.0 + 0.10 * float(np.sin(t * 11.0 + pi)))
        out_ang_y = float(np.arctan2(px_p, pz_p))
        # Subtle crawling peristaltic radial shift
        r_crawl = 1.0 + 0.07 * wave_amp * float(np.sin(t * 6.8 - py_p * 3.5))
        pm = j_m @ mat4_translate(px_p * r_crawl, py_p, pz_p * r_crawl) @ mat4_rot_y(out_ang_y) @ mat4_rot_x(1.35) @ mat4_scale(throb, throb, throb)
        draw_fn(meshes["pustule_pink" if p_kind == 0 else "pustule_red"], pm, emissive=emissive + 0.20 + fever_flare)
        if cyc > 0.45 and cyc < 0.72:
            tip_sc = 0.7 + 0.9 * ((cyc - 0.45) / 0.27)
            draw_fn(meshes["pustule_tip"], pm @ mat4_translate(0.0, 0.052, 0.0) @ mat4_scale(tip_sc, tip_sc, tip_sc), emissive=emissive + 0.95 + fever_flare)

        # Active POP eruption: spits 2 tiny blood / pastel-green / pastel-yellow puffs straight outward!
        if is_popping:
            pu = (cyc - 0.72) / 0.14
            w_p = (j_m @ np.array([px_p, py_p, pz_p, 1.0], dtype=np.float32))[:3]
            w_dir = (j_m[:3, :3] @ np.array([px_p, 0.12, pz_p], dtype=np.float32))
            wn = float(np.linalg.norm(w_dir)) + 1e-5
            w_dir = w_dir / wn
            for di in range(2):
                dp = w_p + w_dir * (0.08 + pu * (0.48 + di * 0.24)) + up_w * (0.14 * pu - 0.22 * pu * pu + di * 0.08)
                dsc = (0.45 + 0.40 * pu) * (1.0 - pu * 0.45)
                draw_fn(meshes[puff_keys_pop[(pi + di) % 3]], mat4_translate(float(dp[0]), max(0.10, float(dp[1])), float(dp[2])) @ mat4_scale(dsc, dsc, dsc), emissive=0.75, alpha=0.86 * (1.0 - pu * 0.75))

        # Pustule Peekers (teasing Phase 2!): periodic twitching Ham-Bear eye/paw or crimson tendril poking out of select pustules!
        if pi in (0, 1, 5, 10, 11, 22, 23):
            pk_period = 2.6 if not phase2 else 1.25
            pk_u = (t / pk_period + pi * 0.37) % 1.0
            if pk_u < 0.28:
                pk_ext = float(np.sin((pk_u / 0.28) * np.pi)) * 0.34
                w_p = (j_m @ np.array([px_p, py_p, pz_p, 1.0], dtype=np.float32))[:3]
                w_dir = (j_m[:3, :3] @ np.array([px_p, 0.08, pz_p], dtype=np.float32))
                w_dir = w_dir / (float(np.linalg.norm(w_dir)) + 1e-5)
                wig = right_w * (float(np.sin(t * 44.0 + pi)) * 0.07)
                tip_pk = w_p + w_dir * pk_ext + wig
                draw_fn(meshes["hb_tendril"], make_limb_mat(w_p, tip_pk, 1.0) @ mat4_scale(0.65, 1.0, 0.65), emissive=emissive + 0.35)
                if hb_real is not None:
                    if pi % 2 == 0:
                        draw_fn(hb_real["eye_ring"], mat4_translate(float(tip_pk[0]), float(tip_pk[1]), float(tip_pk[2])) @ mat4_scale(1.25, 1.25, 1.25), emissive=1.25)
                    else:
                        draw_fn(hb_real["hand"], mat4_translate(float(tip_pk[0]), float(tip_pk[1]), float(tip_pk[2])) @ mat4_rot_y(t * 14.0) @ mat4_scale(0.75, 0.75, 0.75), emissive=emissive + 0.25)

    # Limbs + digging claws + thick mole feet (coated in ultra-dense 28-shell velvety mole fur!)
    def _mole_fur_draw(mesh, model, emissive=0.0, alpha=1.0, **kw):
        draw_fn(mesh, model, tex=_vtex, emissive=emissive, alpha=alpha, fur="mole", **kw)
    draw_limbs(_mole_fur_draw, joints, meshes, emissive=emissive)
    for ft_k in ("foot_l", "foot_r"):
        if ft_k in joints:
            fm = joints[ft_k]
            draw_fn(meshes["foot"], fm @ mat4_translate(0.0, -0.02, 0.06), tex=_vtex, emissive=emissive, fur="mole")
            draw_fn(meshes["foot_pad"], fm @ mat4_translate(0.0, 0.025, 0.11) @ mat4_scale(0.95, 0.55, 1.25), emissive=emissive + 0.06)
            for cx in (-0.06, 0.0, 0.06):
                draw_fn(meshes["claw"], fm @ mat4_translate(cx, -0.02, 0.24) @ mat4_rot_x(1.35), emissive=emissive)

    # 2. Iconic Monty Mole Head w/ eerie Silent Hill snap-twitch + Phase 2 hot-pink glowing ^ ^ eyes!
    h_tw_v, h_tw_s = _mole_sh_glitch(t, slot_dur=0.28 if not phase2 else 0.20, prob=0.26 if not phase2 else 0.44, seed=73)
    h_draw = h_root @ mat4_rot_y(h_tw_v * 0.42) @ mat4_rot_z(h_tw_s * 0.24)
    draw_fn(meshes["head"], h_draw, tex=_vtex, emissive=emissive, fur="mole")
    # Glossy wet black nose with dual crisp specular catchlights!
    nose_m = h_draw @ mat4_translate(0.0, 0.20, 0.23)
    draw_fn(meshes["nose"], nose_m, emissive=emissive + 0.06)
    draw_fn(meshes["nose_glint"], nose_m @ mat4_translate(-0.024, 0.036, 0.054) @ mat4_rot_z(0.45), emissive=1.35)
    draw_fn(meshes["nose_glint2"], nose_m @ mat4_translate(0.026, 0.014, 0.062), emissive=1.15)
    is_atk_brow = st in ("SCISSOR_CLAP", "PAIRED_FLURRY", "SPARKLE_DRAG", "BURROW_UPPERCUT", "HAM_VOLLEY")
    brow_tilt = 0.48 if is_atk_brow else 0.28
    w_twitch = float(np.sin(t * (22.0 if is_atk_brow else 6.0))) * (0.06 if is_atk_brow else 0.02)
    for sx in (-1.0, 1.0):
        # Ultra-soft velvety plush white cheeks!
        draw_fn(meshes["cheek"], h_draw @ mat4_translate(sx * 0.115, 0.12, 0.195), tex=_vtex, emissive=emissive + 0.04, fur="cheek_fluff")
        draw_fn(meshes["tooth"], h_draw @ mat4_translate(sx * 0.026, 0.035, 0.225), emissive=emissive + 0.10)
        # Option 4: Expressive sculpted brow ridges + smug ^ ^ Monty Mole squints + subtle glint!
        draw_fn(meshes["brow_ridge"], h_draw @ mat4_translate(sx * 0.088, 0.286, 0.214) @ mat4_rot_z(sx * brow_tilt), tex=_vtex, emissive=emissive)
        draw_fn(meshes["squint_eye_p2" if phase2 else "squint_eye"], h_draw @ mat4_translate(sx * 0.085, 0.262, 0.218) @ mat4_rot_z(sx * (brow_tilt * 0.85)), emissive=1.75 if phase2 else emissive)
        draw_fn(meshes["eye_glint_dot"], h_draw @ mat4_translate(sx * 0.072, 0.256, 0.228), emissive=1.55 if phase2 else 0.95)
        # 3 curved, tapered 2-segment whiskers per side arching outward & drooping gracefully!
        for wi, (wy, wa, wz_ang) in enumerate(((0.158, 0.26, 0.12), (0.125, 0.04, 0.06), (0.092, -0.18, 0.02))):
            w_m = (
                h_draw
                @ mat4_translate(sx * 0.145, wy, 0.185)
                @ mat4_rot_y(sx * (-0.28 + wz_ang))
                @ mat4_rot_z(-sx * (1.57 - wa - w_twitch * (1.0 + wi * 0.3)))
            )
            draw_fn(meshes["whisker"], w_m, emissive=emissive)
            draw_fn(meshes["whisker_tip"], w_m @ mat4_translate(0.0, 0.145, 0.0) @ mat4_rot_z(-sx * 0.26) @ mat4_rot_x(0.14), emissive=emissive)

    springs = _ensure_mole_springs(actor, p_root, u_torso)

    # 4. DUAL COLOSSAL ROSE-STEEL GREATSWORDS + Captain Falcon F-Smash Anticipation Glint Shimmer!
    is_sw_active = st in ("SCISSOR_CLAP", "PAIRED_FLURRY", "SPARKLE_DRAG", "BURROW_UPPERCUT")
    sw_pop = 1.16 if is_sw_active else 1.0
    # Brief crisp Captain-Falcon-style anticipation glint right before impact!
    glint_env = 0.0
    if st == "SCISSOR_CLAP" and 0.24 <= u_st <= 0.42:
        glint_env = float(np.sin(((u_st - 0.24) / 0.18) * np.pi))
    elif st == "PAIRED_FLURRY" and ((0.14 <= u_st <= 0.26) or (0.58 <= u_st <= 0.72)):
        gu = (u_st - 0.14) / 0.12 if u_st < 0.30 else (u_st - 0.58) / 0.14
        glint_env = float(np.sin(max(0.0, min(1.0, gu)) * np.pi))
    elif st == "SPARKLE_DRAG" and 0.46 <= u_st <= 0.62:
        glint_env = float(np.sin(((u_st - 0.46) / 0.16) * np.pi))
    elif st == "BURROW_UPPERCUT" and 0.54 <= u_st <= 0.68:
        glint_env = float(np.sin(((u_st - 0.54) / 0.14) * np.pi))

    for hi_idx, h_mat in enumerate((hr, hl)):
        # Natural forward-raked greatsword grip (rot_x(2.15) keeps blades hovering cleanly above ground while walking & slamming!)
        # During BURROW_UPPERCUT dive (u < 0.26), tuck blades flush back along his ribs (rot_x(0.35)) for a sleek dive!
        is_burrow_dive = (st == "BURROW_UPPERCUT" and u_st < 0.26)
        is_horiz_slash = (st == "SCISSOR_CLAP") or (st == "PAIRED_FLURRY" and u_st < 0.48)
        blade_pitch = 0.35 if is_burrow_dive else 2.15
        blade_roll = (float(np.pi * 0.5) * (1.0 if hi_idx == 0 else -1.0)) if is_horiz_slash else 0.0
        sm = h_mat @ mat4_translate(0.0, -0.06, 0.04) @ mat4_rot_x(blade_pitch) @ mat4_rot_y(blade_roll) @ mat4_scale(sw_pop, sw_pop, sw_pop)
        _sw_tex = meshes.get("sword_tex")
        draw_fn(meshes["gs_hilt"], sm, tex=_sw_tex, emissive=emissive + 0.10)
        draw_fn(meshes["gs_guard"], sm, tex=_sw_tex, emissive=emissive + 0.18)
        draw_fn(meshes["gs_blade"], sm, tex=_sw_tex, emissive=emissive + (0.34 if is_sw_active else 0.10))
        draw_fn(meshes["gs_fuller"], sm @ mat4_translate(0.0, 0.66, 0.0), emissive=emissive + (1.25 if glint_env > 0.1 else (0.75 if is_sw_active else 0.42)))
        # Crisp Captain Falcon anticipation glint right near the blade tip!
        if glint_env > 0.08:
            g_pos = (sm @ np.array([0.0, 1.24, 0.0, 1.0], dtype=np.float32))[:3]
            _draw_falcon_glint(draw_fn, meshes, g_pos, 1.25 * glint_env, t, alpha=0.95 * glint_env)
        # Occasional tiny fleeting shimmer along the blade (no rotating orbs!)
        sh_wave = float(np.sin(t * 9.0 + hi_idx * 2.7))
        if sh_wave > 0.86:
            sh_env = (sh_wave - 0.86) / 0.14
            sh_y = 0.55 + ((int(t * 3.0 + hi_idx) * 37) % 100) * 0.011
            sh_pos = (sm @ np.array([0.0, sh_y, 0.04, 1.0], dtype=np.float32))[:3]
            _draw_falcon_glint(draw_fn, meshes, sh_pos, 0.52 * sh_env, t, alpha=0.85 * sh_env)

        # Balanced soft translucent Melee Marth-style pastel-pink sword trails across all active slashes!
        if actor is not None:
            tr_k = "_sw_tr_r" if hi_idx == 0 else "_sw_tr_l"
            hist = actor.get(tr_k)
            if hist is None:
                hist = []
                actor[tr_k] = hist
            tip_now = (sm @ np.array([0.0, 1.38, 0.0, 1.0], dtype=np.float32))[:3]
            mid_now = (sm @ np.array([0.0, 0.86, 0.0, 1.0], dtype=np.float32))[:3]
            if is_sw_active and not is_burrow_dive:
                hist.append((tip_now, mid_now))
                if len(hist) > 4:
                    hist.pop(0)
                for h_i in range(len(hist) - 1):
                    p_t0, p_m0 = hist[h_i]
                    p_t1, p_m1 = hist[h_i + 1]
                    seg_d = float(np.linalg.norm(p_t1 - p_t0))
                    if 0.22 < seg_d < 3.2:
                        fade_tr = ((h_i + 1) / float(len(hist))) * 0.38
                        draw_fn(meshes["slash_ribbon"], make_limb_mat(p_t0, p_t1, 1.0), emissive=1.85, alpha=fade_tr)
                        draw_fn(meshes["slash_ribbon"], make_limb_mat(p_m0, p_m1, 1.0) @ mat4_scale(0.65, 1.0, 0.65), emissive=1.55, alpha=fade_tr * 0.58)
                        # Shimmering HDR diamond micro-sparkle drifting off the blade tip arc!
                        if h_i == len(hist) - 2:
                            sp_p = (p_t0 + p_t1) * 0.5
                            draw_fn(meshes["sparkle_star"], mat4_translate(float(sp_p[0]), max(0.16, float(sp_p[1])), float(sp_p[2])) @ mat4_rot_y(t * 24.0 + hi_idx) @ mat4_scale(0.82, 0.82, 0.82), emissive=2.55, alpha=0.88)
            else:
                hist.clear()

    # 5. Sakurai Impact Cloud Bursts & Sparkling HDR Pink Shockwave Rings!
    if st == "SCISSOR_CLAP" and 0.36 <= u_st <= 0.82:
        cp = (u_st - 0.36) / 0.46
        clap_pt = gnd_ctr + fwd_w * 2.15 + up_w * 1.15
        _draw_cloud_burst(draw_fn, meshes, clap_pt - up_w * 0.95, cp, 8, 2.35, t)
        _draw_pink_ring(draw_fn, meshes, clap_pt, 0.35 + cp * 2.45, emissive=2.35, alpha=0.88 * (1.0 - cp), rot_x=float(np.pi * 0.5))
    elif st == "PAIRED_FLURRY" and 0.66 <= u_st <= 0.98:
        fp = (u_st - 0.66) / 0.32
        _draw_cloud_burst(draw_fn, meshes, gnd_ctr + fwd_w * 2.05, fp, 8, 2.25, t)
        _draw_pink_ring(draw_fn, meshes, gnd_ctr + fwd_w * 2.05, 0.32 + fp * 2.30, emissive=2.25, alpha=0.86 * (1.0 - fp))
    elif st == "SPARKLE_DRAG":
        if 0.24 <= u_st <= 0.56:
            # Twin dust clouds & HDR pink glitter rooster-tail while scraping both blades along the ground!
            for sx in (-0.85, 0.85):
                dp = gnd_ctr + right_w * sx - fwd_w * 0.35
                draw_fn(meshes["cloud_puff"], mat4_translate(float(dp[0]), 0.25, float(dp[2])) @ mat4_scale(1.15, 0.95, 1.15), emissive=0.45, alpha=0.68)
                draw_fn(meshes["sparkle_star"], mat4_translate(float(dp[0]), 0.55 + 0.25 * abs(float(np.sin(t * 24.0 + sx))), float(dp[2])) @ mat4_rot_y(t * 18.0) @ mat4_scale(1.25, 1.25, 1.25), emissive=2.55, alpha=0.95)
        if 0.54 <= u_st <= 0.92:
            up_p = (u_st - 0.54) / 0.38
            _draw_cloud_burst(draw_fn, meshes, gnd_ctr + fwd_w * 1.45, up_p, 8, 2.40, t)
            _draw_pink_ring(draw_fn, meshes, gnd_ctr + fwd_w * 1.45 + up_w * (0.45 + up_p * 1.85), 0.40 + up_p * 1.95, emissive=2.35, alpha=0.88 * (1.0 - up_p))
    elif st == "BURROW_UPPERCUT" and 0.54 <= u_st <= 0.94:
        ep = (u_st - 0.54) / 0.40
        _draw_cloud_burst(draw_fn, meshes, gnd_ctr, ep, 10, 2.85, t)
        _draw_pink_ring(draw_fn, meshes, gnd_ctr + up_w * 0.20, 0.45 + ep * 2.85, emissive=2.45, alpha=0.90 * (1.0 - ep))
    elif st == "FLEX_SHOCKWAVE" and 0.42 <= u_st <= 0.86:
        fxp = (u_st - 0.42) / 0.44
        _draw_cloud_burst(draw_fn, meshes, gnd_ctr, fxp, 8, 2.55, t)
        _draw_pink_ring(draw_fn, meshes, gnd_ctr + up_w * 1.10, 0.45 + fxp * 2.95, emissive=2.55, alpha=0.92 * (1.0 - fxp))
        _draw_pink_ring(draw_fn, meshes, gnd_ctr + up_w * 1.10, 0.25 + fxp * 2.15, emissive=2.25, alpha=0.78 * (1.0 - fxp), rot_x=float(np.pi * 0.5))

    # 6. PHASE 2 SURREAL HAM-BEAR ARMOR: 8 ERRATICALLY-SCATTERED REAL HAM-BEAR TOPS & BOTTOMS ATTACKING INDEPENDENTLY!
    if phase2:
        # 4 erratic Ham-Bear TOP anchors (joint, local_pos, scale, tilt_z, stagger_u0, side_bias, vert_bias)
        _hb_tops = (
            (u_torso, (0.35, 0.94, 0.06),   0.92, -0.58, 0.16,  0.55,  0.18),   # Right shoulder front
            (u_torso, (-0.26, 0.84, 0.18),  0.84,  0.48, 0.30, -0.45, -0.06),   # Left pec/chest
            (u_torso, (0.22, 0.90, -0.22),  1.00, -0.35, 0.44,  0.30,  0.34),   # Upper right back
            (u_torso, (-0.33, 0.68, -0.10), 0.80,  0.72, 0.58, -0.68, -0.18),   # Lower left ribcage
        )
        # 4 erratic Ham-Bear BOTTOM anchors (joint, local_pos, scale, tilt_z, stagger_u0, side_bias, vert_bias)
        _hb_bots = (
            (p_root,  (-0.26, 0.36, 0.14),  0.90,  0.52, 0.16, -0.60,  0.12),   # Left hip front
            (p_root,  (0.28, 0.30, -0.06),  0.96, -0.62, 0.30,  0.65,  0.22),   # Right flank/hip
            (p_root,  (-0.22, 0.28, -0.20), 0.82,  0.40, 0.44, -0.32,  0.36),   # Lower back left
            (p_root,  (0.16, 0.20, 0.20),   0.86, -0.35, 0.58,  0.35, -0.04),   # Lower belly/pelvis right
        )

        # Track pustule eruption timer so blood/green/yellow puffs burst out across all 8 pustules when Phase 2 activates!
        if actor is not None:
            p2_t = float(actor.get("_p2_burst_t", 0.0)) + (1.0 / 30.0)
            actor["_p2_burst_t"] = p2_t
            if p2_t < 0.85:
                for jm_b, loc_b, _, _, _, _, _ in (_hb_tops + _hb_bots):
                    _draw_pustule_burst(draw_fn, meshes, (jm_b @ np.array([loc_b[0], loc_b[1], loc_b[2], 1.0], dtype=np.float32))[:3], p2_t / 0.85, t)

        # Render 4 erratic REAL Ham-Bear TOPS (staggered attacks in HAM_BITE_LASH + simultaneous rogue eruptions during Phase 1 moves!)
        for idx, (jm_t, loc_t, sc_t, tz_t, u0_t, sb_t, vb_t) in enumerate(_hb_tops):
            key_k = f"hb_top_{idx}"
            anch = (jm_t @ np.array([loc_t[0], loc_t[1], loc_t[2], 1.0], dtype=np.float32))[:3]
            u_dur = 0.34
            lu = -1.0
            if st == "HAM_BITE_LASH" and u0_t <= u_st <= u0_t + u_dur:
                lu = (u_st - u0_t) / u_dur
            elif _allow_rogue:
                lu = _rogue_ham_u(t, idx, True)
            if lu >= 0.0:
                if lu <= 0.55:
                    _draw_pustule_burst(draw_fn, meshes, anch, lu / 0.55, t)
                max_ext = 3.40 if st == "HAM_BITE_LASH" else 2.85
                ext = heval(lu, [(0.00, 0.0, 0.0), (0.30, max_ext * 0.95, 16.0), (0.62, max_ext, 0.0), (1.00, 0.0, 0.0)])
                wob = float(np.sin(t * 34.0 + idx * 2.3)) * 0.18 * min(1.0, ext / 1.8)
                tip = anch + fwd_w * ext + right_w * (sb_t + wob) + up_w * (vb_t + 0.26 * float(np.sin(min(1.0, ext / max_ext) * np.pi)))
                if ext > 0.14:
                    draw_fn(meshes["hb_tendril"], make_limb_mat(anch, tip, 1.0), emissive=emissive + 0.24)
                tm = np.eye(4, dtype=np.float32)
                tm[:3, :3] = p_root[:3, :3]
                tm[:3, 3] = tip
                _draw_ham_bear_top(draw_fn, meshes, tm @ mat4_scale(sc_t * 1.24, sc_t * 1.24, sc_t * 1.24), emissive + 0.26, t, chomp=1.0 if 0.20 <= lu <= 0.72 else 0.2)
                if 0.26 <= lu <= 0.65:
                    _draw_pink_ring(draw_fn, meshes, tip + fwd_w * 0.22, 0.28 + 0.20 * abs(float(np.sin(t * 26.0 + idx))), emissive=1.55, alpha=0.72, rot_x=float(np.pi * 0.5))
            elif key_k in springs:
                wind_v = -fwd_w * (2.2 + 0.4 * idx) + right_w * (sb_t * 3.2) + up_w * (float(np.sin(t * 5.0 + idx * 1.9)) * 1.4)
                pts = springs[key_k].step(anch, dt=1.0 / 30.0, wind_vec=wind_v)
                draw_fn(meshes["hb_tendril"], make_limb_mat(pts[0], pts[-1], 1.0), emissive=emissive + 0.12)
                tm = np.eye(4, dtype=np.float32)
                tm[:3, :3] = p_root[:3, :3]
                tm[:3, 3] = pts[-1]
                _draw_ham_bear_top(draw_fn, meshes, tm @ mat4_rot_z(tz_t) @ mat4_scale(sc_t, sc_t, sc_t), emissive + 0.10, t)

        # Render 4 erratic REAL Ham-Bear BOTTOMS (staggered kicks in HAM_KICK_VOLLEY + simultaneous rogue kicks during Phase 1 moves!)
        for idx, (jm_b, loc_b, sc_b, tz_b, u0_b, sb_b, vb_b) in enumerate(_hb_bots):
            key_k = f"hb_bot_{idx}"
            anch = (jm_b @ np.array([loc_b[0], loc_b[1], loc_b[2], 1.0], dtype=np.float32))[:3]
            u_dur = 0.34
            lu = -1.0
            if st == "HAM_KICK_VOLLEY" and u0_b <= u_st <= u0_b + u_dur:
                lu = (u_st - u0_b) / u_dur
            elif _allow_rogue:
                lu = _rogue_ham_u(t, idx, False)
            if lu >= 0.0:
                if lu <= 0.55:
                    _draw_pustule_burst(draw_fn, meshes, anch, lu / 0.55, t)
                max_ext = 3.50 if st == "HAM_KICK_VOLLEY" else 2.95
                ext = heval(lu, [(0.00, 0.0, 0.0), (0.30, max_ext * 0.95, 16.0), (0.64, max_ext, 0.0), (1.00, 0.0, 0.0)])
                tip = anch + fwd_w * ext + right_w * sb_b + up_w * (vb_b + 0.30 * float(np.sin(min(1.0, ext / max_ext) * np.pi)))
                if ext > 0.14:
                    draw_fn(meshes["hb_tendril"], make_limb_mat(anch, tip, 1.0), emissive=emissive + 0.24)
                bm = np.eye(4, dtype=np.float32)
                bm[:3, :3] = p_root[:3, :3]
                bm[:3, 3] = tip
                _draw_ham_bear_bottom(draw_fn, meshes, bm @ mat4_scale(sc_b * 1.24, sc_b * 1.24, sc_b * 1.24), emissive + 0.26, t, kick=1.0 if 0.20 <= lu <= 0.72 else 0.2)
                if 0.28 <= lu <= 0.66:
                    _draw_cloud_burst(draw_fn, meshes, np.array([float(tip[0]), _gnd_y + 0.12, float(tip[2])], dtype=np.float32), (lu - 0.28) / 0.38, 4, 1.35, t)
            elif key_k in springs:
                wind_v = -fwd_w * (2.0 + 0.4 * idx) + right_w * (sb_b * 3.4) + up_w * (float(np.cos(t * 4.8 + idx * 2.1)) * 1.2)
                pts = springs[key_k].step(anch, dt=1.0 / 30.0, wind_vec=wind_v)
                draw_fn(meshes["hb_tendril"], make_limb_mat(pts[0], pts[-1], 1.0), emissive=emissive + 0.12)
                bm = np.eye(4, dtype=np.float32)
                bm[:3, :3] = p_root[:3, :3]
                bm[:3, 3] = pts[-1]
                _draw_ham_bear_bottom(draw_fn, meshes, bm @ mat4_rot_z(tz_b) @ mat4_scale(sc_b, sc_b, sc_b), emissive + 0.10, t)


# ---------------------------------------------------------------------------
# Boss AI Move Selector (Phase 1 Dual Greatswords -> Phase 2 Ham-Bear Chaos!)
# ---------------------------------------------------------------------------

def pick_mr_mole_move(actor: dict, dist: float, rng) -> str:
    phase2 = _is_phase2(actor)
    last = actor.get("last_move", "")
    if phase2:
        cands = (
            [
                ("SCISSOR_CLAP", 0.18), ("PAIRED_FLURRY", 0.18), ("SPARKLE_DRAG", 0.14),
                ("HAM_BITE_LASH", 0.18), ("HAM_KICK_VOLLEY", 0.18), ("BURROW_UPPERCUT", 0.08), ("FLEX_SHOCKWAVE", 0.06),
            ]
            if dist < 3.85 else
            [
                ("BURROW_UPPERCUT", 0.24), ("SPARKLE_DRAG", 0.22),
                ("HAM_KICK_VOLLEY", 0.24), ("HAM_BITE_LASH", 0.22), ("SCISSOR_CLAP", 0.08),
            ]
        )
    else:
        cands = (
            [
                ("SCISSOR_CLAP", 0.28), ("PAIRED_FLURRY", 0.28),
                ("SPARKLE_DRAG", 0.20), ("FLEX_SHOCKWAVE", 0.12), ("BURROW_UPPERCUT", 0.12),
            ]
            if dist < 3.85 else
            [("BURROW_UPPERCUT", 0.42), ("SPARKLE_DRAG", 0.36), ("SCISSOR_CLAP", 0.22)]
        )
    adj = [(m, w * (0.28 if m == last else 1.0)) for m, w in cands]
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
# Exported Boss ActorSpec (is_boss=True -> Bottom-Center Boss Health Bar!)
# ---------------------------------------------------------------------------

MR_MOLE_SPEC = ActorSpec(
    name="mr_mole",
    rig=MR_MOLE_RIG,
    moves=MR_MOLE_MOVES,
    eval_pose=eval_mr_mole_pose,
    draw_actor=draw_mr_mole,
    pick_move=pick_mr_mole_move,
    walk_state="STRUT_WALK",
    flinch_state="FLINCH",
    hit_capsules={
        "sword_r":      ("hand_r", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.85, 1.88), 0.40),
        "sword_l":      ("hand_l", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.85, 1.88), 0.40),
        "dual_swords":  ("hand_r", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.85, 1.88), 0.45),
        "burrow_erupt": ("pelvis", (0.0, 0.25, 0.0), "head",  (0.0, 1.35, 0.45), 0.72),
        "flex":         ("pelvis", (0.0, 0.20, 0.0), "pelvis", (0.0, 1.25, 0.0), 1.45),
        "ham_lash":     ("torso",  (0.0, 0.55, 0.0), "pelvis", (0.0, 0.65, 2.85), 0.48),
    },
    body_capsule_radius=0.46,
    shadow_radius=1.55,
    max_hp=360,
    max_poise=95.0,
    is_boss=True,
    display_name="MR. MOLE, TWIN-BLADE TITAN",
    walk_speed_far=2.55,
    walk_speed_mid=1.95,
    walk_phase_rate=5.2,
    turn_rate=5.8,
    preferred_min=3.15,
    preferred_max=4.65,
    strafe_speed=1.05,
    initial_py_off=0.56,
    initial_atk_cd=0.80,
)
