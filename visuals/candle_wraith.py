"""Candle-Wraith Twins: Slenderman-tall tarnished pewter Father Christmas candle holders.

Built on visuals/rig.py + visuals/combat_actor.py, exporting two twin ActorSpecs:
  1. CANDLE_WHIP_SPEC (Right reference figure):
     - Ultra-tall narrow pewter robe, wicker backpack, crimson red head-candle
     - Castlevania (Belmont) x SoulCalibur (Ivy) x Dark Souls segmented whip that
       explodes/shatters into floating metallic-rope segments mid-lash!
     - Spindly silver reindeer familiar wearing a little bell gliding beside his hip.
  2. CANDLE_SACK_SPEC (Left reference figure):
     - Matching tall pewter robe + crimson red head-candle
     - Surreal fast/slow dual-weapon contrast (Sister Friede / Pontiff Sulyvahn x Dedede):
       * Fast hand: tall vertical stick cupped weirdly from the VERY BOTTOM palm
         (basketball-palmed grip, never wrapping fingers around the shaft) for rapid flicks!
       * Slow hand: heavy bulging sack of presents with a creepy pewter teddy bear peeking
         out for delayed, roll-catching overhead slams & wide sweeps!

Shared Candle Frenzy mechanic:
  - Both start with an UNLIT red taper candle (slow, eerie creeping stature).
  - After ~7s in combat (or <65% HP), the head candle IGNITES into a flickering flame,
    making them FRENZIED with hotter glow, faster recovery, and relentless follow-ups!
"""

import numpy as np
from combat_actor import ActorSpec
from fur_fx import make_corkscrew_coil_mesh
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
# Shared Eerie Slenderman-Tall Pewter Candle-Holder Proportions
# ---------------------------------------------------------------------------

CANDLE_WRAITH_RIG = RigSpec(
    shoulder_x=0.175,
    shoulder_y=0.92,
    upper_arm_len=0.38,
    forearm_len=0.38,
    ik_l1=0.39,
    ik_l2=0.39,
    hip_x=0.095,
    hip_y=0.04,
    thigh_len=0.44,
    shin_len=0.46,
    waist_y=0.48,
    neck_y=1.08,
    height_scale=2.45,
    root_scale=1.62,
    hand_offset_y=-0.36,
    hand_offset_z=0.04,
    grip_offset_y=-0.35,
    grip_offset_z=0.04,
    weapon_base_pitch=1.40,
    belly_pos=(0.0, 0.52, 0.14),
    back_pos=(0.0, 0.80, -0.14),
)


# ---------------------------------------------------------------------------
# Move Registries
# ---------------------------------------------------------------------------

CANDLE_WHIP_MOVES = {
    # Active Flail + Wreath-Chakram + Surreal Ball-and-Chain moveset!
    "FLAIL_HELI_SWEEP": {
        "enabled": True, "dur": 1.80, "demo_dur": 2.20, "track_end": 0.42, "track_speed": 5.4,
        "active": (0.44, 0.72), "threat_range": 4.25, "is_heavy": True, "dmg": 18, "hyper_armor": True,
        "category": "flail_sweep",
        "dust_events": (
            {"u0": 0.48, "u1": 0.66, "socket": "hand_r", "count": 4, "spread": 0.36, "vx": 2.6, "vy": (0.6, 1.6), "life": 0.48, "shake": 0.18},
        ),
        "chains": (
            {"at_u": 0.76, "max_dist": 4.80, "prob": 0.40, "next": "WREATH_BOOMERANG"},
            {"at_u": 0.76, "max_dist": 4.30, "prob": 0.35, "next": "FLAIL_WRECKING_SLAM"},
        ),
    },
    "FLAIL_WRECKING_SLAM": {
        "enabled": True, "dur": 1.92, "demo_dur": 2.30, "track_end": 0.48, "track_speed": 4.8,
        "active": (0.50, 0.68), "threat_range": 4.25, "is_heavy": True, "dmg": 22, "hyper_armor": True, "launcher": True,
        "category": "flail_slam",
        "dust_events": (
            {"u0": 0.54, "u1": 0.66, "socket": "hand_r", "count": 6, "spread": 0.38, "vx": 3.0, "vy": (0.9, 2.2), "life": 0.58, "shake": 0.30},
        ),
    },
    "WREATH_BOOMERANG": {
        "enabled": True, "dur": 1.65, "demo_dur": 2.05, "track_end": 0.26, "track_speed": 6.2,
        "active": (0.28, 0.78), "threat_range": 4.75, "is_heavy": False, "dmg": 14,
        "category": "wreath_ranged",
        "chains": (
            {"at_u": 0.80, "max_dist": 4.35, "prob": 0.48, "next": "FLAIL_HELI_SWEEP"},
        ),
    },
    "DISCO_SHOWER": {
        "enabled": True, "dur": 2.25, "demo_dur": 2.65, "track_end": 0.36, "track_speed": 4.8,
        "active": (0.40, 0.82), "threat_range": 4.85, "is_heavy": True, "dmg": 16,
        "category": "surreal_disco",
    },
    "ANCHOR_YANK": {
        "enabled": True, "dur": 1.90, "demo_dur": 2.30, "track_end": 0.28, "track_speed": 5.5,
        "active": (0.50, 0.76), "threat_range": 4.45, "is_heavy": True, "dmg": 24, "hyper_armor": True, "launcher": True,
        "category": "surreal_anchor",
        "dust_events": (
            {"u0": 0.28, "u1": 0.36, "socket": "hand_r", "count": 5, "spread": 0.34, "vx": 2.4, "vy": (0.8, 1.9), "life": 0.52, "shake": 0.24},
            {"u0": 0.56, "u1": 0.72, "socket": "pelvis", "count": 6, "spread": 0.40, "vx": 3.2, "vy": (0.9, 2.2), "life": 0.56, "shake": 0.32},
        ),
    },
    "NEWTON_CRADLE": {
        "enabled": True, "dur": 1.88, "demo_dur": 2.25, "track_end": 0.30, "track_speed": 5.2,
        "active": (0.56, 0.82), "threat_range": 5.10, "is_heavy": True, "dmg": 19,
        "category": "surreal_cradle",
    },
    "CLOCK_PENDULUM": {
        "enabled": True, "dur": 2.15, "demo_dur": 2.55, "track_end": 0.35, "track_speed": 4.5,
        "active": (0.24, 0.82), "threat_range": 3.85, "is_heavy": True, "dmg": 20, "hyper_armor": True,
        "category": "surreal_clock",
        "dust_events": (
            {"u0": 0.64, "u1": 0.76, "socket": "hand_r", "count": 5, "spread": 0.34, "vx": 2.8, "vy": (0.9, 2.1), "life": 0.50, "shake": 0.24},
        ),
    },
    "DEER_ORBIT": {
        "enabled": True, "dur": 1.95, "demo_dur": 2.35, "track_end": 0.32, "track_speed": 5.0,
        "active": (0.28, 0.78), "threat_range": 4.05, "is_heavy": False, "dmg": 17,
        "category": "surreal_deer",
    },
    # Retired whip prototypes (kept disabled so they stay renderable via --demo-whip=<MOVE>)
    "WHIP_CRACK": {
        "enabled": False, "dur": 1.32, "demo_dur": 1.65, "track_end": 0.34, "track_speed": 5.2,
        "active": (0.34, 0.56), "threat_range": 4.35, "is_heavy": False, "dmg": 12,
        "category": "whip_mid",
    },
    "IVY_SHATTER_SWEEP": {
        "enabled": False, "dur": 1.68, "demo_dur": 2.05, "track_end": 0.38, "track_speed": 5.6,
        "active": (0.38, 0.66), "threat_range": 4.55, "is_heavy": True, "dmg": 17,
        "category": "whip_sweep",
    },
    "BELMONT_SLAM": {
        "enabled": False, "dur": 1.72, "demo_dur": 2.10, "track_end": 0.42, "track_speed": 5.0,
        "active": (0.42, 0.62), "threat_range": 4.65, "is_heavy": True, "dmg": 20, "hyper_armor": True,
        "category": "whip_heavy",
    },
    "FLINCH": {
        "enabled": True, "dur": 0.56, "demo_dur": 0.70, "track_end": 0.0,
        "active": None, "threat_range": 0.0, "is_heavy": False, "dmg": 0,
        "category": "hitreact",
    },
}

CANDLE_SACK_MOVES = {
    "PALM_FLICK": {
        "enabled": True, "dur": 0.74, "demo_dur": 1.10, "track_end": 0.24, "track_speed": 7.5,
        "active": (0.24, 0.46), "threat_range": 3.45, "is_heavy": False, "dmg": 10,
        "category": "fast_stick",
        "chains": (
            {"at_u": 0.56, "max_dist": 3.55, "prob": 0.42, "next": "WAITER_SPIN"},
            {"at_u": 0.56, "max_dist": 3.70, "prob": 0.58, "next": "SACK_SLAM"},
        ),
    },
    "WAITER_SPIN": {
        "enabled": True, "dur": 1.38, "demo_dur": 1.75, "track_end": 0.26, "track_speed": 6.4,
        "active": (0.28, 0.72), "threat_range": 3.45, "is_heavy": False, "dmg": 14,
        "category": "surreal_stick",
        "chains": (
            {"at_u": 0.74, "max_dist": 3.65, "prob": 0.58, "next": "SACK_SWEEP"},
        ),
    },
    "TEDDY_JACKBOX": {
        "enabled": True, "dur": 1.62, "demo_dur": 2.00, "track_end": 0.34, "track_speed": 5.8,
        "active": (0.36, 0.62), "threat_range": 3.95, "is_heavy": True, "dmg": 17,
        "category": "surreal_teddy",
        "chains": (
            {"at_u": 0.70, "max_dist": 3.45, "prob": 0.48, "next": "PALM_FLICK"},
        ),
    },
    "STILT_TOPPLE": {
        "enabled": True, "dur": 2.05, "demo_dur": 2.45, "track_end": 0.44, "track_speed": 5.0,
        "active": (0.48, 0.82), "threat_range": 4.05, "is_heavy": True, "dmg": 26,
        "hyper_armor": True, "launcher": True,
        "category": "surreal_rocket",
        "dust_events": (
            {"u0": 0.16, "u1": 0.24, "socket": "pelvis", "count": 5, "spread": 0.36, "vx": 2.6, "vy": (0.6, 1.8), "life": 0.48, "shake": 0.18},
            {"u0": 0.52, "u1": 0.60, "socket": "pelvis", "count": 7, "spread": 0.44, "vx": 3.4, "vy": (1.0, 2.5), "life": 0.62, "shake": 0.34},
            {"u0": 0.74, "u1": 0.82, "socket": "pelvis", "count": 8, "spread": 0.50, "vx": 3.8, "vy": (1.1, 2.8), "life": 0.68, "shake": 0.40},
        ),
    },
    "SACK_SLAM": {
        "enabled": True, "dur": 1.82, "demo_dur": 2.20, "track_end": 0.46, "track_speed": 4.8,
        "active": (0.48, 0.66), "threat_range": 3.35, "is_heavy": True, "dmg": 23,
        "hyper_armor": True, "launcher": True,
        "category": "slow_bag",
        "dust_events": (
            {"u0": 0.52, "u1": 0.64, "socket": "hand_l", "count": 5, "spread": 0.34, "vx": 2.8, "vy": (0.8, 2.1), "life": 0.56, "shake": 0.28},
        ),
    },
    "SACK_SWEEP": {
        "enabled": True, "dur": 1.65, "demo_dur": 2.00, "track_end": 0.40, "track_speed": 5.2,
        "active": (0.42, 0.64), "threat_range": 3.55, "is_heavy": True, "dmg": 18, "hyper_armor": True,
        "category": "slow_bag",
        "chains": (
            {"at_u": 0.70, "max_dist": 3.45, "prob": 0.55, "next": "PALM_FLICK"},
        ),
    },
    "FLINCH": {
        "enabled": True, "dur": 0.56, "demo_dur": 0.70, "track_end": 0.0,
        "active": None, "threat_range": 0.0, "is_heavy": False, "dmg": 0,
        "category": "hitreact",
    },
}


# ---------------------------------------------------------------------------
# Procedural Low-Poly Meshes (Tarnished Pewter Candle-Holders + Whip + Sack)
# ---------------------------------------------------------------------------

def build_candle_wraith_meshes(upload_mesh, make_lathe, make_box, make_octa_puff) -> dict:
    """Builds shared tarnished-pewter meshes for both Candle-Wraith twins."""
    pewter_hi   = (0.90, 0.88, 0.96)  # Creamy pastel alabaster-lavender highlight
    pewter_mid  = (0.78, 0.76, 0.88)  # Soft pastel lilac-stone robe column
    pewter_dark = (0.56, 0.54, 0.68)  # Dusty pastel violet crevices & shadows
    pewter_fur  = (0.88, 0.84, 0.94)  # Pastel lilac-cream fur trim
    candle_red  = (0.96, 0.52, 0.60)  # Soft pastel coral-rose taper candle!
    wick_white  = (0.98, 0.96, 0.92)  # Unlit cream wick
    flame_core  = (1.00, 0.96, 0.68)  # Pastel gold candle flame core
    flame_outer = (1.00, 0.60, 0.78)  # Dreamy pastel rose-peach flame aura
    bell_gold   = (0.98, 0.86, 0.52)  # Pastel champagne-gold reindeer bell
    whip_metal  = (0.88, 0.88, 0.96)  # Pastel silver-lilac whip/flail blades
    whip_rope   = (0.66, 0.62, 0.74)  # Soft lavender-pewter chain core
    stick_wood  = (0.74, 0.66, 0.64)  # Pastel rosewood surreal vertical stick
    teddy_col   = (0.86, 0.78, 0.82)  # Pastel blush-pewter teddy bear!

    # 1. Ultra-narrow, Slenderman-tall columnar pewter Father Christmas robe!
    robe_lower = upload_mesh(make_lathe([
        (0.20, -0.82), (0.165, -0.68), (0.150, -0.35), (0.145, 0.05), (0.135, 0.48),
    ], segs=10, color=pewter_mid, rx_scale=1.05, rz_scale=0.92))
    robe_hem = upload_mesh(make_lathe([
        (0.225, -0.85), (0.215, -0.78), (0.175, -0.73),
    ], segs=10, color=pewter_fur, rx_scale=1.05, rz_scale=0.92))
    torso_upper = upload_mesh(make_lathe([
        (0.132, 0.46), (0.158, 0.68), (0.165, 0.88), (0.140, 1.00), (0.095, 1.08),
    ], segs=10, color=pewter_hi, rx_scale=1.08, rz_scale=0.88))
    coat_trim = upload_mesh(make_box(0.055, 1.38, 0.038, pewter_fur))
    belt = upload_mesh(make_lathe([(0.146, 0.46), (0.150, 0.52), (0.146, 0.54)], segs=10, color=pewter_dark, rx_scale=1.08, rz_scale=0.92))
    buckle = upload_mesh(make_box(0.085, 0.068, 0.042, pewter_hi))

    # Dressed-Up Plush Statue Fur Jacket: pastel lavender-blush/cream winter mantle + fur collar + cuffs!
    jacket_fur_col = (0.92, 0.86, 0.96)
    collar_fur_col = (0.98, 0.94, 0.99)
    fur_jacket = upload_mesh(make_lathe([
        (0.165, 0.44), (0.185, 0.66), (0.195, 0.88), (0.178, 1.00), (0.115, 1.06),
    ], segs=12, color=jacket_fur_col, rx_scale=1.10, rz_scale=0.94))
    fur_collar = upload_mesh(make_lathe([
        (0.145, 0.94), (0.215, 0.98), (0.220, 1.05), (0.165, 1.11), (0.105, 1.12),
    ], segs=12, color=collar_fur_col, rx_scale=1.14, rz_scale=1.02))
    fur_cuff = upload_mesh(make_lathe([
        (0.058, -0.35), (0.078, -0.30), (0.076, -0.23), (0.056, -0.21),
    ], segs=10, color=collar_fur_col))

    # RTX 3070 Ti Statue Flourishes: Glowing Arcane Runes, Dripping Melted Wax Streams, & Orbiting Stained-Glass Shards!
    rune_sigil = upload_mesh(make_lathe([
        (0.004, -0.055), (0.030, 0.0), (0.004, 0.055),
    ], segs=4, color=(0.86, 0.62, 1.00), rx_scale=1.15, rz_scale=0.35))
    wax_drip = upload_mesh(make_lathe([
        (0.018, 0.00), (0.013, -0.07), (0.015, -0.14), (0.022, -0.19), (0.006, -0.23),
    ], segs=6, color=(0.92, 0.24, 0.34)))
    relic_shard_p = upload_mesh(make_lathe([
        (0.004, -0.12), (0.044, -0.02), (0.036, 0.05), (0.004, 0.13),
    ], segs=4, color=(1.00, 0.68, 0.90), rx_scale=1.20, rz_scale=0.45))
    relic_shard_b = upload_mesh(make_lathe([
        (0.004, -0.11), (0.040, -0.01), (0.034, 0.04), (0.004, 0.12),
    ], segs=4, color=(0.66, 0.88, 1.00), rx_scale=1.20, rz_scale=0.45))
    relic_shard_g = upload_mesh(make_lathe([
        (0.004, -0.10), (0.038, 0.00), (0.032, 0.04), (0.004, 0.11),
    ], segs=4, color=(0.68, 1.00, 0.84), rx_scale=1.20, rz_scale=0.45))

    # 2. Gaunt bearded Father Christmas head + Carved Eyes + Flowing 3D Curly Beard + RED TAPER CANDLE!
    head = upload_mesh(make_lathe([
        (0.065, -0.04), (0.108, 0.02), (0.115, 0.11), (0.105, 0.19), (0.085, 0.24),
    ], segs=10, color=pewter_hi, rx_scale=0.94, rz_scale=1.02))
    beard = upload_mesh(make_lathe([
        (0.015, -0.32), (0.052, -0.20), (0.092, -0.06), (0.105, 0.04), (0.060, 0.06),
    ], segs=8, color=pewter_dark, rx_scale=1.08, rz_scale=0.68))
    beard_curl = upload_mesh(make_corkscrew_coil_mesh(turns=2.4, helix_r=0.026, tube_r=0.013, length=0.22, col=(0.82, 0.80, 0.88)))
    beard_curl_short = upload_mesh(make_corkscrew_coil_mesh(turns=1.8, helix_r=0.022, tube_r=0.012, length=0.14, col=(0.74, 0.72, 0.80)))
    cap_socket = upload_mesh(make_lathe([
        (0.115, 0.18), (0.122, 0.24), (0.110, 0.36), (0.102, 0.44), (0.075, 0.45),
    ], segs=10, color=pewter_mid))
    eye_socket = upload_mesh(make_octa_puff(0.024, (0.16, 0.14, 0.22)))
    eye_calm   = upload_mesh(make_octa_puff(0.016, (0.64, 0.88, 1.00)))
    eye_glint  = upload_mesh(make_octa_puff(0.007, (1.00, 0.98, 1.00)))
    eye_brow   = upload_mesh(make_box(0.044, 0.012, 0.022, pewter_dark))
    eye_glow   = upload_mesh(make_octa_puff(0.019, (1.00, 0.48, 0.88)))

    # Shorter crimson red taper candle jutting from his crown + wick + flickering frenzy flame!
    candle_body = upload_mesh(make_lathe([
        (0.046, 0.43), (0.044, 0.56), (0.040, 0.69), (0.032, 0.75), (0.010, 0.78),
    ], segs=8, color=candle_red))
    candle_wick = upload_mesh(make_lathe([(0.006, 0.77), (0.004, 0.84)], segs=5, color=wick_white))
    flame_in = upload_mesh(make_lathe([
        (0.006, 0.80), (0.030, 0.87), (0.020, 0.96), (0.004, 1.04),
    ], segs=6, color=flame_core))
    flame_out = upload_mesh(make_lathe([
        (0.010, 0.78), (0.048, 0.88), (0.034, 1.00), (0.006, 1.12),
    ], segs=6, color=flame_outer))

    # 3. Long Slenderman-spindly pewter arms & hidden narrow legs
    upper_arm = upload_mesh(make_lathe([
        (0.058, 0.0), (0.052, -0.18), (0.046, -0.38),
    ], segs=8, color=pewter_hi))
    elbow = upload_mesh(make_lathe([
        (0.010, 0.046), (0.046, 0.012), (0.046, -0.012), (0.010, -0.046),
    ], segs=8, color=pewter_mid))
    forearm = upload_mesh(make_lathe([
        (0.048, 0.0), (0.050, -0.22), (0.062, -0.33), (0.046, -0.38),
    ], segs=8, color=pewter_mid))
    hand = upload_mesh(make_lathe([
        (0.036, 0.02), (0.050, -0.03), (0.044, -0.09), (0.022, -0.12),
    ], segs=8, color=pewter_hi, rx_scale=1.12, rz_scale=0.85))
    thigh = upload_mesh(make_lathe([(0.055, 0.0), (0.046, -0.44)], segs=6, color=pewter_dark))
    knee = upload_mesh(make_octa_puff(0.044, pewter_dark))
    shin = upload_mesh(make_lathe([(0.046, 0.0), (0.044, -0.46)], segs=6, color=pewter_dark))

    # 4. Flail + Wreath-Chakram Twin Props: Wicker Backpack + Spiked Ornament Flail + Pewter Wreath + Reindeer!
    backpack = upload_mesh(make_lathe([
        (0.085, 0.56), (0.115, 0.64), (0.118, 0.88), (0.105, 0.98), (0.065, 1.00),
    ], segs=8, color=pewter_dark, rx_scale=1.18, rz_scale=0.68))
    whip_handle = upload_mesh(make_lathe([(0.026, -0.14), (0.034, 0.04), (0.028, 0.22)], segs=7, color=pewter_dark))
    # Taut chunky iron chain links (oriented along -Y 0 -> -1.0 for make_limb_mat!)
    flail_chain_link = upload_mesh(make_lathe([
        (0.024, 0.0), (0.032, -0.25), (0.018, -0.50), (0.032, -0.75), (0.024, -1.0),
    ], segs=6, color=pewter_dark, rx_scale=1.25, rz_scale=0.80))
    # Heavy spiked pewter ornament / smoking censer ball!
    flail_ball = upload_mesh(make_lathe([
        (0.020, -0.155), (0.115, -0.110), (0.158, -0.025), (0.158, 0.025), (0.115, 0.110), (0.020, 0.155),
    ], segs=10, color=pewter_hi))
    flail_band = upload_mesh(make_lathe([
        (0.165, -0.030), (0.172, 0.0), (0.165, 0.030),
    ], segs=10, color=pewter_dark))
    flail_spike = upload_mesh(make_lathe([
        (0.038, 0.0), (0.022, 0.08), (0.004, 0.165),
    ], segs=5, color=(0.90, 0.92, 0.96)))
    flail_fire = upload_mesh(make_octa_puff(0.195, flame_outer))
    # Mewtwo-style eerie pastel-purple psychic VFX meshes (trails, shockwave rings, smoke, disco crystals, sparks!)
    mewtwo_purple = (0.76, 0.46, 1.00)
    mewtwo_pastel = (0.88, 0.68, 1.00)
    mewtwo_pink   = (1.00, 0.56, 0.92)
    mewtwo_smoke  = (0.36, 0.20, 0.48)
    psychic_ghost = upload_mesh(make_lathe([
        (0.015, -0.14), (0.105, -0.095), (0.145, 0.0), (0.105, 0.095), (0.015, 0.14),
    ], segs=8, color=mewtwo_purple))
    psychic_spark = upload_mesh(make_octa_puff(0.048, mewtwo_pastel))
    psychic_smoke = upload_mesh(make_octa_puff(0.135, mewtwo_smoke))
    disco_facet   = upload_mesh(make_octa_puff(0.055, mewtwo_pink))
    disco_crystal = upload_mesh(make_lathe([
        (0.004, -0.18), (0.052, -0.04), (0.052, 0.06), (0.004, 0.22),
    ], segs=6, color=mewtwo_pastel))
    psychic_ring_seg = upload_mesh(make_lathe([
        (0.024, 0.0), (0.028, -0.5), (0.024, -1.0),
    ], segs=5, color=mewtwo_purple))
    # Pewter Wreath-Chakram (direct nod to the reference sculpture's pewter wreath loop!)
    wreath_seg = upload_mesh(make_lathe([
        (0.036, 0.0), (0.044, -0.5), (0.036, -1.0),
    ], segs=6, color=pewter_hi))
    wreath_thorn = upload_mesh(make_lathe([
        (0.028, 0.0), (0.014, 0.065), (0.003, 0.125),
    ], segs=4, color=(0.92, 0.94, 0.98)))
    # Legacy whip meshes (kept for disabled whip moves)
    whip_cord_thick = upload_mesh(make_lathe([(0.024, 0.0), (0.020, -0.5), (0.017, -1.0)], segs=7, color=whip_rope))
    whip_cord_mid   = upload_mesh(make_lathe([(0.018, 0.0), (0.015, -0.5), (0.012, -1.0)], segs=7, color=whip_metal))
    whip_cord_thin  = upload_mesh(make_lathe([(0.013, 0.0), (0.009, -0.5), (0.004, -1.0)], segs=6, color=(0.94, 0.96, 1.00)))
    whip_shard      = upload_mesh(make_octa_puff(0.032, (0.92, 0.94, 0.98)))
    whip_seg_link   = upload_mesh(make_lathe([(0.015, 0.0), (0.015, 0.22)], segs=6, color=whip_rope))

    # Spindly Pastel-Pink, Cocoa-Brown & White Reindeer Familiar w/ Burning Pastel-Purple Eyes & Golden Bell!
    deer_coat_col = (0.78, 0.56, 0.56)
    deer_cream    = (0.99, 0.96, 0.95)
    deer_body = upload_mesh(make_lathe([
        (0.045, -0.16), (0.082, -0.06), (0.085, 0.08), (0.062, 0.18), (0.020, 0.22),
    ], segs=8, color=deer_coat_col, rx_scale=0.82, rz_scale=1.0, uv_u_repeat=2.0))
    deer_neck = upload_mesh(make_lathe([(0.038, 0.0), (0.030, 0.18), (0.028, 0.28)], segs=7, color=deer_coat_col, uv_u_repeat=2.0))
    deer_head = upload_mesh(make_lathe([(0.025, -0.06), (0.052, 0.0), (0.038, 0.10), (0.016, 0.16)], segs=7, color=deer_coat_col, uv_u_repeat=2.0))
    deer_chest = upload_mesh(make_lathe([(0.018, -0.05), (0.056, 0.0), (0.048, 0.07), (0.014, 0.11)], segs=7, color=deer_cream))
    deer_tail = upload_mesh(make_octa_puff(0.036, deer_cream))
    deer_leg = upload_mesh(make_lathe([(0.020, 0.0), (0.014, -0.30), (0.018, -0.52)], segs=6, color=(0.64, 0.45, 0.39)))
    deer_antler = upload_mesh(make_lathe([(0.010, 0.0), (0.008, 0.14), (0.004, 0.26)], segs=5, color=(0.86, 0.78, 0.72)))
    deer_tine = upload_mesh(make_lathe([(0.007, 0.0), (0.005, 0.07), (0.002, 0.13)], segs=5, color=(0.92, 0.86, 0.80)))
    deer_nose = upload_mesh(make_octa_puff(0.022, (1.00, 0.38, 0.54)))
    deer_eye  = upload_mesh(make_octa_puff(0.015, (0.90, 0.52, 1.00)))  # Burning pastel-purple eyes!
    deer_eye_wisp = upload_mesh(make_octa_puff(0.008, (0.86, 0.56, 1.00)))
    deer_bell = upload_mesh(make_lathe([(0.028, -0.035), (0.022, 0.0), (0.010, 0.028)], segs=7, color=bell_gold))

    # 5. Sack-Twin Props: Surreal Basketball-Cupped Vertical Stick + Heavy Present Sack w/ Plush Teddy Bear!
    palm_stick = upload_mesh(make_lathe([
        (0.028, 0.00), (0.024, 0.35), (0.026, 0.85), (0.022, 1.35), (0.018, 1.65), (0.006, 1.74),
    ], segs=7, color=stick_wood))
    stick_knob = upload_mesh(make_lathe([(0.012, -0.03), (0.036, 0.01), (0.026, 0.05)], segs=7, color=pewter_hi))
    present_sack = upload_mesh(make_lathe([
        (0.08, 0.00), (0.24, -0.14), (0.28, -0.32), (0.25, -0.52), (0.14, -0.64), (0.02, -0.68),
    ], segs=10, color=pewter_mid, rx_scale=1.08, rz_scale=0.95))
    gift_box = upload_mesh(make_box(0.16, 0.18, 0.15, pewter_hi))
    teddy_head = upload_mesh(make_lathe([
        (0.02, -0.07), (0.082, -0.02), (0.085, 0.04), (0.062, 0.09), (0.015, 0.11),
    ], segs=8, color=(0.94, 0.78, 0.80), uv_u_repeat=2.0))
    teddy_ear = upload_mesh(make_octa_puff(0.032, (0.82, 0.64, 0.68)))
    teddy_snout = upload_mesh(make_octa_puff(0.030, (0.98, 0.91, 0.93)))
    teddy_eye = upload_mesh(make_lathe([(0.004, -0.012), (0.016, 0.0), (0.004, 0.012)], segs=7, color=(0.96, 0.94, 1.00)))
    teddy_nose = upload_mesh(make_octa_puff(0.011, (0.14, 0.09, 0.16)))
    # Corrugated elastic Jack-in-the-Box spring coil for TEDDY_JACKBOX!
    teddy_spring = upload_mesh(make_lathe([
        (0.048, 0.0), (0.022, -0.16), (0.052, -0.33), (0.022, -0.50),
        (0.052, -0.67), (0.022, -0.84), (0.048, -1.0),
    ], segs=7, color=pewter_hi))

    return {
        "robe_lower": robe_lower, "robe_hem": robe_hem, "torso_upper": torso_upper,
        "coat_trim": coat_trim, "belt": belt, "buckle": buckle,
        "fur_jacket": fur_jacket, "fur_collar": fur_collar, "fur_cuff": fur_cuff,
        "rune_sigil": rune_sigil, "wax_drip": wax_drip,
        "relic_shard_p": relic_shard_p, "relic_shard_b": relic_shard_b, "relic_shard_g": relic_shard_g,
        "head": head, "beard": beard, "beard_curl": beard_curl, "beard_curl_short": beard_curl_short,
        "cap_socket": cap_socket,
        "eye_socket": eye_socket, "eye_calm": eye_calm, "eye_glint": eye_glint, "eye_brow": eye_brow, "eye_glow": eye_glow,
        "candle_body": candle_body, "candle_wick": candle_wick,
        "flame_in": flame_in, "flame_out": flame_out,
        "upper_arm": upper_arm, "elbow": elbow, "forearm": forearm, "hand": hand,
        "thigh": thigh, "knee": knee, "shin": shin,
        "backpack": backpack, "whip_handle": whip_handle,
        "flail_chain_link": flail_chain_link, "flail_ball": flail_ball,
        "flail_band": flail_band, "flail_spike": flail_spike, "flail_fire": flail_fire,
        "psychic_ghost": psychic_ghost, "psychic_spark": psychic_spark,
        "psychic_smoke": psychic_smoke, "disco_facet": disco_facet,
        "disco_crystal": disco_crystal, "psychic_ring_seg": psychic_ring_seg,
        "wreath_seg": wreath_seg, "wreath_thorn": wreath_thorn,
        "whip_cord_thick": whip_cord_thick, "whip_cord_mid": whip_cord_mid,
        "whip_cord_thin": whip_cord_thin, "whip_shard": whip_shard, "whip_seg_link": whip_seg_link,
        "deer_body": deer_body, "deer_neck": deer_neck, "deer_head": deer_head,
        "deer_chest": deer_chest, "deer_tail": deer_tail,
        "deer_leg": deer_leg, "deer_antler": deer_antler, "deer_tine": deer_tine,
        "deer_nose": deer_nose, "deer_eye": deer_eye, "deer_eye_wisp": deer_eye_wisp, "deer_bell": deer_bell,
        "palm_stick": palm_stick, "stick_knob": stick_knob,
        "present_sack": present_sack, "gift_box": gift_box,
        "teddy_head": teddy_head, "teddy_ear": teddy_ear, "teddy_snout": teddy_snout,
        "teddy_eye": teddy_eye, "teddy_nose": teddy_nose,
        "teddy_spring": teddy_spring,
    }


# ---------------------------------------------------------------------------
# Shared Helpers (Candle Frenzy State + Whip Pose + Sack Pose)
# ---------------------------------------------------------------------------

def _update_frenzy(actor: dict, dt_hint: float = 1.0 / 30.0) -> bool:
    if actor is None:
        return False
    if actor.get("force_frenzy", False):
        actor["frenzied"] = True
        return True
    ct = float(actor.get("combat_time", 0.0)) + dt_hint
    actor["combat_time"] = ct
    if ct >= 7.0 or (actor.get("hp", 100) < actor.get("max_hp", 100) * 0.68):
        actor["frenzied"] = True
    return bool(actor.get("frenzied", False))


def eval_candle_whip_pose(state: str, u: float, wph: float, t: float) -> tuple:
    """Returns (Pose, py_off, step_d, hit_bone) for the Whip + Reindeer Candle-Wraith."""
    pose = Pose()
    py_off = 0.56
    step_d = 0.0
    hit_bone = None

    if state == "CREEP_WALK":
        # Eerie slow gliding Slenderman creep
        s = float(np.sin(wph * 0.65))
        py_off = 0.55 + abs(s) * 0.015
        pose.foot_lunge = True
        pose.torso_lean = 0.06 + s * 0.025
        pose.torso_twist = -0.10 + s * 0.06
        pose.rag_roll = s * 0.04
        pose.head_yaw = -pose.torso_twist * 0.8 + float(np.sin(t * 2.1)) * 0.06
        pose.head_pitch = 0.05
        pose.leg_l_ang, pose.leg_r_ang = -s * 0.18, s * 0.18
        pose.knee_l_ang, pose.knee_r_ang = 0.14, 0.14
        pose.arm_r = ArmPose(mode="fk", swing=0.68 + s * 0.05, yaw=-0.12, roll=0.06, elbow=0.28)
        pose.arm_l = ArmPose(mode="fk", swing=0.74 - s * 0.04, yaw=0.10, roll=-0.05, elbow=0.22)
        return pose, py_off, step_d, hit_bone

    if state == "FLAIL_HELI_SWEEP":
        # Overhead helicopter spin windup -> low ground-scraping wide flail sweep!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.38, -0.18, 0.0), (0.56, 0.72, 2.2), (0.76, 0.82, 0.0), (1.00, 0.58, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.36, -0.16, 0.0), (0.56, 0.36, 0.0), (1.00, 0.06, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.38, -0.88, 0.0), (0.58, 0.86, 0.0), (0.76, 0.55, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.78
        pose.leg_l_ang, pose.leg_r_ang = -0.26, 0.28
        pose.knee_l_ang, pose.knee_r_ang = 0.30, 0.24
        # Right arm raised high overhead during helicopter spin (0->0.40), then drops low to whip-sweep!
        spin_sw = float(np.sin(u * 26.0)) * 0.16 if u < 0.40 else 0.0
        sw_r = heval(u, [(0.00, 0.68, 0.0), (0.14, -2.10, 0.0), (0.38, -2.05, 0.0), (0.54, -0.18, 0.0), (0.72, -0.12, 0.0), (1.00, 0.68, 0.0)]) + spin_sw
        yw_r = heval(u, [(0.00, -0.12, 0.0), (0.38, -1.05, 0.0), (0.58, 0.92, 0.0), (0.74, 0.68, 0.0), (1.00, -0.12, 0.0)])
        el_r = heval(u, [(0.00, 0.28, 0.0), (0.38, 0.55, 0.0), (0.54, 0.08, 0.0), (1.00, 0.28, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=yw_r, roll=0.22, elbow=el_r)
        pose.arm_l = ArmPose(mode="fk", swing=0.68, yaw=0.26, roll=-0.22, elbow=0.32)
        if 0.44 <= u <= 0.72:
            hit_bone = "flail"
        return pose, py_off, step_d, hit_bone

    if state == "FLAIL_WRECKING_SLAM":
        # 1.5 full vertical windmill revolutions -> slow-mo apex hang -> crushing wrecking-ball slam!
        pose.foot_lunge = True
        chg = float(np.sin(t * 72.0)) * (1.0 if 0.36 <= u <= 0.48 else 0.0)
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.46, -0.24, 0.0), (0.60, 0.92, 2.8), (0.76, 1.04, 0.0), (1.00, 0.78, 0.0)])
        py_off = heval(u, [(0.00, 0.56, 0.0), (0.44, 0.62, 0.0), (0.60, 0.46, 0.0), (1.00, 0.56, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.44, -0.24, 0.0), (0.60, 0.52, 0.0), (0.76, 0.42, 0.0), (1.00, 0.06, 0.0)]) + 0.03 * chg
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.44, -0.48, 0.0), (0.60, 0.42, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.76
        pose.leg_l_ang, pose.leg_r_ang = -0.34, 0.36
        pose.knee_l_ang, pose.knee_r_ang = 0.42, 0.30
        # Wrist/arm pumps in rhythm with the vertical windmill spin (0->0.44), pauses at top, then slams!
        wm_pump = float(np.sin(u * 19.0)) * 0.25 if u < 0.42 else 0.0
        sw_r = heval(u, [(0.00, 0.68, 0.0), (0.20, -1.65, 0.0), (0.46, -2.28, 0.0), (0.58, 0.06, 0.0), (0.74, 0.10, 0.0), (1.00, 0.68, 0.0)]) + wm_pump + 0.04 * chg
        el_r = heval(u, [(0.00, 0.28, 0.0), (0.46, 0.60, 0.0), (0.58, 0.04, 0.0), (1.00, 0.28, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.10, roll=0.14, elbow=el_r)
        pose.arm_l = ArmPose(mode="fk", swing=0.72, yaw=0.22, roll=-0.26, elbow=0.36)
        if 0.50 <= u <= 0.68:
            hit_bone = "flail"
        return pose, py_off, step_d, hit_bone

    if state == "DISCO_SHOWER":
        # Raises right hand like a conductor while the spiked ornament levitates, smokes, sparkles like a disco ball, and rains pastel-purple crystals!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.26, -0.18, 0.0), (0.80, -0.10, 0.0), (1.00, 0.00, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.26, -0.18, 0.0), (0.80, -0.14, 0.0), (1.00, 0.06, 0.0)])
        pose.torso_twist = float(np.sin(u * 12.0)) * 0.14
        pose.head_pitch = heval(u, [(0.00, 0.05, 0.0), (0.24, -0.45, 0.0), (0.82, -0.42, 0.0), (1.00, 0.05, 0.0)])
        pose.leg_l_ang, pose.leg_r_ang = -0.16, 0.18
        pose.knee_l_ang, pose.knee_r_ang = 0.18, 0.18
        sw_r = heval(u, [(0.00, 0.68, 0.0), (0.22, -2.25, 0.0), (0.82, -2.18, 0.0), (1.00, 0.68, 0.0)])
        sw_l = heval(u, [(0.00, 0.74, 0.0), (0.26, -0.55, 0.0), (0.80, -0.50, 0.0), (1.00, 0.74, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.12, roll=0.18, elbow=0.14)
        pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=0.32, roll=-0.32, elbow=0.35)
        if 0.40 <= u <= 0.82:
            hit_bone = "disco"
        return pose, py_off, step_d, hit_bone

    if state == "ANCHOR_YANK":
        # Hurls ball WAY forward into dirt -> brief crouch-charge -> MELEE FOX/FALCO SIDE-B BLINK-SPEED HORIZONTAL TORPEDO DASH!
        pose.foot_lunge = True
        step_d = heval(u, [
            (0.00, 0.00, 0.0), (0.26, -0.18, 0.0), (0.46, -0.15, 0.0),
            (0.58, 4.35, 32.0), (0.70, 4.50, 0.0), (1.00, 4.25, 0.0),
        ])
        # Rises off ground and snaps 100% DEAD-PARALLEL to the ground via pelvis_pitch = +1.55 (89 deg)!
        py_off = heval(u, [
            (0.00, 0.56, 0.0), (0.44, 0.48, 0.0), (0.50, 0.72, 0.0),
            (0.64, 0.72, 0.0), (0.76, 0.52, 0.0), (1.00, 0.56, 0.0),
        ])
        pose.pelvis_pitch = heval(u, [
            (0.00, 0.00, 0.0), (0.44, 0.00, 0.0), (0.49, 1.55, 0.0),
            (0.64, 1.55, 0.0), (0.78, 0.00, 0.0), (1.00, 0.00, 0.0),
        ])
        # Keep torso_lean = 0 during the dash so his ENTIRE pewter column is a rigid horizontal missile!
        pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.24, 0.30, 0.0), (0.46, 0.00, 0.0), (0.74, 0.00, 0.0), (1.00, 0.06, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.26, 0.45, 0.0), (0.46, 0.00, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = 0.0
        pose.head_pitch = 0.0
        pose.leg_l_ang, pose.leg_r_ang = (0.0, 0.0) if 0.46 <= u <= 0.74 else (-0.22, 0.24)
        pose.knee_l_ang, pose.knee_r_ang = (0.05, 0.05) if 0.46 <= u <= 0.74 else (0.26, 0.22)
        # Right arm locked straight ahead along the taut chain; left arm pinned straight back like a jet fin!
        sw_r = heval(u, [(0.00, 0.68, 0.0), (0.24, -0.85, 0.0), (0.46, -2.25, 0.0), (0.66, -2.25, 0.0), (1.00, 0.68, 0.0)])
        sw_l = heval(u, [(0.00, 0.74, 0.0), (0.46, 0.85, 0.0), (0.66, 0.85, 0.0), (1.00, 0.74, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=0.0, roll=0.02, elbow=0.02)
        pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=0.08, roll=-0.08, elbow=0.05)
        if 0.48 <= u <= 0.70:
            hit_bone = "anchor"
        return pose, py_off, step_d, hit_bone

    if state == "NEWTON_CRADLE":
        # Swings ball out -> 2 ghostly purple phantom balls materialize beside it -> CLACK CLACK -> far phantom rockets past chain reach!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.26, -0.14, 0.0), (0.42, 0.35, 1.4), (0.80, 0.42, 0.0), (1.00, 0.30, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.26, -0.10, 0.0), (0.42, 0.24, 0.0), (1.00, 0.06, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.24, -0.68, 0.0), (0.42, 0.48, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.8
        pose.leg_l_ang, pose.leg_r_ang = -0.22, 0.24
        pose.knee_l_ang, pose.knee_r_ang = 0.24, 0.20
        sw_r = heval(u, [(0.00, 0.68, 0.0), (0.24, 0.15, 0.0), (0.40, -0.78, 0.0), (0.78, -0.72, 0.0), (1.00, 0.68, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.05, roll=0.10, elbow=0.10)
        pose.arm_l = ArmPose(mode="fk", swing=0.65, yaw=0.25, roll=-0.22, elbow=0.32)
        if 0.56 <= u <= 0.82:
            hit_bone = "cradle"
        return pose, py_off, step_d, hit_bone

    if state == "CLOCK_PENDULUM":
        # Freezes ramrod-straight like a pewter grandfather clock while the flail swings in 3 accelerating pendulum arcs -> upward launch!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.64, 0.18, 0.0), (0.78, 0.68, 2.2), (1.00, 0.52, 0.0)])
        # Eerie rigid statue posture with subtle metronome tick-tock tilt!
        tick_roll = float(np.sin(u * 18.0)) * 0.07 if u < 0.68 else 0.0
        pose.torso_lean = heval(u, [(0.00, 0.02, 0.0), (0.66, 0.02, 0.0), (0.78, -0.24, 0.0), (1.00, 0.06, 0.0)])
        pose.rag_roll = tick_roll
        pose.torso_twist = 0.0
        pose.leg_l_ang, pose.leg_r_ang = -0.06, 0.06
        pose.knee_l_ang, pose.knee_r_ang = 0.08, 0.08
        sw_r = heval(u, [(0.00, 0.68, 0.0), (0.16, -0.52, 0.0), (0.66, -0.52, 0.0), (0.78, -2.05, 0.0), (1.00, 0.68, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.06, roll=0.06, elbow=0.08)
        pose.arm_l = ArmPose(mode="fk", swing=0.82, yaw=0.08, roll=-0.05, elbow=0.14)
        if 0.24 <= u <= 0.82:
            hit_bone = "flail"
        return pose, py_off, step_d, hit_bone

    if state == "DEER_ORBIT":
        # Plants feet and whips the chain wide while his silver reindeer leaps up and rides/orbits atop the spinning ornament!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.28, 0.18, 0.0), (0.78, 0.36, 0.0), (1.00, 0.25, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.28, 0.16, 0.0), (0.78, 0.16, 0.0), (1.00, 0.06, 0.0)])
        pose.torso_twist = float(np.sin(u * 22.0)) * 0.32 if 0.22 <= u <= 0.80 else -0.10
        pose.head_yaw = -pose.torso_twist * 0.75
        pose.leg_l_ang, pose.leg_r_ang = -0.24, 0.26
        pose.knee_l_ang, pose.knee_r_ang = 0.26, 0.22
        sw_r = heval(u, [(0.00, 0.68, 0.0), (0.22, -0.95, 0.0), (0.78, -0.92, 0.0), (1.00, 0.68, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=float(np.cos(u * 22.0)) * 0.35 if 0.22 <= u <= 0.80 else -0.10, roll=0.18, elbow=0.16)
        pose.arm_l = ArmPose(mode="fk", swing=0.45, yaw=0.35, roll=-0.35, elbow=0.42)
        if 0.28 <= u <= 0.78:
            hit_bone = "flail"
        return pose, py_off, step_d, hit_bone

    if state == "WREATH_BOOMERANG":
        # Aristocratic side-arm hurl of the spinning Pewter Wreath-Chakram! Glides forward to catch it!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.22, -0.16, 0.0), (0.34, 0.42, 1.4), (0.82, 0.78, 0.0), (1.00, 0.62, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.22, -0.06, 0.0), (0.34, 0.24, 0.0), (0.80, 0.14, 0.0), (1.00, 0.06, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.22, 0.85, 0.0), (0.34, -0.78, 0.0), (0.76, -0.25, 0.0), (0.86, 0.18, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.82
        pose.leg_l_ang, pose.leg_r_ang = -0.22, 0.24
        pose.knee_l_ang, pose.knee_r_ang = 0.24, 0.20
        # Left arm winds across chest -> flings wreath out -> holds open to catch on return!
        sw_l = heval(u, [(0.00, 0.74, 0.0), (0.22, -0.35, 0.0), (0.34, -0.68, 0.0), (0.76, -0.52, 0.0), (0.88, 0.15, 0.0), (1.00, 0.74, 0.0)])
        yw_l = heval(u, [(0.00, 0.10, 0.0), (0.22, 1.15, 0.0), (0.34, -0.88, 0.0), (0.78, -0.22, 0.0), (1.00, 0.10, 0.0)])
        el_l = heval(u, [(0.00, 0.22, 0.0), (0.22, 1.15, 0.0), (0.34, 0.06, 0.0), (0.78, 0.18, 0.0), (1.00, 0.22, 0.0)])
        pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=yw_l, roll=-0.22, elbow=el_l)
        pose.arm_r = ArmPose(mode="fk", swing=0.72, yaw=-0.18, roll=0.14, elbow=0.28)
        if 0.28 <= u <= 0.78:
            hit_bone = "wreath"
        return pose, py_off, step_d, hit_bone

    if state == "WHIP_CRACK":
        # Belmont horizontal whip crack: aristocratic draw-back -> 3-frame explosive horizontal lash!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.30, -0.16, 0.0), (0.42, 0.52, 2.2), (0.60, 0.58, 0.0), (1.00, 0.42, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.30, -0.08, 0.0), (0.42, 0.28, 0.0), (1.00, 0.06, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.30, -0.78, 0.0), (0.42, 0.62, 0.0), (0.62, 0.48, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.80
        pose.leg_l_ang, pose.leg_r_ang = -0.22, 0.24
        pose.knee_l_ang, pose.knee_r_ang = 0.28, 0.20
        sw_r = heval(u, [(0.00, 0.68, 0.0), (0.30, 0.20, 0.0), (0.40, -0.68, 0.0), (0.58, -0.55, 0.0), (1.00, 0.68, 0.0)])
        yw_r = heval(u, [(0.00, -0.12, 0.0), (0.30, -0.95, 0.0), (0.40, 0.55, 0.0), (0.60, 0.45, 0.0), (1.00, -0.12, 0.0)])
        el_r = heval(u, [(0.00, 0.28, 0.0), (0.30, 1.35, 0.0), (0.40, 0.06, 0.0), (0.60, 0.12, 0.0), (1.00, 0.28, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=yw_r, roll=0.18, elbow=el_r, wrist_pitch=0.15)
        pose.arm_l = ArmPose(mode="fk", swing=0.72, yaw=0.25, roll=-0.22, elbow=0.35)
        if 0.34 <= u <= 0.56:
            hit_bone = "whip"
        return pose, py_off, step_d, hit_bone

    if state == "IVY_SHATTER_SWEEP":
        # SoulCalibur Ivy segmented whip-blade explosion: raises arm high, explodes whip into floating blades sweeping wide!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.34, -0.22, 0.0), (0.50, 0.68, 2.0), (0.72, 0.78, 0.0), (1.00, 0.58, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.34, -0.14, 0.0), (0.52, 0.34, 0.0), (1.00, 0.06, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.34, -0.95, 0.0), (0.54, 0.85, 0.0), (0.74, 0.62, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.75
        pose.leg_l_ang, pose.leg_r_ang = -0.26, 0.28
        pose.knee_l_ang, pose.knee_r_ang = 0.32, 0.22
        sw_r = heval(u, [(0.00, 0.68, 0.0), (0.34, -1.35, 0.0), (0.52, -0.45, 0.0), (0.68, -0.35, 0.0), (1.00, 0.68, 0.0)])
        yw_r = heval(u, [(0.00, -0.12, 0.0), (0.34, -1.15, 0.0), (0.54, 0.92, 0.0), (0.72, 0.72, 0.0), (1.00, -0.12, 0.0)])
        el_r = heval(u, [(0.00, 0.28, 0.0), (0.34, 0.85, 0.0), (0.52, 0.05, 0.0), (1.00, 0.28, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=yw_r, roll=0.28, elbow=el_r)
        pose.arm_l = ArmPose(mode="fk", swing=0.45, yaw=0.35, roll=-0.42, elbow=0.45)
        if 0.38 <= u <= 0.66:
            hit_bone = "whip"
        return pose, py_off, step_d, hit_bone

    if state == "BELMONT_SLAM":
        # Castlevania overhead vertical whip-crack slam straight into the dirt!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.38, -0.24, 0.0), (0.52, 0.78, 2.4), (0.68, 0.85, 0.0), (1.00, 0.65, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.38, -0.24, 0.0), (0.52, 0.48, 0.0), (0.70, 0.38, 0.0), (1.00, 0.06, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.38, -0.45, 0.0), (0.52, 0.32, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.75
        pose.leg_l_ang, pose.leg_r_ang = -0.32, 0.34
        pose.knee_l_ang, pose.knee_r_ang = 0.38, 0.26
        sw_r = heval(u, [(0.00, 0.68, 0.0), (0.38, -2.05, 0.0), (0.50, -0.15, 0.0), (0.68, -0.10, 0.0), (1.00, 0.68, 0.0)])
        el_r = heval(u, [(0.00, 0.28, 0.0), (0.38, 0.72, 0.0), (0.50, 0.04, 0.0), (1.00, 0.28, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.06, roll=0.10, elbow=el_r)
        pose.arm_l = ArmPose(mode="fk", swing=0.65, yaw=0.22, roll=-0.28, elbow=0.40)
        if 0.42 <= u <= 0.62:
            hit_bone = "whip"
        return pose, py_off, step_d, hit_bone

    # FLINCH
    pose.foot_lunge = True
    step_d = heval(u, [(0.00, 0.0, 0.0), (0.28, -0.45, 0.0), (1.00, -0.35, 0.0)])
    pose.torso_lean = heval(u, [(0.00, 0.05, 0.0), (0.26, -0.38, 0.0), (1.00, 0.06, 0.0)])
    pose.torso_twist = heval(u, [(0.00, 0.0, 0.0), (0.26, 0.42, 0.0), (1.00, 0.0, 0.0)])
    pose.arm_r = ArmPose(mode="fk", swing=0.25, yaw=-0.35, roll=0.35, elbow=0.65)
    pose.arm_l = ArmPose(mode="fk", swing=0.35, yaw=0.35, roll=-0.35, elbow=0.65)
    return pose, py_off, step_d, hit_bone


def eval_candle_sack_pose(state: str, u: float, wph: float, t: float) -> tuple:
    """Returns (Pose, py_off, step_d, hit_bone) for the Fast-Palmed-Stick & Slow-Present-Bag Twin."""
    pose = Pose()
    py_off = 0.56
    step_d = 0.0
    hit_bone = None

    if state == "CREEP_WALK":
        # Slow gliding Slenderman creep: right open palm eerily cups the bottom of the tall vertical stick; left drags heavy sack!
        s = float(np.sin(wph * 0.62))
        py_off = 0.55 + abs(s) * 0.014
        pose.foot_lunge = True
        pose.torso_lean = 0.07 + s * 0.025
        pose.torso_twist = -0.10 + s * 0.05
        pose.rag_roll = -0.06 + s * 0.04  # Slightly weighed down on left by the heavy present sack!
        pose.head_yaw = -pose.torso_twist * 0.8 + float(np.sin(t * 1.9)) * 0.06
        pose.leg_l_ang, pose.leg_r_ang = -s * 0.16, s * 0.16
        pose.knee_l_ang, pose.knee_r_ang = 0.14, 0.14
        # Right hand held low & open, weirdly cupping the very bottom of the vertical stick!
        pose.arm_r = ArmPose(mode="fk", swing=0.62 + s * 0.04, yaw=-0.10, roll=0.06, elbow=0.35)
        pose.arm_l = ArmPose(mode="fk", swing=0.82 - s * 0.05, yaw=0.14, roll=-0.10, elbow=0.12)
        return pose, py_off, step_d, hit_bone

    if state == "PALM_FLICK":
        # Sister Friede / Pontiff Sulyvahn LIGHTNING-FAST offhand flick!
        # Open palm pushes the bottom of the stick straight out in 3 frames!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.20, -0.14, 0.0), (0.30, 0.85, 4.0), (0.46, 0.94, 0.0), (1.00, 0.65, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.07, 0.0), (0.20, 0.02, 0.0), (0.30, 0.34, 0.0), (1.00, 0.07, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.20, -0.52, 0.0), (0.30, 0.52, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.82
        pose.leg_l_ang, pose.leg_r_ang = -0.26, 0.28
        pose.knee_l_ang, pose.knee_r_ang = 0.30, 0.22
        sw_r = heval(u, [(0.00, 0.62, 0.0), (0.20, 0.72, 0.0), (0.28, -0.78, 0.0), (0.46, -0.68, 0.0), (1.00, 0.62, 0.0)])
        el_r = heval(u, [(0.00, 0.35, 0.0), (0.20, 1.35, 0.0), (0.28, 0.04, 0.0), (0.46, 0.08, 0.0), (1.00, 0.35, 0.0)])
        tz_r = heval(u, [(0.00, 0.00, 0.0), (0.28, 0.12, 0.0), (0.46, 0.10, 0.0), (1.00, 0.00, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.05, roll=0.05, elbow=el_r, thrust_z=tz_r)
        pose.arm_l = ArmPose(mode="fk", swing=0.84, yaw=0.18, roll=-0.12, elbow=0.14)
        if 0.24 <= u <= 0.44:
            hit_bone = "stick"
        return pose, py_off, step_d, hit_bone

    if state == "WAITER_SPIN":
        # Surreal Waiter's Spin-Tray: raises flat open palm and whirls the horizontal stick like a helicopter rotor!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.22, -0.10, 0.0), (0.68, 0.95, 1.6), (1.00, 0.78, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.07, 0.0), (0.26, 0.22, 0.0), (0.72, 0.26, 0.0), (1.00, 0.07, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.26, -0.28, 0.0), (0.72, 0.35, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.80
        pose.leg_l_ang, pose.leg_r_ang = -0.22, 0.24
        pose.knee_l_ang, pose.knee_r_ang = 0.26, 0.20
        wob = float(np.sin(u * 36.0)) * 0.06 if 0.26 <= u <= 0.74 else 0.0
        sw_r = heval(u, [(0.00, 0.62, 0.0), (0.24, -0.68, 0.0), (0.74, -0.66, 0.0), (1.00, 0.62, 0.0)]) + wob
        el_r = heval(u, [(0.00, 0.35, 0.0), (0.24, 0.24, 0.0), (0.74, 0.22, 0.0), (1.00, 0.35, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.04, roll=0.04, elbow=el_r, thrust_z=0.14 if 0.26 <= u <= 0.74 else 0.0)
        pose.arm_l = ArmPose(mode="fk", swing=0.82, yaw=0.24, roll=-0.16, elbow=0.18)
        if 0.28 <= u <= 0.72:
            hit_bone = "stick"
        return pose, py_off, step_d, hit_bone

    if state == "TEDDY_JACKBOX":
        # Surreal Teddy Jack-in-the-Box: aims present sack forward -> pewter teddy shoots out on an elastic spring!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.30, -0.24, 0.0), (0.42, 0.45, 2.2), (0.64, 0.52, 0.0), (1.00, 0.35, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.07, 0.0), (0.30, -0.14, 0.0), (0.44, 0.32, 0.0), (0.66, 0.28, 0.0), (1.00, 0.07, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.30, 0.52, 0.0), (0.44, -0.32, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.80
        pose.leg_l_ang, pose.leg_r_ang = -0.26, 0.28
        pose.knee_l_ang, pose.knee_r_ang = 0.30, 0.24
        # Left arm heaves sack up to chest height and aims it straight forward!
        sw_l = heval(u, [(0.00, 0.82, 0.0), (0.30, -0.25, 0.0), (0.40, -0.82, 0.0), (0.66, -0.78, 0.0), (1.00, 0.82, 0.0)])
        el_l = heval(u, [(0.00, 0.12, 0.0), (0.30, 0.95, 0.0), (0.40, 0.14, 0.0), (0.66, 0.18, 0.0), (1.00, 0.12, 0.0)])
        pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=0.06, roll=-0.08, elbow=el_l, thrust_z=0.14 if 0.34 <= u <= 0.64 else 0.0)
        pose.arm_r = ArmPose(mode="fk", swing=0.62, yaw=-0.22, roll=0.14, elbow=0.40)
        if 0.36 <= u <= 0.62:
            hit_bone = "teddy"
        return pose, py_off, step_d, hit_bone

    if state == "STILT_TOPPLE":
        # Surreal Sakurai Rocket Tenderizer: crouches -> blasts vertically like a rocket -> hangs at apex -> slams down 2x via elastic bounce using his pewter base as a meat tenderizer!
        pose.foot_lunge = True
        step_d = heval(u, [
            (0.00, 0.00, 0.0), (0.16, 0.00, 0.0), (0.38, 0.75, 2.0),
            (0.54, 1.35, 2.4), (0.66, 1.75, 2.0), (0.76, 2.05, 0.0), (1.00, 1.85, 0.0),
        ])
        # Dramatic Sakurai acceleration: squash (0.16) -> explosive vertical rocket (0.34) -> apex hang (0.44) -> SLAM #1 (0.54) -> bounce (0.66) -> SLAM #2 (0.76)!
        py_off = heval(u, [
            (0.00, 0.56, 0.0),
            (0.16, 0.38, 0.0),
            (0.32, 2.35, 8.0),
            (0.42, 2.45, 0.0),
            (0.54, 0.38, -18.0),
            (0.58, 0.44, 4.0),
            (0.66, 1.32, 0.0),
            (0.76, 0.36, -15.0),
            (0.84, 0.42, 0.0),
            (1.00, 0.56, 0.0),
        ])
        # Ramrod-straight pewter missile posture on launch & slams; slight impact crunch on landings!
        pose.torso_lean = heval(u, [
            (0.00, 0.07, 0.0), (0.16, 0.24, 0.0), (0.30, -0.04, 0.0), (0.46, 0.04, 0.0),
            (0.54, 0.16, 0.0), (0.66, -0.02, 0.0), (0.76, 0.20, 0.0), (1.00, 0.07, 0.0),
        ])
        pose.torso_twist = 0.0
        pose.head_yaw = 0.0
        pose.leg_l_ang, pose.leg_r_ang = (0.0, 0.0) if 0.18 <= u <= 0.80 else (-0.18, 0.18)
        pose.knee_l_ang, pose.knee_r_ang = (0.42, 0.42) if (u < 0.18 or (0.52 <= u <= 0.58) or (0.74 <= u <= 0.84)) else (0.06, 0.06)
        # Arms pinned cleanly at sides like rocket fins while keeping stick balanced straight up on his right palm!
        sw_r = heval(u, [(0.00, 0.62, 0.0), (0.16, 0.82, 0.0), (0.34, 0.92, 0.0), (0.78, 0.88, 0.0), (1.00, 0.62, 0.0)])
        sw_l = heval(u, [(0.00, 0.82, 0.0), (0.16, 0.94, 0.0), (0.34, 0.98, 0.0), (0.78, 0.92, 0.0), (1.00, 0.82, 0.0)])
        pose.arm_r = ArmPose(mode="fk", swing=sw_r, yaw=-0.06, roll=0.06, elbow=0.14)
        pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=0.08, roll=-0.06, elbow=0.10)
        if (0.48 <= u <= 0.60) or (0.70 <= u <= 0.82):
            hit_bone = "base"
        return pose, py_off, step_d, hit_bone

    if state == "SACK_SLAM":
        # Dedede / Smough SLOW, CRUSHING delayed overhead Present-Bag Slam (roll-catches early dodges!)
        pose.foot_lunge = True
        chg = float(np.sin(t * 74.0)) * (1.0 if 0.24 <= u <= 0.46 else 0.0)
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.44, -0.25, 0.0), (0.56, 1.05, 3.2), (0.72, 1.18, 0.0), (1.00, 0.92, 0.0)])
        py_off = heval(u, [(0.00, 0.56, 0.0), (0.42, 0.62, 0.0), (0.56, 0.44, 0.0), (1.00, 0.56, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.07, 0.0), (0.44, -0.28, 0.0), (0.56, 0.62, 0.0), (0.74, 0.52, 0.0), (1.00, 0.07, 0.0)]) + 0.03 * chg
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.44, 0.62, 0.0), (0.56, -0.48, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.72
        pose.leg_l_ang, pose.leg_r_ang = -0.35, 0.38
        pose.knee_l_ang, pose.knee_r_ang = 0.46, 0.34
        # Left arm heaves heavy present sack WAY overhead -> holds delayed hang-time -> CRUSHES down!
        sw_l = heval(u, [(0.00, 0.82, 0.0), (0.44, -2.18, 0.0), (0.54, 0.08, 0.0), (0.72, 0.14, 0.0), (1.00, 0.82, 0.0)]) + 0.04 * chg
        el_l = heval(u, [(0.00, 0.12, 0.0), (0.44, 0.82, 0.0), (0.54, 0.06, 0.0), (1.00, 0.12, 0.0)])
        pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=0.14, roll=-0.12, elbow=el_l)
        pose.arm_r = ArmPose(mode="fk", swing=0.68, yaw=-0.22, roll=0.16, elbow=0.45)
        if 0.48 <= u <= 0.66:
            hit_bone = "sack"
        return pose, py_off, step_d, hit_bone

    if state == "SACK_SWEEP":
        # Wide dragging heavy present-bag haymaker sweep!
        pose.foot_lunge = True
        step_d = heval(u, [(0.00, 0.00, 0.0), (0.38, -0.18, 0.0), (0.56, 0.92, 2.4), (0.74, 1.04, 0.0), (1.00, 0.80, 0.0)])
        pose.torso_lean = heval(u, [(0.00, 0.07, 0.0), (0.38, 0.12, 0.0), (0.56, 0.42, 0.0), (1.00, 0.07, 0.0)])
        pose.torso_twist = heval(u, [(0.00, -0.10, 0.0), (0.38, 0.88, 0.0), (0.58, -0.82, 0.0), (1.00, -0.10, 0.0)])
        pose.head_yaw = -pose.torso_twist * 0.72
        pose.leg_l_ang, pose.leg_r_ang = -0.28, 0.30
        pose.knee_l_ang, pose.knee_r_ang = 0.36, 0.28
        sw_l = heval(u, [(0.00, 0.82, 0.0), (0.38, 0.35, 0.0), (0.56, -0.45, 0.0), (1.00, 0.82, 0.0)])
        yw_l = heval(u, [(0.00, 0.14, 0.0), (0.38, 1.15, 0.0), (0.58, -0.95, 0.0), (1.00, 0.14, 0.0)])
        pose.arm_l = ArmPose(mode="fk", swing=sw_l, yaw=yw_l, roll=-0.28, elbow=0.14)
        pose.arm_r = ArmPose(mode="fk", swing=0.65, yaw=-0.18, roll=0.14, elbow=0.40)
        if 0.42 <= u <= 0.64:
            hit_bone = "sack"
        return pose, py_off, step_d, hit_bone

    # FLINCH
    pose.foot_lunge = True
    step_d = heval(u, [(0.00, 0.0, 0.0), (0.28, -0.42, 0.0), (1.00, -0.34, 0.0)])
    pose.torso_lean = heval(u, [(0.00, 0.06, 0.0), (0.26, -0.36, 0.0), (1.00, 0.07, 0.0)])
    pose.arm_r = ArmPose(mode="fk", swing=0.30, yaw=-0.30, roll=0.30, elbow=0.60)
    pose.arm_l = ArmPose(mode="fk", swing=0.50, yaw=0.30, roll=-0.30, elbow=0.45)
    return pose, py_off, step_d, hit_bone


# ---------------------------------------------------------------------------
# Shared Base Renderer + Twin-Specific Gear (Exploding Ivy Whip & Cupped Stick/Sack)
# ---------------------------------------------------------------------------

def _draw_candle_body(draw_fn, joints: dict, meshes: dict, emissive: float, t: float, frenzied: bool) -> None:
    p_root = joints["pelvis"]
    u_torso = joints["torso"]
    h_root = joints["head"]
    f_flick = (0.14 + 0.08 * float(np.sin(t * 29.0))) if frenzied else 0.0
    em_b = emissive + f_flick * 0.45

    _stone = meshes.get("stone_tex")
    _sherpa = meshes.get("sherpa_tex")
    draw_fn(meshes["robe_lower"], p_root, tex=_stone, emissive=em_b)
    # 1. Glowing Carved Arcane Runes etched around the fluted stone pedestal (blazing HDR violet when frenzied!)
    rune_em = (1.65 + 0.65 * float(np.sin(t * 9.0))) if frenzied else (0.72 + 0.28 * float(np.sin(t * 3.5)))
    for ri in range(6):
        r_ang = (ri / 6.0) * 2.0 * np.pi + 0.35
        ry = -0.45 + (ri % 3) * 0.32
        rm = p_root @ mat4_rot_y(r_ang) @ mat4_translate(0.0, ry, 0.155)
        draw_fn(meshes["rune_sigil"], rm, emissive=rune_em, alpha=0.92)
    draw_fn(meshes["robe_hem"], p_root, tex=_stone, emissive=em_b)
    draw_fn(meshes["torso_upper"], u_torso, tex=_stone, emissive=em_b)
    draw_fn(meshes["coat_trim"], u_torso @ mat4_translate(0.0, 0.25, 0.145), tex=_stone, emissive=em_b)
    draw_fn(meshes["belt"], p_root, emissive=em_b)
    draw_fn(meshes["buckle"], p_root @ mat4_translate(0.0, 0.49, 0.155), emissive=em_b + 0.10)

    # Spindly Slenderman arms coated in weathered carved statue stone!
    def _stone_limb_draw(mesh, model, emissive=0.0, alpha=1.0, **kw):
        draw_fn(mesh, model, tex=_stone, emissive=emissive, alpha=alpha, **kw)
    draw_limbs(_stone_limb_draw, joints, meshes, emissive=em_b)

    # Gaunt carved statue head + Expressive Eyes + Cascading 7-Lock 3D Curly Beard + RED TAPER CANDLE!
    draw_fn(meshes["head"], h_root, tex=_stone, emissive=em_b)
    draw_fn(meshes["beard"], h_root @ mat4_translate(0.0, 0.02, 0.095), tex=_sherpa, emissive=em_b, fur="ham_curl")
    # 7 cascading corkscrew statue beard curls hanging down over the fur collar!
    for bi, (bx, by, bz, brx, brz, is_long) in enumerate((
        (0.0, 0.03, 0.115, 2.95, 0.0, True),
        (-0.042, 0.04, 0.108, 2.90, 0.22, True),
        (0.042, 0.04, 0.108, 2.90, -0.22, True),
        (-0.078, 0.05, 0.092, 2.82, 0.42, False),
        (0.078, 0.05, 0.092, 2.82, -0.42, False),
        (-0.024, 0.01, 0.122, 2.98, 0.10, True),
        (0.024, 0.01, 0.122, 2.98, -0.10, True),
    )):
        sw = float(np.sin(t * 4.5 + bi * 1.1)) * 0.06
        draw_fn(
            meshes["beard_curl" if is_long else "beard_curl_short"],
            h_root @ mat4_translate(bx, by, bz) @ mat4_rot_x(brx + sw) @ mat4_rot_z(brz),
            emissive=em_b,
        )
    # Dark Souls Hollow Burning Ember Eyes inside deep sockets + rising luminous wisps!
    for sx_e in (-0.044, 0.044):
        draw_fn(meshes["eye_socket"], h_root @ mat4_translate(sx_e, 0.125, 0.098), emissive=emissive)
        draw_fn(meshes["eye_brow"], h_root @ mat4_translate(sx_e, 0.156, 0.106) @ mat4_rot_z(-sx_e * 3.8), tex=_stone, emissive=em_b)
        if frenzied:
            draw_fn(meshes["eye_glow"], h_root @ mat4_translate(sx_e, 0.125, 0.112), emissive=2.65)
        else:
            draw_fn(meshes["eye_calm"], h_root @ mat4_translate(sx_e, 0.125, 0.110), emissive=1.75)
            draw_fn(meshes["eye_glint"], h_root @ mat4_translate(sx_e + 0.005, 0.131, 0.122), emissive=2.20)
        # Subtle smoldering ember wisp drifting upward from each eye socket
        for wi_e in range(2):
            wu = (t * (1.8 if frenzied else 1.1) + wi_e * 0.5 + (0.25 if sx_e > 0 else 0.0)) % 1.0
            wx_off = float(np.sin(t * 7.0 + wi_e * 2.3)) * 0.014 * wu
            draw_fn(
                meshes["deer_eye_wisp"],
                h_root @ mat4_translate(sx_e + wx_off, 0.128 + wu * 0.085, 0.116 - wu * 0.012) @ mat4_scale(1.0 - wu * 0.65, 1.0 - wu * 0.65, 1.0 - wu * 0.65),
                emissive=2.2 if frenzied else 1.55,
                alpha=0.75 * (1.0 - wu),
            )
    draw_fn(meshes["cap_socket"], h_root, tex=_stone, emissive=em_b)
    draw_fn(meshes["candle_body"], h_root, emissive=emissive + (0.32 if frenzied else 0.08))
    draw_fn(meshes["candle_wick"], h_root, emissive=emissive + (0.65 if frenzied else 0.05))

    # 2. Reddish Coral-Crimson Dripping Melted Wax Streams running down from the candle cap!
    wax_em = emissive + (0.28 if frenzied else 0.12)
    for wi, (wa, wsc) in enumerate(((0.15, 1.05), (1.15, 0.85), (-0.95, 1.18), (2.25, 0.92), (-2.15, 0.78))):
        w_pulse = 1.0 + 0.06 * float(np.sin(t * 3.0 + wi * 1.4))
        wm = h_root @ mat4_rot_y(wa) @ mat4_translate(0.0, 0.44, 0.105) @ mat4_scale(1.0, wsc * w_pulse, 1.0)
        draw_fn(meshes["wax_drip"], wm, emissive=wax_em, alpha=0.94)

    # 3. Orbiting Floating Pastel Stained-Glass Sentinel Shards hovering silently around his shoulders!
    shard_keys = ("relic_shard_p", "relic_shard_b", "relic_shard_g")
    orb_spd = 2.15 if frenzied else 0.72
    orb_rad = 0.44 if frenzied else 0.36
    for si in range(5):
        s_ang = t * orb_spd + (si / 5.0) * 2.0 * np.pi
        sy_bob = 0.86 + 0.12 * float(np.sin(t * 2.4 + si * 1.3))
        sm = (
            u_torso
            @ mat4_translate(float(np.cos(s_ang)) * orb_rad, sy_bob, float(np.sin(s_ang)) * orb_rad)
            @ mat4_rot_y(-s_ang + t * 1.8)
            @ mat4_rot_z(0.32 * float(np.sin(t * 2.0 + si)))
        )
        draw_fn(meshes[shard_keys[si % 3]], sm, emissive=(2.25 if frenzied else 1.25), alpha=0.88)

    if frenzied:
        # FRENZY IGNITION: flickering hot candle flame!
        fl_sy = 0.92 + 0.24 * float(np.sin(t * 38.0))
        fl_sx = 0.90 + 0.16 * float(np.cos(t * 31.0))
        fl_m = h_root @ mat4_translate(0.0, 0.80, 0.0) @ mat4_scale(fl_sx, fl_sy, fl_sx) @ mat4_translate(0.0, -0.80, 0.0)
        draw_fn(meshes["flame_out"], fl_m, emissive=1.85, alpha=0.86)
        draw_fn(meshes["flame_in"], fl_m, emissive=2.65)


def _draw_psychic_ring(draw_fn, meshes: dict, center: np.ndarray, radius: float, emissive: float, alpha: float, rot_x: float = 0.0, rot_y: float = 0.0) -> None:
    """Draws an expanding Mewtwo-style pastel-purple psychic shockwave ring."""
    if radius < 0.05 or alpha <= 0.02:
        return
    n_seg = 12
    rm = mat4_translate(float(center[0]), max(0.08, float(center[1])), float(center[2])) @ mat4_rot_y(rot_y) @ mat4_rot_x(rot_x)
    for si in range(n_seg):
        a0 = (si / float(n_seg)) * 2.0 * np.pi
        a1 = ((si + 1) / float(n_seg)) * 2.0 * np.pi
        p0 = (rm @ np.array([float(np.cos(a0)) * radius, 0.0, float(np.sin(a0)) * radius, 1.0], dtype=np.float32))[:3]
        p1 = (rm @ np.array([float(np.cos(a1)) * radius, 0.0, float(np.sin(a1)) * radius, 1.0], dtype=np.float32))[:3]
        draw_fn(meshes["psychic_ring_seg"], make_limb_mat(p0, p1, 1.0), emissive=emissive * 1.48, alpha=alpha)


def _eval_flail_ball_pos(st: str, u_val: float, t_val: float, base_w: np.ndarray, fwd_w: np.ndarray, right_w: np.ndarray, up_w: np.ndarray) -> np.ndarray:
    """Computes realistic constant-length 3D flail ball position for swings, windmill slams, and surreal moves."""
    u_c = max(0.0, min(1.0, float(u_val)))
    chain_r = 2.15
    if st == "FLAIL_HELI_SWEEP":
        if u_c < 0.42:
            # Tilted 3D elliptical overhead helicopter spin (dynamic wrist tilt, NOT a flat planet orbit!)
            rev_ang = (u_c / 0.42) * 4.5 * np.pi - 0.5
            tilt_y = 0.62 * float(np.sin(rev_ang + 0.4)) + 0.32 * float(np.cos(rev_ang * 0.5))
            pos = (
                base_w
                + fwd_w * (float(np.cos(rev_ang)) * chain_r * 0.92)
                + right_w * (float(np.sin(rev_ang)) * chain_r * 0.96)
                + up_w * tilt_y
            )
        elif u_c <= 0.78:
            # Diagonal swoop down into a wide, low, ground-scraping horizontal sweep!
            sw_u = (u_c - 0.42) / 0.36
            sw_ang = heval(sw_u, [(0.00, -2.15, 0.0), (0.36, -0.15, 5.8), (0.78, 1.90, 0.0), (1.00, 1.55, 0.0)])
            dip_y = heval(sw_u, [(0.00, 0.35, 0.0), (0.35, -0.88, 0.0), (0.78, -0.62, 0.0), (1.00, -0.45, 0.0)])
            pos = base_w + fwd_w * (float(np.cos(sw_ang)) * chain_r) + right_w * (float(np.sin(sw_ang)) * chain_r) + up_w * dip_y
        else:
            ret_u = (u_c - 0.78) / 0.22
            end_pos = base_w + fwd_w * (float(np.cos(1.55)) * chain_r) + right_w * (float(np.sin(1.55)) * chain_r) - up_w * 0.45
            hang_pos = base_w - up_w * 0.92 + right_w * 0.14
            pos = end_pos * (1.0 - ret_u) + hang_pos * ret_u
    elif st == "FLAIL_WRECKING_SLAM":
        # Realistic 1.5 full vertical windmill revolutions at constant chain length -> brief slow-mo apex -> crushing slam!
        if u_c < 0.46:
            # 1.5 vertical revolutions with slow-mo hang right at the top (0.38->0.46)!
            ang_p = heval(u_c, [(0.00, -1.55, 0.0), (0.18, 1.65, 16.0), (0.36, 4.95, 14.0), (0.46, 5.18, 0.5)])
            side_wob = 0.28 + 0.16 * float(np.sin(ang_p))
        elif u_c <= 0.60:
            # Explosive downward whip-slam!
            ang_p = heval(u_c, [(0.46, 5.18, 0.0), (0.58, 6.28 - 0.52, -10.5), (0.60, 6.28 - 0.52, 0.0)])
            side_wob = 0.12
        elif u_c <= 0.78:
            # Heavy ground bounce & settle
            ang_p = (6.28 - 0.52) + 0.16 * abs(float(np.sin((u_c - 0.60) / 0.18 * np.pi)))
            side_wob = 0.12
        else:
            ret_u = (u_c - 0.78) / 0.22
            ang_p = (6.28 - 0.52) * (1.0 - ret_u) + (6.28 - 1.55) * ret_u
            side_wob = 0.12
        pos = base_w + fwd_w * (float(np.cos(ang_p)) * chain_r) + up_w * (float(np.sin(ang_p)) * chain_r) + right_w * side_wob
    elif st == "DISCO_SHOWER":
        # Ball levitates up right above his crown/candle in clear view on a taut vertical chain!
        lift_y = heval(u_c, [(0.00, -0.88, 0.0), (0.24, 0.58, 0.0), (0.82, 0.65, 0.0), (1.00, -0.88, 0.0)])
        fwd_off = heval(u_c, [(0.00, 0.0, 0.0), (0.24, 1.05, 0.0), (0.82, 1.05, 0.0), (1.00, 0.0, 0.0)])
        bob = float(np.sin(t_val * 10.0)) * 0.08 if 0.24 <= u_c <= 0.82 else 0.0
        pos = base_w + fwd_w * fwd_off + up_w * (lift_y + bob)
    elif st == "ANCHOR_YANK":
        # Hurls ball WAY forward into dirt where it LOCKS stationary while his rigid horizontal body Fox-Illusion dashes to meet it!
        if u_c < 0.28:
            th_u = u_c / 0.28
            ang_t = -1.55 + th_u * 1.45
            pos = base_w + fwd_w * (float(np.cos(ang_t)) * 4.35) + up_w * (float(np.sin(ang_t)) * 1.15)
        elif u_c <= 0.80:
            # Anchor stays planted 4.50 units ahead while he blink-dashes across in 0.46->0.58!
            pull_prog = heval(u_c, [(0.28, 0.0, 0.0), (0.46, 0.0, 0.0), (0.58, 1.0, 0.0), (0.80, 1.0, 0.0)])
            dist_ahead = 4.50 * (1.0 - pull_prog) + 0.35 * pull_prog
            pos = base_w + fwd_w * dist_ahead - up_w * 0.95
        else:
            ret_u = (u_c - 0.80) / 0.20
            pos = base_w + fwd_w * (0.35 * (1.0 - ret_u)) - up_w * (0.95 * (1.0 - ret_u) + 0.88 * ret_u)
    elif st == "NEWTON_CRADLE":
        # Swings ball out to mid-distance and holds taut while 2 phantom purple balls clack & launch!
        if u_c < 0.36:
            sw_u = u_c / 0.36
            ang_n = heval(sw_u, [(0.00, -1.55, 0.0), (0.45, -2.10, 0.0), (1.00, 0.05, 0.0)])
            pos = base_w + fwd_w * (float(np.cos(ang_n)) * 1.65) + up_w * (float(np.sin(ang_n)) * 1.25)
        elif u_c <= 0.82:
            # Recoils slightly on the CLACK!
            clack_jolt = -0.22 * float(np.exp(-((u_c - 0.44) / 0.06) ** 2))
            pos = base_w + fwd_w * (1.65 + clack_jolt) + up_w * 0.05
        else:
            ret_u = (u_c - 0.82) / 0.18
            pos = base_w + fwd_w * (1.65 * (1.0 - ret_u)) + up_w * (0.05 * (1.0 - ret_u) - 0.88 * ret_u)
    elif st == "CLOCK_PENDULUM":
        # 3 accelerating hypnotic grandfather-clock pendulum sweeps across the dirt -> explosive upward uppercut launch!
        if u_c < 0.66:
            # Accelerating pendulum phase: slow -> medium -> fast!
            p_phase = (u_c / 0.66) ** 1.45 * 3.0 * np.pi
            amp = heval(u_c, [(0.00, 0.35, 0.0), (0.24, 1.15, 0.0), (0.66, 1.65, 0.0)])
            sw_x = float(np.sin(p_phase)) * amp
            sw_z = 0.85 + 0.55 * float(np.cos(p_phase)) ** 2
            sw_y = -1.15 + abs(float(np.sin(p_phase))) * 0.58
            pos = base_w + fwd_w * sw_z + right_w * sw_x + up_w * sw_y
        elif u_c <= 0.82:
            # Breaks free into a huge upward uppercut launch!
            lu = (u_c - 0.66) / 0.16
            ang_u = heval(lu, [(0.00, -0.55, 0.0), (0.65, 1.25, 0.0), (1.00, 1.10, 0.0)])
            pos = base_w + fwd_w * (float(np.cos(ang_u)) * chain_r) + up_w * (float(np.sin(ang_u)) * chain_r)
        else:
            ret_u = (u_c - 0.82) / 0.18
            end_p = base_w + fwd_w * (float(np.cos(1.10)) * chain_r) + up_w * (float(np.sin(1.10)) * chain_r)
            hang_p = base_w - up_w * 0.88 + right_w * 0.14
            pos = end_p * (1.0 - ret_u) + hang_p * ret_u
    elif st == "DEER_ORBIT":
        # Wide undulating 3D orbit around the Wraith while his silver reindeer rides atop the ball!
        if u_c < 0.20:
            su = u_c / 0.20
            pos = base_w + fwd_w * (su * chain_r) - up_w * (0.88 * (1.0 - su) + 0.25 * su)
        elif u_c <= 0.82:
            ou = (u_c - 0.20) / 0.62
            o_ang = ou * 4.0 * np.pi
            o_y = -0.25 + 0.55 * float(np.sin(o_ang * 1.5))
            pos = base_w + fwd_w * (float(np.cos(o_ang)) * chain_r) + right_w * (float(np.sin(o_ang)) * chain_r) + up_w * o_y
        else:
            ret_u = (u_c - 0.82) / 0.18
            pos = base_w + fwd_w * (chain_r * (1.0 - ret_u)) - up_w * (0.25 * (1.0 - ret_u) + 0.88 * ret_u)
    else:
        # Idle / Creep Walk / Wreath Throw: heavy spiked ornament hangs & gently sways at his right hip!
        sway_f = float(np.sin(t_val * 2.8)) * 0.14
        sway_r = float(np.cos(t_val * 2.2)) * 0.10
        pos = base_w - up_w * 0.88 + fwd_w * sway_f + right_w * (0.14 + sway_r)
    return np.array([float(pos[0]), max(0.20, float(pos[1])), float(pos[2])], dtype=np.float32)


def draw_candle_whip(draw_fn, joints: dict, meshes: dict, pose: Pose, emissive: float = 0.0, t: float = 0.0, actor: dict = None) -> None:
    """Draws the Spiked Ornament Flail + Pewter Wreath-Chakram + Silver Reindeer Familiar Candle-Wraith."""
    frenzied = _update_frenzy(actor)
    _draw_candle_body(draw_fn, joints, meshes, emissive, t, frenzied)

    u_torso = joints["torso"]
    p_root = joints["pelvis"]
    st = actor.get("state", "CREEP_WALK") if actor is not None else "CREEP_WALK"
    u_st = float(actor.get("u", 0.0)) if actor is not None else 0.0

    # Woven wicker backpack on his back (matches right reference candle holder!)
    draw_fn(meshes["backpack"], u_torso @ mat4_translate(0.0, 0.0, -0.145), emissive=emissive)

    # -----------------------------------------------------------------------
    # 1. RIGHT HAND: Spiked Pewter Ornament Flail + Mewtwo Psychic Trails & Surreal Moves!
    # -----------------------------------------------------------------------
    hr = joints["hand_r"]
    hl = joints["hand_l"]
    draw_fn(meshes["whip_handle"], hr, emissive=emissive)

    base_w = hr[:3, 3]
    right_w = p_root[:3, 0]
    up_w = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    # Horizontal facing forward vector (stays dead-horizontal even when pelvis_pitch == +pi/2!)
    _fc = np.cross(right_w, up_w)
    _fn = float(np.linalg.norm(_fc))
    fwd_w = (_fc / _fn).astype(np.float32) if _fn > 1e-4 else p_root[:3, 2]

    is_legacy_whip = st in ("WHIP_CRACK", "IVY_SHATTER_SWEEP", "BELMONT_SLAM")
    ball_pos = base_w - up_w * 0.88
    if not is_legacy_whip:
        ball_pos = _eval_flail_ball_pos(st, u_st, t, base_w, fwd_w, right_w, up_w)
        prev_pos = _eval_flail_ball_pos(st, max(0.0, u_st - 0.025), t - 0.03, base_w, fwd_w, right_w, up_w)
        vel_vec = ball_pos - prev_pos
        vel_mag = float(np.linalg.norm(vel_vec))

        # Draw 7 iron chain links with realistic centrifugal lag-bow (never looks like a stiff straight stick!)
        n_links = 7
        chain_pts = []
        lag_vec = (-vel_vec / max(0.05, vel_mag)) * min(0.38, vel_mag * 0.45) if vel_mag > 0.04 else np.zeros(3, dtype=np.float32)
        grav_sag = 0.04 if st in ("DISCO_SHOWER", "ANCHOR_YANK") else 0.10
        for li in range(n_links + 1):
            lf = li / float(n_links)
            bow = float(np.sin(lf * np.pi))
            lp = base_w * (1.0 - lf) + ball_pos * lf + lag_vec * bow - up_w * (grav_sag * bow)
            lp = np.array([float(lp[0]), max(0.14, float(lp[1])), float(lp[2])], dtype=np.float32)
            chain_pts.append(lp)
        for li in range(n_links):
            lm = make_limb_mat(chain_pts[li], chain_pts[li + 1], 1.0)
            draw_fn(meshes["flail_chain_link"], lm, emissive=emissive + (0.18 if frenzied else 0.04))

        # Mewtwo-style eerie pastel-purple psychic afterimage trail + orbiting purple spark motes on fast swings!
        is_swing_move = st in ("FLAIL_HELI_SWEEP", "FLAIL_WRECKING_SLAM", "CLOCK_PENDULUM", "DEER_ORBIT", "ANCHOR_YANK", "NEWTON_CRADLE")
        if is_swing_move and vel_mag > 0.08:
            for ti in range(1, 5):
                tu = u_st - ti * 0.026
                if tu <= 0.0:
                    continue
                tp = _eval_flail_ball_pos(st, tu, t - ti * 0.033, base_w, fwd_w, right_w, up_w)
                t_sc = max(0.35, 1.05 - ti * 0.17)
                t_alpha = max(0.10, 0.56 - ti * 0.11)
                draw_fn(meshes["psychic_ghost"], mat4_translate(float(tp[0]), float(tp[1]), float(tp[2])) @ mat4_scale(t_sc, t_sc, t_sc), emissive=1.15, alpha=t_alpha)
                # Orbiting purple psychic sparks trailing behind the flail!
                sp_off = right_w * (float(np.sin(t * 24.0 + ti * 1.9)) * 0.24) + up_w * (float(np.cos(t * 21.0 + ti * 2.3)) * 0.22)
                spp = tp + sp_off
                draw_fn(meshes["psychic_spark"], mat4_translate(float(spp[0]), max(0.10, float(spp[1])), float(spp[2])) @ mat4_rot_y(t * 15.0 + ti), emissive=1.45, alpha=t_alpha + 0.15)

        # Heavy spiked pewter ornament / smoking censer ball (with periodic eerie Mewtwo purple psychic pulse!)
        flail_active = (
            (st == "FLAIL_HELI_SWEEP" and 0.44 <= u_st <= 0.72)
            or (st == "FLAIL_WRECKING_SLAM" and 0.50 <= u_st <= 0.68)
            or (st == "CLOCK_PENDULUM" and 0.24 <= u_st <= 0.82)
            or (st == "DEER_ORBIT" and 0.28 <= u_st <= 0.78)
        )
        anchor_big = 1.78 if (st == "ANCHOR_YANK" and 0.26 <= u_st <= 0.78) else 1.0
        b_sc = (1.24 if flail_active else 1.0) * anchor_big
        spin_rate = 24.0 if st == "DISCO_SHOWER" else (12.0 if flail_active else 4.2)
        bm = mat4_translate(float(ball_pos[0]), float(ball_pos[1]), float(ball_pos[2])) @ mat4_rot_y(t * spin_rate) @ mat4_rot_x(t * spin_rate * 0.62) @ mat4_scale(b_sc, b_sc, b_sc)
        purple_pulse = 0.5 + 0.5 * float(np.sin(t * 9.0))
        draw_fn(meshes["flail_ball"], bm, emissive=emissive + (0.48 if frenzied else (0.28 if flail_active else 0.08)))
        draw_fn(meshes["flail_band"], bm, emissive=emissive + 0.10)
        for sp_rot in (
            mat4_rot_x(0.0), mat4_rot_x(float(np.pi)),
            mat4_rot_x(float(np.pi * 0.5)), mat4_rot_x(-float(np.pi * 0.5)),
            mat4_rot_z(float(np.pi * 0.5)), mat4_rot_z(-float(np.pi * 0.5)),
        ):
            draw_fn(meshes["flail_spike"], bm @ sp_rot @ mat4_translate(0.0, 0.135, 0.0), emissive=emissive + (0.42 if flail_active else 0.12))

        # Odd eerie Mewtwo-purple psychic aura shimmering around the ball!
        if st in ("DISCO_SHOWER", "NEWTON_CRADLE", "ANCHOR_YANK") or flail_active or (frenzied and purple_pulse > 0.55):
            pa_sc = (1.12 + 0.18 * float(np.sin(t * 28.0))) * anchor_big
            draw_fn(meshes["psychic_ghost"], mat4_translate(float(ball_pos[0]), float(ball_pos[1]), float(ball_pos[2])) @ mat4_scale(pa_sc, pa_sc, pa_sc), emissive=1.30, alpha=0.34 if st == "DISCO_SHOWER" else 0.26)
        if frenzied or flail_active:
            f_sc = (0.95 + 0.18 * float(np.sin(t * 32.0))) * (1.12 if frenzied else 0.85)
            draw_fn(meshes["flail_fire"], bm @ mat4_scale(f_sc, f_sc, f_sc), emissive=1.25 if frenzied else 0.85, alpha=0.42 if frenzied else 0.28)

        # --- SURREAL MOVE 1: DISCO ORNAMENT CRYSTAL SHOWER! ---
        if st == "DISCO_SHOWER" and 0.18 <= u_st <= 0.88:
            # Rising dark-violet smoke puffs billowing beneath the levitating disco ornament!
            for smi in range(5):
                sm_ph = (t * 2.4 + smi * 0.20) % 1.0
                sm_pos = ball_pos + np.array([float(np.cos(smi * 2.1 + t * 3.0)) * 0.28 * sm_ph, -0.35 + sm_ph * 0.75, float(np.sin(smi * 2.1 + t * 3.0)) * 0.28 * sm_ph], dtype=np.float32)
                sm_sc = 0.75 + sm_ph * 0.95
                draw_fn(meshes["psychic_smoke"], mat4_translate(float(sm_pos[0]), float(sm_pos[1]), float(sm_pos[2])) @ mat4_scale(sm_sc, sm_sc, sm_sc), emissive=0.45, alpha=0.52 * (1.0 - sm_ph))
            # Sparkling disco-ball mirror facets flashing around the spinning ornament!
            for dfi in range(8):
                da = t * 14.0 + (dfi / 8.0) * 2.0 * np.pi
                dy = 0.18 * float(np.sin(dfi * 1.7 + t * 8.0))
                df_pos = ball_pos + np.array([float(np.cos(da)) * 0.24, dy, float(np.sin(da)) * 0.24], dtype=np.float32)
                df_sc = 0.75 + 0.65 * abs(float(np.sin(t * 26.0 + dfi * 1.3)))
                draw_fn(meshes["disco_facet"], mat4_translate(float(df_pos[0]), float(df_pos[1]), float(df_pos[2])) @ mat4_scale(df_sc, df_sc, df_sc), emissive=1.75, alpha=0.90)
            # Expanding pastel-purple psychic pulse ring around the disco ball!
            ring_ph = (t * 3.2) % 1.0
            _draw_psychic_ring(draw_fn, meshes, ball_pos, 0.25 + ring_ph * 1.15, emissive=1.45, alpha=0.65 * (1.0 - ring_ph))
            # 6 glowing pastel-purple aurora crystals shooting down toward the player!
            if u_st >= 0.34:
                for ci in range(6):
                    c_start = 0.34 + ci * 0.075
                    if u_st >= c_start:
                        cu = min(1.0, (u_st - c_start) / 0.30)
                        c_fwd = 0.85 + ci * 0.52
                        c_side = (ci % 3 - 1) * 0.68
                        tgt_p = p_root[:3, 3] + fwd_w * c_fwd + right_w * c_side - up_w * 0.85
                        tgt_p = np.array([float(tgt_p[0]), 0.14, float(tgt_p[2])], dtype=np.float32)
                        c_pos = ball_pos * (1.0 - cu) + tgt_p * cu
                        c_dir = tgt_p - ball_pos
                        # Orient crystal along flight direction + spin!
                        cm = make_limb_mat(c_pos - c_dir * 0.08, c_pos + c_dir * 0.08, 1.0) @ mat4_scale(1.2, 1.2, 1.2)
                        draw_fn(meshes["disco_crystal"], cm, emissive=1.55, alpha=0.92)
                        if cu >= 0.88:
                            imp_u = (cu - 0.88) / 0.12
                            _draw_psychic_ring(draw_fn, meshes, tgt_p + up_w * 0.08, 0.15 + imp_u * 0.68, emissive=1.50, alpha=0.72 * (1.0 - imp_u))

        # --- SURREAL MOVE 2: ANCHOR YANK SHOCKWAVE + MELEE FOX/FALCO SIDE-B ILLUSION TRAIL! ---
        if st == "ANCHOR_YANK" and 0.26 <= u_st <= 0.56:
            au = (u_st - 0.26) / 0.30
            _draw_psychic_ring(draw_fn, meshes, ball_pos, 0.28 + au * 1.55, emissive=1.50, alpha=0.78 * (1.0 - au))
        if st == "ANCHOR_YANK" and 0.46 <= u_st <= 0.72:
            # 5 crisp Melee Fox/Falco Side-B Illusion horizontal afterimages + supersonic purple speed streaks & rings!
            fade_all = 1.0 if u_st <= 0.60 else max(0.0, 1.0 - (u_st - 0.60) / 0.12)
            body_ctr = p_root[:3, 3]
            for gi in range(1, 6):
                g_off = -fwd_w * (gi * 0.78)
                g_m = mat4_translate(float(g_off[0]), float(g_off[1]), float(g_off[2])) @ p_root
                g_alpha = max(0.08, (0.64 - gi * 0.10) * fade_all)
                draw_fn(meshes["robe_lower"], g_m, emissive=1.35, alpha=g_alpha)
                draw_fn(meshes["torso_upper"], g_m, emissive=1.45, alpha=g_alpha)
                draw_fn(meshes["psychic_ghost"], mat4_translate(float(body_ctr[0] + g_off[0]), float(body_ctr[1] + g_off[1]), float(body_ctr[2] + g_off[2])) @ mat4_scale(1.25, 0.55, 1.85), emissive=1.50, alpha=g_alpha * 0.75)
            # Horizontal laser-like purple speed streaks + sonic boom rings along the dash line!
            for sli in range(3):
                sl_y = (sli - 1) * 0.26
                sl_x = (sli - 1) * 0.18
                p_start = body_ctr - fwd_w * 3.85 + right_w * sl_x + up_w * sl_y
                p_end = body_ctr + fwd_w * 0.45 + right_w * sl_x + up_w * sl_y
                draw_fn(meshes["psychic_ring_seg"], make_limb_mat(p_start, p_end, 1.0), emissive=1.65, alpha=0.72 * fade_all)
            for mri in range(3):
                mr_pos = body_ctr - fwd_w * (0.45 + mri * 1.15)
                _draw_psychic_ring(draw_fn, meshes, mr_pos, 0.36 + mri * 0.14, emissive=1.55, alpha=(0.72 - mri * 0.18) * fade_all, rot_x=float(np.pi * 0.5))

        # --- SURREAL MOVE 3: PHANTOM NEWTON'S CRADLE! ---
        if st == "NEWTON_CRADLE" and 0.34 <= u_st <= 0.88:
            # Middle ghostly purple ball sits right ahead of real ball; far phantom ball launches 4.8 units out on the CLACK!
            mid_pos = ball_pos + fwd_w * 0.42
            clack_u = max(0.0, (u_st - 0.44) / 0.36)
            far_ext = heval(min(1.0, clack_u), [(0.00, 0.0, 0.0), (0.35, 3.35, 11.0), (0.68, 3.65, 0.0), (1.00, 0.0, 0.0)])
            far_pos = mid_pos + fwd_w * (0.42 + far_ext) + up_w * (0.38 * float(np.sin(min(1.0, clack_u) * np.pi)))
            draw_fn(meshes["psychic_ghost"], mat4_translate(float(mid_pos[0]), float(mid_pos[1]), float(mid_pos[2])) @ mat4_scale(1.12, 1.12, 1.12), emissive=1.35, alpha=0.68)
            draw_fn(meshes["psychic_ghost"], mat4_translate(float(far_pos[0]), float(far_pos[1]), float(far_pos[2])) @ mat4_scale(1.32, 1.32, 1.32), emissive=1.60, alpha=0.82)
            # Shockwave ring right at the CLACK point!
            if 0.42 <= u_st <= 0.60:
                cu_r = (u_st - 0.42) / 0.18
                _draw_psychic_ring(draw_fn, meshes, mid_pos, 0.18 + cu_r * 1.15, emissive=1.65, alpha=0.82 * (1.0 - cu_r), rot_x=float(np.pi * 0.5))
            # Trailing sparks behind the rocketing far phantom ball!
            if far_ext > 0.25:
                for psi in range(1, 4):
                    pt_p = mid_pos + fwd_w * (0.42 + max(0.0, far_ext - psi * 0.48))
                    draw_fn(meshes["psychic_spark"], mat4_translate(float(pt_p[0]), float(pt_p[1]), float(pt_p[2])) @ mat4_rot_y(t * 18.0 + psi), emissive=1.55, alpha=0.72 - psi * 0.16)

        # --- IMPACT PSYCHIC RING ON WRECKING-BALL SLAM! ---
        if st == "FLAIL_WRECKING_SLAM" and 0.56 <= u_st <= 0.76:
            su_r = (u_st - 0.56) / 0.20
            _draw_psychic_ring(draw_fn, meshes, ball_pos, 0.25 + su_r * 1.55, emissive=1.50, alpha=0.78 * (1.0 - su_r))

        # -----------------------------------------------------------------------
        # 2. LEFT HAND: Pewter Wreath-Chakram (carried at hip, hurled as spinning boomerang w/ Mewtwo purple trail!)
        # -----------------------------------------------------------------------
        n_wsegs = 10
        w_rad = 0.25
        if st == "WREATH_BOOMERANG" and 0.24 <= u_st <= 0.86:
            bu = (u_st - 0.24) / 0.62
            dist_fwd = float(np.sin(bu * np.pi)) ** 0.78 * 4.45
            curve_side = -float(np.sin(bu * 2.0 * np.pi)) * 1.15
            w_center = hl[:3, 3] + fwd_w * dist_fwd + right_w * curve_side + up_w * (0.12 * float(np.sin(bu * np.pi)))
            w_center = np.array([float(w_center[0]), max(0.85, float(w_center[1])), float(w_center[2])], dtype=np.float32)
            w_spin = bu * 14.0 * np.pi
            w_scale = 1.28
            wm = mat4_translate(float(w_center[0]), float(w_center[1]), float(w_center[2])) @ mat4_rot_y(w_spin) @ mat4_rot_x(float(np.pi * 0.5)) @ mat4_scale(w_scale, w_scale, w_scale)
            w_em = emissive + (0.65 if frenzied else 0.38)
            # Mewtwo purple psychic halo + 6 glowing pastel-purple crystal spikes radiating off the spinning wreath rim!
            _draw_psychic_ring(draw_fn, meshes, w_center, 0.42, emissive=1.48, alpha=0.62)
            for wsi in range(6):
                sa = w_spin + (wsi / 6.0) * 2.0 * np.pi
                s_dir = np.array([float(np.cos(sa)), 0.0, float(np.sin(sa))], dtype=np.float32)
                sp0 = w_center + s_dir * 0.32
                sp1 = w_center + s_dir * (0.62 + 0.14 * abs(float(np.sin(t * 24.0 + wsi))))
                draw_fn(meshes["disco_crystal"], make_limb_mat(sp0, sp1, 1.0) @ mat4_scale(0.85, 0.95, 0.85), emissive=1.55, alpha=0.88)
            # Decaying pastel-purple psychic ring afterimages + trailing sparks along the boomerang curve!
            for wti in range(1, 5):
                tbu = max(0.0, bu - wti * 0.042)
                td_f = float(np.sin(tbu * np.pi)) ** 0.78 * 4.45
                tc_s = -float(np.sin(tbu * 2.0 * np.pi)) * 1.15
                tw_p = hl[:3, 3] + fwd_w * td_f + right_w * tc_s
                tw_p = np.array([float(tw_p[0]), max(0.85, float(tw_p[1])), float(tw_p[2])], dtype=np.float32)
                _draw_psychic_ring(draw_fn, meshes, tw_p, max(0.16, 0.38 - wti * 0.055), emissive=1.35, alpha=max(0.12, 0.56 - wti * 0.11))
                draw_fn(meshes["psychic_spark"], mat4_translate(float(tw_p[0]), float(tw_p[1]), float(tw_p[2])) @ mat4_rot_y(t * 20.0 + wti), emissive=1.55, alpha=max(0.15, 0.72 - wti * 0.14))
        else:
            wm = hl @ mat4_translate(-0.04, -0.22, 0.06) @ mat4_rot_y(float(np.pi * 0.5))
            w_em = emissive + (0.20 if frenzied else 0.06)

        for wi in range(n_wsegs):
            a0 = (wi / float(n_wsegs)) * 2.0 * np.pi
            a1 = ((wi + 1) / float(n_wsegs)) * 2.0 * np.pi
            p0 = (wm @ np.array([float(np.cos(a0)) * w_rad, float(np.sin(a0)) * w_rad, 0.0, 1.0], dtype=np.float32))[:3]
            p1 = (wm @ np.array([float(np.cos(a1)) * w_rad, float(np.sin(a1)) * w_rad, 0.0, 1.0], dtype=np.float32))[:3]
            draw_fn(meshes["wreath_seg"], make_limb_mat(p0, p1, 1.0), emissive=w_em)
            if wi % 2 == 0:
                am = 0.5 * (a0 + a1)
                tm = wm @ mat4_rot_z(am - float(np.pi * 0.5)) @ mat4_translate(0.0, w_rad, 0.0)
                draw_fn(meshes["wreath_thorn"], tm, emissive=w_em + 0.14)
    else:
        # Legacy disabled whip renderer (kept intact for --demo-whip=WHIP_CRACK etc.)
        n_segs = 14
        cur_len = 3.65 if 0.25 <= u_st <= 0.78 else 1.25
        pts = [base_w]
        for si in range(1, n_segs + 1):
            f = si / float(n_segs)
            pt = base_w + fwd_w * (f * cur_len) + up_w * (-0.10 * f)
            pts.append(np.array([float(pt[0]), max(0.08, float(pt[1])), float(pt[2])], dtype=np.float32))
        for si in range(n_segs):
            draw_fn(meshes["whip_cord_mid"], make_limb_mat(pts[si], pts[si + 1], 1.0), emissive=emissive + 0.15)

    # Spindly Silver Reindeer Familiar wearing a little golden bell!
    # During DEER_ORBIT, leaps up and rides right on top of the spinning spiked ornament!
    if st == "DEER_ORBIT" and 0.16 <= u_st <= 0.86:
        d_m = mat4_translate(float(ball_pos[0]), float(ball_pos[1]) + 0.44, float(ball_pos[2])) @ mat4_rot_y(t * 9.0)
        d_em = emissive + 0.35
    else:
        deer_dart = (heval(u_st, [(0.0, 0.0, 0.0), (0.50, 0.85, 0.0), (0.78, 0.45, 0.0), (1.0, 0.0, 0.0)]) if st in ("FLAIL_WRECKING_SLAM", "BELMONT_SLAM") else (0.32 * abs(float(np.sin(t * 4.5))) if frenzied else 0.0))
        d_bob = abs(float(np.sin(t * (9.0 if frenzied else 4.8)))) * 0.045
        d_m = p_root @ mat4_translate(-0.28, -0.32 + d_bob, 0.10 + deer_dart)
        d_em = emissive + (0.12 if frenzied else 0.0)
    _deer_tex = meshes.get("reindeer_tex")
    draw_fn(meshes["deer_body"], d_m @ mat4_rot_x(float(np.pi * 0.5)), tex=_deer_tex, emissive=d_em, fur="reindeer_fuzz")
    # Creamy-white fluffy chest ruff & white cotton-puff tail!
    draw_fn(meshes["deer_chest"], d_m @ mat4_translate(0.0, 0.00, 0.175), emissive=d_em, fur="cheek_fluff")
    draw_fn(meshes["deer_tail"], d_m @ mat4_translate(0.0, 0.065, -0.175), emissive=d_em, fur="cheek_fluff")
    dn_m = d_m @ mat4_translate(0.0, 0.06, 0.16) @ mat4_rot_x(0.28)
    draw_fn(meshes["deer_neck"], dn_m, tex=_deer_tex, emissive=emissive, fur="reindeer_fuzz")
    dh_m = dn_m @ mat4_translate(0.0, 0.27, 0.02) @ mat4_rot_x(float(np.pi * 0.42))
    draw_fn(meshes["deer_head"], dh_m, tex=_deer_tex, emissive=emissive, fur="reindeer_fuzz")
    # Glowing pastel-ruby Rudolph nose + BURNING PASTEL-PURPLE eyes with drifting ember wisps!
    draw_fn(meshes["deer_nose"], dh_m @ mat4_translate(0.0, 0.16, 0.01), emissive=1.35 if frenzied else 0.75)
    for sx_de in (-0.032, 0.032):
        draw_fn(meshes["deer_eye"], dh_m @ mat4_translate(sx_de, 0.06, -0.025), emissive=2.15 if frenzied else 1.85)
        for wi_d in range(2):
            du = (t * 2.2 + wi_d * 0.5 + (0.25 if sx_de > 0 else 0.0)) % 1.0
            draw_fn(
                meshes["deer_eye_wisp"],
                dh_m @ mat4_translate(sx_de + float(np.sin(t * 9.0 + wi_d)) * 0.012, 0.06 - du * 0.02, -0.028 - du * 0.065) @ mat4_scale(1.0 - du * 0.6, 1.0 - du * 0.6, 1.0 - du * 0.6),
                emissive=2.0,
                alpha=0.80 * (1.0 - du),
            )
    # Sculpted branching multi-tine antlers!
    for sa in (-1.0, 1.0):
        ant_m = dn_m @ mat4_translate(sa * 0.032, 0.30, -0.02) @ mat4_rot_z(-sa * 0.48) @ mat4_rot_x(-0.22)
        draw_fn(meshes["deer_antler"], ant_m, emissive=emissive + 0.08)
        draw_fn(meshes["deer_tine"], ant_m @ mat4_translate(0.0, 0.10, 0.0) @ mat4_rot_z(sa * 0.62) @ mat4_rot_x(0.35), emissive=emissive + 0.08)
        draw_fn(meshes["deer_tine"], ant_m @ mat4_translate(0.0, 0.17, 0.0) @ mat4_rot_z(-sa * 0.52) @ mat4_rot_x(-0.28), emissive=emissive + 0.08)
    # Little golden bell swaying furiously under the reindeer's chin!
    bell_sw = float(np.sin(t * (28.0 if st == "DEER_ORBIT" else (18.0 if frenzied else 7.0)))) * 0.42
    draw_fn(meshes["deer_bell"], dn_m @ mat4_translate(0.0, 0.16, 0.06) @ mat4_rot_z(bell_sw), emissive=emissive + (0.75 if st == "DEER_ORBIT" else (0.55 if frenzied else 0.25)))
    for lx_d, lz_d, lph in ((-0.042, 0.12, 0.0), (0.042, 0.12, 3.14), (-0.042, -0.12, 3.14), (0.042, -0.12, 0.0)):
        l_ang_d = float(np.sin(t * (16.0 if st == "DEER_ORBIT" else (11.0 if frenzied else 5.5)) + lph)) * 0.36
        draw_fn(meshes["deer_leg"], d_m @ mat4_translate(lx_d, 0.0, lz_d) @ mat4_rot_x(l_ang_d), emissive=emissive)


def draw_candle_sack(draw_fn, joints: dict, meshes: dict, pose: Pose, emissive: float = 0.0, t: float = 0.0, actor: dict = None) -> None:
    """Draws the Basketball-Cupped Stick & Heavy Teddy-Bear Present-Sack Candle-Wraith."""
    frenzied = _update_frenzy(actor)
    _draw_candle_body(draw_fn, joints, meshes, emissive, t, frenzied)

    st = actor.get("state", "CREEP_WALK") if actor is not None else "CREEP_WALK"
    u_st = float(actor.get("u", 0.0)) if actor is not None else 0.0

    # 1. FAST HAND: Tall vertical stick cupped weirdly from the VERY BOTTOM on his open right palm!
    # Built in pelvis-aligned world space anchored at his cupped palm (hr[:3, 3]) so rotations are exact!
    hr = joints["hand_r"]
    p_root = joints["pelvis"]
    _p_rot = p_root[:3, :3]
    _h_pos = hr[:3, 3]
    _stick_pop = 1.24 if ((st == "PALM_FLICK" and 0.24 <= u_st <= 0.46) or (st == "WAITER_SPIN" and 0.28 <= u_st <= 0.72)) else 1.0

    st_base = np.eye(4, dtype=np.float32)
    st_base[:3, :3] = _p_rot
    st_base[:3, 3] = _h_pos + np.array([0.0, -0.02, 0.0], dtype=np.float32)

    if st == "PALM_FLICK":
        # Waiter's impossible balance lunge: tilts dead-horizontal (+pi/2) straight forward from his cupped palm!
        _p_ang = heval(u_st, [(0.00, 0.0, 0.0), (0.18, -0.22, 0.0), (0.28, 1.54, 0.0), (0.48, 1.54, 0.0), (1.00, 0.0, 0.0)])
        st_m = st_base @ mat4_rot_x(_p_ang) @ mat4_scale(_stick_pop, 1.0, _stick_pop)
    elif st == "WAITER_SPIN":
        # Waiter's Spin-Tray: tilts stick flat (+pi/2) and whirls it like a helicopter blade balanced on his open palm!
        _p_ang = heval(u_st, [(0.00, 0.0, 0.0), (0.24, 1.55, 0.0), (0.76, 1.55, 0.0), (1.00, 0.0, 0.0)])
        _spin_y = heval(u_st, [(0.00, 0.0, 0.0), (0.24, 0.0, 0.0), (0.76, 7.0 * float(np.pi), 0.0), (1.00, 8.0 * float(np.pi), 0.0)])
        # Offset slightly along -Y so the stick spins around its lower-mid balance point on his flat palm!
        _ctr_off = heval(u_st, [(0.00, 0.0, 0.0), (0.24, -0.52, 0.0), (0.76, -0.52, 0.0), (1.00, 0.0, 0.0)])
        st_m = st_base @ mat4_rot_y(_spin_y) @ mat4_rot_x(_p_ang) @ mat4_translate(0.0, _ctr_off, 0.0) @ mat4_scale(_stick_pop, 1.0, _stick_pop)
    elif st == "STILT_TOPPLE":
        # Keeps stick balanced straight UP on his cupped palm during the Rocket Tenderizer launch & 2x smash!
        st_m = st_base
    else:
        # Surreal vertical balance straight UP from his cupped open bottom palm!
        st_m = st_base
    draw_fn(meshes["stick_knob"], st_m, emissive=emissive + 0.06)
    draw_fn(meshes["palm_stick"], st_m, tex=meshes.get("wood_tex"), emissive=emissive + (0.32 if _stick_pop > 1.0 else 0.04))

    # Mewtwo-style pastel-purple psychic VFX for stick moves (consistent with Flail twin!)
    fwd_s = p_root[:3, 2]
    right_s = p_root[:3, 0]
    up_s = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    if st == "PALM_FLICK" and 0.22 <= u_st <= 0.54:
        pf_u = (u_st - 0.22) / 0.32
        _draw_psychic_ring(draw_fn, meshes, _h_pos + fwd_s * 0.25, 0.14 + pf_u * 0.42, emissive=1.45, alpha=0.72 * (1.0 - pf_u), rot_x=float(np.pi * 0.5))
        tip_s = (st_m @ np.array([0.0, 1.72, 0.0, 1.0], dtype=np.float32))[:3]
        for psi in range(3):
            sp_p = tip_s + fwd_s * (psi * 0.18 * pf_u) + right_s * (float(np.sin(t * 32.0 + psi * 2.1)) * 0.16)
            draw_fn(meshes["psychic_spark"], mat4_translate(float(sp_p[0]), max(0.12, float(sp_p[1])), float(sp_p[2])) @ mat4_rot_y(t * 20.0 + psi), emissive=1.55, alpha=0.82 * (1.0 - pf_u * 0.6))
    elif st == "WAITER_SPIN" and 0.24 <= u_st <= 0.78:
        # Spinning pastel-purple psychic halo + orbiting purple sparks around the helicopter stick!
        _draw_psychic_ring(draw_fn, meshes, _h_pos + up_s * 0.04, 0.92, emissive=1.45, alpha=0.55)
        for wsi in range(4):
            wa = t * 24.0 + (wsi / 4.0) * 2.0 * np.pi
            wp = _h_pos + fwd_s * (float(np.cos(wa)) * 1.08) + right_s * (float(np.sin(wa)) * 1.08)
            draw_fn(meshes["psychic_spark"], mat4_translate(float(wp[0]), max(0.15, float(wp[1])), float(wp[2])) @ mat4_rot_y(t * 18.0 + wsi), emissive=1.55, alpha=0.80)
    elif st == "STILT_TOPPLE":
        # Rocket Tenderizer purple ignition rings, vertical rocket exhaust, and 2x meat-tenderizer ground shockwaves!
        base_pt = (p_root @ np.array([0.0, -0.84, 0.0, 1.0], dtype=np.float32))[:3]
        gnd_pt = np.array([float(base_pt[0]), 0.10, float(base_pt[2])], dtype=np.float32)
        if 0.14 <= u_st <= 0.40:
            # Rocket launch exhaust: expanding ground blast ring + rising purple speed rings & smoke plume beneath his base!
            lu = (u_st - 0.14) / 0.26
            _draw_psychic_ring(draw_fn, meshes, gnd_pt, 0.25 + lu * 1.35, emissive=1.55, alpha=0.82 * (1.0 - lu))
            for rri in range(3):
                rr_p = base_pt - up_s * (0.18 + rri * 0.45)
                if rr_p[1] > 0.08:
                    _draw_psychic_ring(draw_fn, meshes, rr_p, 0.34 + rri * 0.12, emissive=1.50, alpha=0.68 - rri * 0.18)
                    draw_fn(meshes["psychic_smoke"], mat4_translate(float(rr_p[0]), float(rr_p[1]), float(rr_p[2])) @ mat4_scale(1.1 + rri * 0.25, 1.1, 1.1 + rri * 0.25), emissive=0.55, alpha=0.48 - rri * 0.12)
        if (0.44 <= u_st <= 0.56) or (0.68 <= u_st <= 0.78):
            # Downward meteor drop trail: purple speed rings & sparks streaming UP off his plummeting pewter base!
            for dri in range(2):
                dr_p = base_pt + up_s * (0.45 + dri * 0.65)
                _draw_psychic_ring(draw_fn, meshes, dr_p, 0.46 + dri * 0.14, emissive=1.50, alpha=0.60 - dri * 0.20)
                sp_d = dr_p + right_s * (float(np.sin(t * 30.0 + dri * 2.4)) * 0.36)
                draw_fn(meshes["psychic_spark"], mat4_translate(float(sp_d[0]), float(sp_d[1]), float(sp_d[2])) @ mat4_rot_y(t * 22.0), emissive=1.60, alpha=0.80)
        if 0.52 <= u_st <= 0.72:
            # SLAM #1 meat-tenderizer shockwave ring + upward spark burst!
            s1u = (u_st - 0.52) / 0.20
            _draw_psychic_ring(draw_fn, meshes, gnd_pt, 0.28 + s1u * 1.75, emissive=1.60, alpha=0.85 * (1.0 - s1u))
            for s1i in range(4):
                sa = (s1i / 4.0) * 2.0 * np.pi + 0.4
                sp1 = gnd_pt + np.array([float(np.cos(sa)) * (0.35 + s1u * 1.15), 0.15 + s1u * 0.85 - s1u * s1u * 0.55, float(np.sin(sa)) * (0.35 + s1u * 1.15)], dtype=np.float32)
                draw_fn(meshes["psychic_spark"], mat4_translate(float(sp1[0]), max(0.10, float(sp1[1])), float(sp1[2])) @ mat4_rot_y(t * 24.0 + s1i), emissive=1.65, alpha=0.88 * (1.0 - s1u))
        if 0.74 <= u_st <= 0.96:
            # SLAM #2 double-ring crushing meat-tenderizer shockwave!
            s2u = (u_st - 0.74) / 0.22
            _draw_psychic_ring(draw_fn, meshes, gnd_pt, 0.30 + s2u * 2.15, emissive=1.65, alpha=0.90 * (1.0 - s2u))
            _draw_psychic_ring(draw_fn, meshes, gnd_pt + up_s * 0.14, 0.18 + s2u * 1.35, emissive=1.50, alpha=0.72 * (1.0 - s2u))
            for s2i in range(5):
                sa = (s2i / 5.0) * 2.0 * np.pi + 0.8
                sp2 = gnd_pt + np.array([float(np.cos(sa)) * (0.40 + s2u * 1.45), 0.18 + s2u * 1.05 - s2u * s2u * 0.65, float(np.sin(sa)) * (0.40 + s2u * 1.45)], dtype=np.float32)
                draw_fn(meshes["psychic_spark"], mat4_translate(float(sp2[0]), max(0.10, float(sp2[1])), float(sp2[2])) @ mat4_rot_y(t * 26.0 + s2i), emissive=1.70, alpha=0.90 * (1.0 - s2u))

    # 2. SLOW HAND: Heavy bulging sack of presents with creepy pewter teddy bear peeking out!
    hl = joints["hand_l"]
    _bag_pop = 1.28 if (st in ("SACK_SLAM", "SACK_SWEEP") and 0.44 <= u_st <= 0.68) else 1.0
    bag_m = hl @ mat4_translate(0.0, -0.02, 0.04) @ mat4_scale(_bag_pop, _bag_pop, _bag_pop)
    draw_fn(meshes["present_sack"], bag_m, tex=meshes.get("burlap_tex"), emissive=emissive + (0.18 if _bag_pop > 1.0 else 0.0))
    draw_fn(meshes["gift_box"], bag_m @ mat4_translate(-0.12, -0.22, 0.14) @ mat4_rot_z(0.28), emissive=emissive + 0.05)

    # Mewtwo purple psychic VFX for SACK_SLAM & SACK_SWEEP!
    bag_tip = (bag_m @ np.array([0.0, -0.45, 0.08, 1.0], dtype=np.float32))[:3]
    if st == "SACK_SLAM" and 0.50 <= u_st <= 0.76:
        bsu = (u_st - 0.50) / 0.26
        _draw_psychic_ring(draw_fn, meshes, np.array([float(bag_tip[0]), 0.10, float(bag_tip[2])], dtype=np.float32), 0.25 + bsu * 1.55, emissive=1.55, alpha=0.80 * (1.0 - bsu))
    elif st == "SACK_SWEEP" and 0.40 <= u_st <= 0.68:
        for bsi in range(3):
            bp = bag_tip - right_s * (bsi * 0.28) + up_s * (float(np.sin(t * 24.0 + bsi)) * 0.16)
            draw_fn(meshes["psychic_spark"], mat4_translate(float(bp[0]), max(0.12, float(bp[1])), float(bp[2])) @ mat4_rot_y(t * 20.0 + bsi), emissive=1.50, alpha=0.72 - bsi * 0.18)

    # Creepy pewter teddy bear: either peeking out OR launching on an elastic spring during TEDDY_JACKBOX!
    if st == "TEDDY_JACKBOX" and 0.30 <= u_st <= 0.78:
        jb_ext = heval(u_st, [(0.30, 0.0, 0.0), (0.42, 2.75, 10.0), (0.58, 2.85, 0.0), (0.78, 0.0, 0.0)])
        td_sc = 1.0 + 0.55 * min(1.0, jb_ext / 2.2)
        sack_mouth = (bag_m @ np.array([0.08, -0.04, 0.16, 1.0], dtype=np.float32))[:3]
        wiggle = float(np.sin(t * 36.0)) * 0.09 * min(1.0, jb_ext / 1.5)
        td_pos = sack_mouth + fwd_s * jb_ext + right_s * wiggle + np.array([0.0, 0.18 * float(np.sin(min(1.0, jb_ext / 2.75) * np.pi)), 0.0], dtype=np.float32)
        # Draw elastic corrugated spring coil + Mewtwo purple launch ring & trailing psychic sparks!
        if jb_ext > 0.12:
            draw_fn(meshes["teddy_spring"], make_limb_mat(sack_mouth, td_pos, 1.0), emissive=emissive + 0.28)
            _draw_psychic_ring(draw_fn, meshes, sack_mouth + fwd_s * 0.15, 0.34, emissive=1.45, alpha=0.62, rot_x=float(np.pi * 0.5))
            for jsi in range(1, 4):
                jp = sack_mouth * (1.0 - jsi * 0.26) + td_pos * (jsi * 0.26) + up_s * (float(np.sin(t * 28.0 + jsi * 1.8)) * 0.16)
                draw_fn(meshes["psychic_spark"], mat4_translate(float(jp[0]), max(0.14, float(jp[1])), float(jp[2])) @ mat4_rot_y(t * 22.0 + jsi), emissive=1.55, alpha=0.76 - jsi * 0.14)
        td_m = np.eye(4, dtype=np.float32)
        td_m[:3, :3] = _p_rot
        td_m[:3, 3] = td_pos
        td_m = td_m @ mat4_scale(td_sc, td_sc, td_sc)
        td_em = emissive + 0.45
        # Ghostly purple Mewtwo aura around the chomping teddy head!
        draw_fn(meshes["psychic_ghost"], td_m @ mat4_scale(0.95, 0.95, 0.95), emissive=1.35, alpha=0.30)
    else:
        _td_bounce = 0.08 * abs(float(np.sin(t * 14.0))) if st in ("SACK_SLAM", "SACK_SWEEP", "STILT_TOPPLE") else 0.02 * float(np.sin(t * 3.5))
        td_m = bag_m @ mat4_translate(0.10, -0.06 + _td_bounce, 0.14) @ mat4_rot_z(-0.24) @ mat4_rot_x(0.18)
        td_em = emissive + 0.06
    _teddy_tex = meshes.get("sherpa_tex")
    _plush_eye = meshes.get("plush_eye_tex")
    draw_fn(meshes["teddy_head"], td_m, tex=_teddy_tex, emissive=td_em, fur="cheek_fluff")
    draw_fn(meshes["teddy_snout"], td_m @ mat4_translate(0.0, 0.01, 0.082), tex=_teddy_tex, emissive=td_em, fur="cheek_fluff")
    draw_fn(meshes["teddy_nose"], td_m @ mat4_translate(0.0, 0.018, 0.110), emissive=td_em + 0.08)
    for se in (-0.062, 0.062):
        draw_fn(meshes["teddy_ear"], td_m @ mat4_translate(se, 0.088, 0.0), tex=_teddy_tex, emissive=td_em, fur="cheek_fluff")
    for sx_e in (-0.036, 0.036):
        if st == "TEDDY_JACKBOX" and 0.34 <= u_st <= 0.66:
            draw_fn(meshes["eye_glow"], td_m @ mat4_translate(sx_e, 0.035, 0.078), emissive=1.65)
        else:
            draw_fn(meshes["teddy_eye"], td_m @ mat4_translate(sx_e, 0.036, 0.076) @ mat4_rot_x(float(np.pi * 0.5)), tex=_plush_eye, emissive=td_em + 0.14)


# ---------------------------------------------------------------------------
# AI Move Selectors (Calm Creeping -> Frenzied Ignition Escalation!)
# ---------------------------------------------------------------------------

def pick_candle_whip_move(actor: dict, dist: float, rng) -> str:
    frenzied = _update_frenzy(actor, 0.0)
    last = actor.get("last_move", "")
    if dist < 3.60:
        cands = [
            ("FLAIL_HELI_SWEEP", 0.18), ("FLAIL_WRECKING_SLAM", 0.18),
            ("CLOCK_PENDULUM", 0.16), ("DEER_ORBIT", 0.16),
            ("ANCHOR_YANK", 0.12), ("DISCO_SHOWER", 0.10 if not frenzied else 0.16),
            ("WREATH_BOOMERANG", 0.10),
        ]
    else:
        cands = [
            ("DISCO_SHOWER", 0.22), ("NEWTON_CRADLE", 0.22),
            ("WREATH_BOOMERANG", 0.20), ("ANCHOR_YANK", 0.18),
            ("FLAIL_WRECKING_SLAM", 0.10), ("DEER_ORBIT", 0.08),
        ]
    # Soft anti-repeat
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


def pick_candle_sack_move(actor: dict, dist: float, rng) -> str:
    frenzied = _update_frenzy(actor, 0.0)
    last = actor.get("last_move", "")
    if dist < 2.85:
        cands = [
            ("PALM_FLICK", 0.26), ("WAITER_SPIN", 0.22),
            ("SACK_SLAM", 0.20), ("SACK_SWEEP", 0.16),
            ("TEDDY_JACKBOX", 0.10), ("STILT_TOPPLE", 0.06 if not frenzied else 0.14),
        ]
    elif dist < 3.85:
        cands = [
            ("TEDDY_JACKBOX", 0.26), ("STILT_TOPPLE", 0.22),
            ("PALM_FLICK", 0.18), ("WAITER_SPIN", 0.16),
            ("SACK_SLAM", 0.10), ("SACK_SWEEP", 0.08),
        ]
    else:
        cands = [("TEDDY_JACKBOX", 0.42), ("STILT_TOPPLE", 0.38), ("SACK_SLAM", 0.20)]
    adj = [(m, w * (0.30 if m == last else 1.0)) for m, w in cands]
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
# Exported ActorSpecs (Plug straight into visuals/combat_actor.py!)
# ---------------------------------------------------------------------------

CANDLE_WHIP_SPEC = ActorSpec(
    name="candle_whip",
    rig=CANDLE_WRAITH_RIG,
    moves=CANDLE_WHIP_MOVES,
    eval_pose=eval_candle_whip_pose,
    draw_actor=draw_candle_whip,
    pick_move=pick_candle_whip_move,
    walk_state="CREEP_WALK",
    flinch_state="FLINCH",
    hit_capsules={
        "flail":  ("hand_r", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.55, 3.10), 0.40),
        "wreath": ("hand_l", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.72, 4.35), 0.36),
        "disco":  ("pelvis", (0.0, 0.35, 1.00), "pelvis", (0.0, 0.35, 4.20), 0.62),
        "anchor": ("pelvis", (0.0, 0.55, 0.00), "head",   (0.0, 0.15, 0.45), 0.52),
        "cradle": ("hand_r", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.65, 4.90), 0.40),
        "whip":   ("hand_r", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.65, 3.85), 0.32),
    },
    body_capsule_radius=0.26,
    shadow_radius=0.95,
    max_hp=135,
    max_poise=48.0,
    is_boss=False,
    display_name="CANDLE-WRAITH (FLAIL)",
    walk_speed_far=2.05,
    walk_speed_mid=1.65,
    walk_phase_rate=4.6,
    turn_rate=4.2,
    preferred_min=2.45,
    preferred_max=3.75,
    strafe_speed=0.95,
    initial_py_off=0.56,
    initial_atk_cd=0.85,
)

CANDLE_SACK_SPEC = ActorSpec(
    name="candle_sack",
    rig=CANDLE_WRAITH_RIG,
    moves=CANDLE_SACK_MOVES,
    eval_pose=eval_candle_sack_pose,
    draw_actor=draw_candle_sack,
    pick_move=pick_candle_sack_move,
    walk_state="CREEP_WALK",
    flinch_state="FLINCH",
    hit_capsules={
        "stick": ("hand_r", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.65, 2.55), 0.28),
        "sack":  ("elbow_l", (0.0, 0.0, 0.0), "hand_l", (0.0, -0.58, 0.10), 0.38),
        "teddy": ("hand_l", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.68, 3.30), 0.32),
        "base":  ("pelvis", (0.0, -0.82, 0.0), "pelvis", (0.0, -0.10, 0.0), 0.72),
    },
    body_capsule_radius=0.28,
    shadow_radius=1.00,
    max_hp=150,
    max_poise=62.0,
    is_boss=False,
    display_name="CANDLE-WRAITH (SACK)",
    walk_speed_far=1.95,
    walk_speed_mid=1.55,
    walk_phase_rate=4.4,
    turn_rate=4.0,
    preferred_min=1.75,
    preferred_max=2.75,
    strafe_speed=0.90,
    initial_py_off=0.56,
    initial_atk_cd=0.80,
)
