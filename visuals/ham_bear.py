"""Ham-Bear: Cute-but-demented pastel gray & pink gorilla-boxer bear built on visuals/rig.py.

Design references:
- Banjo-Kazooie polar bear (Boggy) low-poly N64 snout, shiny black nose, big expressive
  googly eyes on top of the snout, tiny triangular ears, chunky paws — reimagined in
  pastel light gray + rosy pink with a slightly unhinged grin and a nimble, muscular
  gorilla-boxer build.
- Signature wavy opposite-circle walk from ham walk.mov: shoulders & hips rolling in
  opposite circles, elbows bowed wide out, bouncy short steps, hunched gorilla-boxer energy.
"""

import numpy as np
from rig import (
    ArmPose,
    Pose,
    RigSpec,
    SpringChain,
    draw_limbs,
    eval_skeleton,
    heval,
    mat4_rot_x,
    mat4_rot_y,
    mat4_rot_z,
    mat4_scale,
    mat4_translate,
)


# ---------------------------------------------------------------------------
# Ham-Bear Proportions (Broad muscular gorilla upper body + nimble short legs)
# ---------------------------------------------------------------------------

HAM_BEAR_RIG = RigSpec(
    shoulder_x=0.31,
    shoulder_y=0.79,
    upper_arm_len=0.34,
    forearm_len=0.33,
    ik_l1=0.35,
    ik_l2=0.34,
    hip_x=0.14,
    hip_y=0.04,
    thigh_len=0.34,
    shin_len=0.35,
    waist_y=0.45,
    neck_y=1.16,
    height_scale=1.635,
    root_scale=1.34,
    hand_offset_y=-0.31,
    hand_offset_z=0.04,
    grip_offset_y=-0.30,
    grip_offset_z=0.04,
    weapon_base_pitch=0.0,
    belly_pos=(0.0, 0.46, 0.22),
    back_pos=(0.0, 0.74, -0.20),
)


# ---------------------------------------------------------------------------
# Ham-Bear Move Registry (Single Source of Truth: toggle enabled=True/False cleanly!)
# ---------------------------------------------------------------------------

HAM_BEAR_MOVES = {
    # Locomotion / utility / hit-react
    "HAM_DASH": {
        "enabled": True, "dur": 0.44, "demo_dur": 0.85, "track_end": 0.78, "track_speed": 8.0,
        "no_entry_yaw_snap": True, "end_cd": 0.08, "active": None, "threat_range": 0.00, "is_heavy": False, "dmg": 0,
        "category": "gap_close",
        "chains": ({"at_u": 0.78, "max_dist": 3.05, "prob": 1.0, "next": "HAM_BITE"},),
    },
    "HAM_BITE":      {"enabled": True,  "dur": 1.05, "demo_dur": 1.35, "track_end": 0.30, "track_speed": 5.5, "active": (0.30, 0.56), "threat_range": 2.65, "is_heavy": True,  "dmg": 16, "category": "dash_followup"},
    "HAM_GRAB":      {"enabled": True,  "dur": 2.35, "demo_dur": 2.55, "track_end": 0.26, "track_speed": 6.5, "active": (0.18, 0.36), "threat_range": 2.45, "is_heavy": True,  "dmg": 18, "is_grab": True, "grab_whiff_u": 0.38, "grab_recov_u": 0.84, "category": "grab"},
    "BELLY_PAT":     {"enabled": True,  "dur": 2.10, "demo_dur": 2.40, "track_end": 0.00, "active": None,         "threat_range": 0.00, "is_heavy": False, "dmg": 0,  "category": "taunt"},
    "FLINCH":        {"enabled": True,  "dur": 0.55, "demo_dur": 0.65, "track_end": 0.00, "active": None,         "threat_range": 0.00, "is_heavy": False, "dmg": 0,  "category": "hitreact"},
    # Saved original Crab Kick (disabled in active combat AI without commenting out; still renderable via --demo-bear=CRAB_KICK)
    "CRAB_KICK": {
        "enabled": False, "dur": 2.45, "demo_dur": 2.80, "track_end": 0.24, "active": (0.35, 0.47),
        "threat_range": 2.15, "is_heavy": True, "dmg": 20, "category": "close_kick",
        "dust_events": (
            {"u0": 0.23, "u1": 0.30, "socket": "hand_r", "count": 2},
            {"u0": 0.55, "u1": 0.64, "socket": "foot_r", "count": 2},
        ),
    },
    # Saved kick variants (disabled cleanly without commenting out; still renderable via --demo-bear=<MOVE>)
    "CAPOEIRA_KICK": {
        "enabled": False, "dur": 1.85, "demo_dur": 2.10, "track_end": 0.14, "active": (0.18, 0.34),
        "threat_range": 2.55, "is_heavy": True, "dmg": 18, "category": "close_kick",
        "dust_events": (
            {"u0": 0.11, "u1": 0.17, "socket": "hand_r", "count": 2},
            {"u0": 0.50, "u1": 0.58, "socket": "foot_r", "count": 2},
        ),
    },
    "LIMBO_KICK": {
        "enabled": False, "dur": 1.65, "demo_dur": 2.05, "track_end": 0.14, "track_speed": 6.0, "active": (0.17, 0.44),
        "threat_range": 2.35, "is_heavy": True, "dmg": 18, "hyper_armor": True, "category": "close_kick",
        "dust_events": (
            {"u0": 0.12, "u1": 0.18, "socket": "hand_r", "count": 2},
            {"u0": 0.52, "u1": 0.60, "socket": "foot_r", "count": 2},
        ),
    },
    "FLASH_KICK": {
        "enabled": False, "dur": 1.65, "demo_dur": 1.90, "track_end": 0.10, "active": (0.14, 0.30),
        "threat_range": 2.45, "is_heavy": True, "dmg": 17, "category": "close_kick",
        "dust_events": (
            {"u0": 0.39, "u1": 0.45, "socket": "hand_r", "count": 2},
            {"u0": 0.54, "u1": 0.62, "socket": "foot_r", "count": 2},
        ),
    },
    "SLINKY_KICK": {
        "enabled": True, "dur": 1.75, "demo_dur": 2.45,
        "track_windows": ((0.00, 0.22), (0.45, 0.60)), "track_speed": 7.5,  # Re-aims mid-yank to roll-catch with Hit 2!
        "active": (0.28, 0.74), "threat_range": 3.10, "is_heavy": True, "dmg": 14, "hyper_armor": True, "category": "mid_kick",
        "dust_events": (
            {"u0": 0.52, "u1": 0.60, "socket": "foot_l", "count": 2},
            {"u0": 0.62, "u1": 0.70, "socket": "hand_l", "count": 4, "spread": 0.28, "vx": 2.2, "vy": (0.7, 1.8), "life": 0.52, "shake": 0.24},
        ),
    },
    # Turkey Maul punches (with Dark Souls mid-combo roll-catch tracking + heavy hyper-armor + Melee launchers!)
    "TURKEY_HOOK": {
        "enabled": True, "dur": 1.70, "demo_dur": 2.20, "track_end": 0.38, "track_speed": 5.2, "active": (0.40, 0.56),
        "threat_range": 2.75, "is_heavy": True, "dmg": 15, "category": "close_punch",
        "chains": ({"at_u": 0.56, "max_dist": 3.45, "prob": 0.80, "next": "TURKEY_HOOK_2"},),
    },
    "TURKEY_HOOK_2": {
        "enabled": True, "dur": 1.05, "demo_dur": 1.35, "track_end": 0.24, "track_speed": 6.8, "active": (0.24, 0.40),
        "threat_range": 2.75, "is_heavy": False, "dmg": 9, "category": "combo",
        "chains": ({"at_u": 0.56, "max_dist": 3.35, "prob": 0.80, "next": "TURKEY_HOOK_3"},),
    },
    "TURKEY_HOOK_3": {
        "enabled": True, "dur": 1.85, "demo_dur": 2.20, "track_end": 0.42, "track_speed": 5.8, "active": (0.40, 0.56),
        "threat_range": 2.85, "is_heavy": True, "dmg": 24, "hyper_armor": True, "launcher": True, "category": "combo",
        "dust_events": ({"u0": 0.49, "u1": 0.59, "socket": "hand_l", "count": 4, "spread": 0.28, "vx": 2.4, "vy": (0.8, 2.0), "life": 0.58, "shake": 0.28},),
    },
    "TURKEY_JAB": {
        "enabled": True, "dur": 1.95, "demo_dur": 2.40, "track_end": 0.42, "track_speed": 5.2, "active": (0.40, 0.56),
        "threat_range": 3.45, "is_heavy": True, "dmg": 26, "hyper_armor": True, "launcher": True, "category": "mid_punch",
        "dust_events": ({"u0": 0.43, "u1": 0.56, "socket": "foot_l", "count": 3, "spread": 0.18, "vx": 1.2, "vy": (0.4, 1.1), "life": 0.48, "shake": 0.22},),
    },
}


def enabled_ham_bear_moves(category: str = None) -> list:
    """Returns names of enabled Ham-Bear moves, optionally filtered by category."""
    return [
        name for name, meta in HAM_BEAR_MOVES.items()
        if meta.get("enabled", True) and (category is None or meta.get("category") == category)
    ]


# ---------------------------------------------------------------------------
# Silent Hill Glitch / Violent-Springy Twitch Helpers
# ---------------------------------------------------------------------------

def _hash01(k: int, seed: int = 0) -> float:
    n = (k * 374761393 + seed * 668265263) ^ ((k * 1274126177) >> 13)
    n = (n * 1274126177) & 0xFFFFFFFF
    return (n & 0xFFFF) / 65535.0


def _sh_twitch(t: float, slot_dur: float = 0.24, prob: float = 0.48, seed: int = 11) -> tuple:
    """Returns (snap_val in [-1, 1], micro_shudder in [-1, 1]) for violent Silent Hill jerks.
    Creates sudden sharp hold-and-snap poses punctuated by high-frequency muscle spasms.
    """
    slot = int(t / slot_dur)
    u = (t / slot_dur) - slot
    p = _hash01(slot, seed)
    if p > prob:
        return 0.0, 0.0
    sign = 1.0 if _hash01(slot, seed + 7) > 0.5 else -1.0
    mag = 0.55 + 0.45 * _hash01(slot, seed + 19)
    # Sharp attack (first 16%), tense hold, violent snap-back release
    if u < 0.16:
        env = (u / 0.16) ** 0.45
    elif u < 0.72:
        env = 1.0
    else:
        env = max(0.0, (1.0 - u) / 0.28) ** 0.55
    shudder = float(np.sin(t * (88.0 + 34.0 * _hash01(slot, seed + 31)))) * env
    return sign * mag * env, shudder


# ---------------------------------------------------------------------------
# Procedural Low-Poly N64 Meshes (Skinnier Decrepit ReDead Pastel Gray & Pink Bear)
# ---------------------------------------------------------------------------

def build_ham_bear_meshes(upload_mesh, make_lathe, make_box, make_octa_puff) -> dict:
    """Builds all GPU meshes for Ham-Bear using shadow_forest's mesh primitives."""
    fur_light = (0.78, 0.76, 0.82)    # Pastel light gray with subtle lilac-pink warmth
    fur_mid   = (0.66, 0.63, 0.70)    # Muscular shadow gray
    fur_dark  = (0.50, 0.47, 0.55)    # Deep cool gray paws/joints
    pink_soft = (0.96, 0.68, 0.78)    # Cute rosy-pink belly remnant / inner ears / snout blush
    pink_snout = (0.90, 0.76, 0.80)   # Pastel gray-pink Banjo-Kazooie muzzle
    nose_blk  = (0.07, 0.06, 0.09)    # Shiny N64 black nose
    eye_wht   = (0.98, 0.96, 0.98)    # Big googly white sclera
    eye_iris  = (0.96, 0.30, 0.56)    # Slightly demented spooky pink-red iris ring
    eye_pupil = (0.05, 0.03, 0.07)    # Dilated dark pupil
    tongue_c  = (0.94, 0.36, 0.52)    # Cheeky pink tongue

    # Colors: cute pastel gray & rosy pink bear + raw ivory bone + dark crimson blood & torn swamp-tree flesh!
    bone_ivory  = (0.92, 0.88, 0.78)  # Raw boney spine & ribs
    bone_shade  = (0.76, 0.70, 0.60)  # Vertebra joints & broken rib tips
    blood_dark  = (0.36, 0.04, 0.08)  # Deep clotted gore inside cavity
    blood_fresh = (0.68, 0.06, 0.14)  # Wet crimson blood stains & drips
    flesh_torn  = (0.58, 0.14, 0.22)  # Hanging ragged torn flesh tendrils (swamp-tree vines!)

    # DECREPIT REDEAD SPLIT BODY (gaunt, lean upper chest + leaner bony pelvis, bumpy sherpa woolly silhouette!):
    torso_upper = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.20, 0.62), (0.25, 0.70), (0.26, 0.81), (0.19, 0.91), (0.09, 0.96)
    ], segs=14, color=fur_light, rx_scale=1.06, rz_scale=0.90), amp=0.022, freq=22.0))
    chest_gore_rim = upload_mesh(make_lathe([
        (0.19, 0.59), (0.22, 0.63), (0.17, 0.66)
    ], segs=9, color=blood_dark, rx_scale=1.04, rz_scale=0.88))

    # Leaner decrepit ReDead pelvis (keeps subtle tapered pear shape without blocking arms!)
    torso_lower = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.16, 0.00), (0.24, 0.13), (0.26, 0.23), (0.21, 0.29)
    ], segs=14, color=fur_mid, rx_scale=1.02, rz_scale=0.96), amp=0.022, freq=22.0))
    pelvis_gore_rim = upload_mesh(make_lathe([
        (0.20, 0.26), (0.23, 0.30), (0.12, 0.24), (0.03, 0.21)
    ], segs=9, color=blood_dark, rx_scale=1.00, rz_scale=0.94))
    belly_patch = upload_mesh(make_octa_puff(0.12, pink_soft))
    blood_stain = upload_mesh(make_octa_puff(0.062, blood_fresh))
    blood_drip = upload_mesh(make_lathe([(0.022, 0.0), (0.014, -0.07), (0.004, -0.14)], segs=5, color=blood_fresh))
    tail_puff = upload_mesh(make_octa_puff(0.095, fur_light))
    coil_tuft = upload_mesh(make_corkscrew_coil_mesh(turns=2.1, helix_r=0.036, tube_r=0.017, length=0.145, col=fur_mid))
    coil_tuft_hi = upload_mesh(make_corkscrew_coil_mesh(turns=1.9, helix_r=0.032, tube_r=0.015, length=0.125, col=fur_light))
    wool_bobble = upload_mesh(make_wool_bobble_cluster_mesh(radius=0.056, col=fur_light, seed=818))
    wool_bobble_mid = upload_mesh(make_wool_bobble_cluster_mesh(radius=0.050, col=fur_mid, seed=829))

    # Exposed Anatomical Bony Spine (spool vertebrae + cartilage discs + dorsal spikes + transverse wing processes!)
    spine_vert = upload_mesh(make_lathe([
        (0.058, -0.044), (0.046, -0.024), (0.036, 0.000), (0.046, 0.024), (0.058, 0.044)
    ], segs=9, color=bone_ivory, uv_u_repeat=2.0))
    spine_disc = upload_mesh(make_lathe([
        (0.046, -0.012), (0.052, 0.0), (0.046, 0.012)
    ], segs=8, color=(0.56, 0.24, 0.30)))
    spine_spike = upload_mesh(make_lathe([(0.022, 0.0), (0.014, 0.048), (0.004, 0.095)], segs=5, color=bone_shade))
    spine_wing = upload_mesh(make_lathe([(0.018, 0.0), (0.013, 0.036), (0.006, 0.068)], segs=5, color=bone_ivory))
    neck_vert = upload_mesh(make_lathe([
        (0.048, -0.042), (0.032, 0.000), (0.048, 0.042)
    ], segs=8, color=bone_ivory, uv_u_repeat=2.0))
    neck_sinew = upload_mesh(make_lathe([
        (0.058, -0.035), (0.042, 0.010), (0.050, 0.045)
    ], segs=6, color=fur_mid))
    # Anatomically Flattened Oval Bony Ribs + Knobby Rib-Heads + Splintered Broken Tips!
    rib_head = upload_mesh(make_octa_puff(0.026, bone_ivory))
    rib_back = upload_mesh(make_lathe([
        (0.024, 0.0), (0.020, 0.07), (0.022, 0.14), (0.016, 0.22)
    ], segs=6, color=bone_ivory, rx_scale=0.68, rz_scale=1.22, uv_u_repeat=2.0))
    rib_front = upload_mesh(make_lathe([
        (0.018, 0.0), (0.014, 0.06), (0.016, 0.11), (0.004, 0.175)
    ], segs=6, color=bone_shade, rx_scale=0.62, rz_scale=1.18, uv_u_repeat=2.0))
    # Torn, Irregular Jagged Flesh Tendrils & Frayed Sinew Shreds (raw striated meat!)
    flesh_strip_long = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.046, 0.0), (0.024, -0.042), (0.038, -0.088), (0.016, -0.135), (0.024, -0.172), (0.004, -0.225)
    ], segs=6, color=(0.86, 0.24, 0.34), rx_scale=1.35, rz_scale=0.38, uv_u_repeat=2.0), amp=0.014, freq=38.0))
    flesh_strip_short = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.038, 0.0), (0.018, -0.035), (0.030, -0.072), (0.011, -0.108), (0.003, -0.145)
    ], segs=6, color=(0.76, 0.16, 0.26), rx_scale=1.42, rz_scale=0.34, uv_u_repeat=2.0), amp=0.012, freq=42.0))

    # Muscular gorilla shoulders (deltoids), sculpted biceps, thick forearms, chunky boxer fists & bone-ivory claws!
    shoulder_delt = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.022, 0.105), (0.112, 0.045), (0.118, -0.020), (0.088, -0.085), (0.020, -0.108)
    ], segs=10, color=fur_light, rx_scale=1.08, rz_scale=1.02), amp=0.016, freq=24.0))
    upper_arm = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.100, 0.0), (0.118, -0.10), (0.110, -0.22), (0.082, -0.34)
    ], segs=10, color=fur_light, rx_scale=1.06, rz_scale=0.98), amp=0.016, freq=24.0))
    elbow = upload_mesh(make_lathe([
        (0.015, 0.072), (0.072, 0.025), (0.072, -0.025), (0.015, -0.072)
    ], segs=8, color=fur_mid))
    forearm = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.092, 0.0), (0.114, -0.10), (0.102, -0.22), (0.082, -0.33)
    ], segs=10, color=fur_mid, rx_scale=1.05, rz_scale=1.02), amp=0.016, freq=24.0))
    fist = upload_mesh(make_lathe([
        (0.022, 0.115), (0.112, 0.055), (0.125, -0.020), (0.098, -0.095), (0.020, -0.122)
    ], segs=8, color=fur_dark, rx_scale=1.06, rz_scale=1.12))
    fist_pad = upload_mesh(make_lathe([
        (0.015, 0.062), (0.068, 0.020), (0.068, -0.020), (0.015, -0.062)
    ], segs=8, color=pink_soft, rx_scale=1.08, rz_scale=0.82))

    # Leaner springy athletic legs + sculpted rounded bear paws + bone-ivory claws!
    thigh = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.108, 0.0), (0.112, -0.12), (0.094, -0.24), (0.074, -0.35)
    ], segs=10, color=fur_mid, rx_scale=0.98, rz_scale=1.08), amp=0.016, freq=24.0))
    knee = upload_mesh(make_lathe([
        (0.015, 0.070), (0.072, 0.025), (0.072, -0.025), (0.015, -0.070)
    ], segs=8, color=fur_light))
    shin = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.082, 0.0), (0.096, -0.12), (0.086, -0.24), (0.072, -0.36)
    ], segs=10, color=fur_dark, rx_scale=0.98, rz_scale=1.06), amp=0.016, freq=24.0))
    foot_paw = upload_mesh(make_lathe([
        (0.064, -0.08), (0.094, 0.02), (0.106, 0.13), (0.086, 0.21), (0.024, 0.25)
    ], segs=8, color=fur_dark, rx_scale=1.12, rz_scale=0.55))
    bear_claw = upload_mesh(make_lathe([
        (0.018, 0.0), (0.014, 0.045), (0.004, 0.095)
    ], segs=5, color=bone_ivory))
    tendril_seg = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.034, 0.0), (0.019, -0.042), (0.029, -0.082), (0.012, -0.125)
    ], segs=6, color=(0.82, 0.20, 0.30), rx_scale=1.32, rz_scale=0.36, uv_u_repeat=2.0), amp=0.012, freq=36.0))

    # Wind Waker ReDead-tapered spindly-base bear head with MAULED / EATEN-OFF BLOODY SNOUT HOLE!
    head_cranium = upload_mesh(displace_sherpa_bumps(make_lathe([
        (0.052, -0.04), (0.105, 0.03), (0.195, 0.13), (0.20, 0.24), (0.13, 0.32), (0.01, 0.35)
    ], segs=12, color=fur_light, rx_scale=1.06, rz_scale=1.00), amp=0.018, freq=24.0))
    snout_hole_void = upload_mesh(make_lathe([
        (0.01, 0.0), (0.088, 0.02), (0.108, 0.055), (0.072, 0.065)
    ], segs=8, color=(0.07, 0.01, 0.02), rx_scale=1.12, rz_scale=0.92))
    snout_gore_rim = upload_mesh(make_lathe([
        (0.118, 0.0), (0.132, 0.04), (0.095, 0.075)
    ], segs=8, color=blood_fresh, rx_scale=1.14, rz_scale=0.95))
    snout_remnant = upload_mesh(make_octa_puff(0.055, pink_snout))
    face_flesh_bit = upload_mesh(make_lathe([
        (0.022, 0.0), (0.014, -0.045), (0.004, -0.095)
    ], segs=4, color=blood_fresh))
    tooth = upload_mesh(make_box(0.022, 0.036, 0.02, bone_ivory))
    eye_white = upload_mesh(make_octa_puff(0.068, eye_wht))
    eye_ring = upload_mesh(make_octa_puff(0.040, eye_iris))
    eye_dot = upload_mesh(make_octa_puff(0.025, eye_pupil))
    eye_glint = upload_mesh(make_octa_puff(0.011, (1.00, 0.98, 1.00)))
    brow = upload_mesh(make_box(0.115, 0.034, 0.05, fur_dark))
    ear_outer = upload_mesh(make_lathe([(0.085, 0.0), (0.055, 0.09), (0.01, 0.14)], segs=5, color=fur_light, rz_scale=0.55))
    ear_inner = upload_mesh(make_lathe([(0.055, 0.01), (0.035, 0.07), (0.008, 0.11)], segs=5, color=pink_soft, rz_scale=0.45))

    # RAW UNCOOKED TURKEY MAUL (slid over Ham-Bear's LEFT fist like a massive raw poultry boxing glove!)
    tk_skin  = (0.97, 0.85, 0.84)   # Raw uncooked pinkish-white turkey skin
    tk_blush = (0.93, 0.72, 0.75)   # Subtle raw pink poultry flesh undertone
    tk_cav   = (0.56, 0.10, 0.16)   # Hollow raw cavity opening where left fist enters!
    turkey_body = upload_mesh(make_lathe([
        (0.135, 0.06), (0.185, -0.04), (0.205, -0.17), (0.170, -0.30), (0.095, -0.39), (0.015, -0.43)
    ], segs=10, color=tk_skin, rx_scale=0.96, rz_scale=1.12))
    turkey_cavity_rim = upload_mesh(make_lathe([
        (0.142, 0.04), (0.155, 0.08), (0.110, 0.06)
    ], segs=9, color=tk_cav, rx_scale=0.96, rz_scale=1.08))
    turkey_drum_meat = upload_mesh(make_lathe([
        (0.048, 0.0), (0.088, 0.07), (0.082, 0.16), (0.042, 0.23), (0.022, 0.26)
    ], segs=8, color=tk_blush, rx_scale=1.05, rz_scale=1.0))
    turkey_drum_bone = upload_mesh(make_lathe([
        (0.022, 0.0), (0.019, 0.08), (0.024, 0.13)
    ], segs=6, color=bone_ivory))
    turkey_knuckle = upload_mesh(make_octa_puff(0.030, bone_ivory))
    turkey_wing = upload_mesh(make_lathe([
        (0.042, 0.0), (0.060, -0.07), (0.044, -0.15), (0.016, -0.20)
    ], segs=6, color=tk_skin, rx_scale=0.55, rz_scale=1.15))
    turkey_tail = upload_mesh(make_lathe([(0.055, 0.0), (0.038, 0.05), (0.008, 0.09)], segs=5, color=tk_blush))

    return {
        "torso_upper": torso_upper, "torso_lower": torso_lower, "belly_patch": belly_patch,
        "chest_gore_rim": chest_gore_rim, "pelvis_gore_rim": pelvis_gore_rim,
        "blood_stain": blood_stain, "blood_drip": blood_drip, "tail_puff": tail_puff,
        "coil_tuft": coil_tuft, "coil_tuft_hi": coil_tuft_hi,
        "wool_bobble": wool_bobble, "wool_bobble_mid": wool_bobble_mid,
        "spine_vert": spine_vert, "spine_disc": spine_disc, "spine_spike": spine_spike, "spine_wing": spine_wing,
        "neck_vert": neck_vert, "neck_sinew": neck_sinew,
        "rib_head": rib_head, "rib_back": rib_back, "rib_front": rib_front,
        "flesh_strip_long": flesh_strip_long, "flesh_strip_short": flesh_strip_short,
        "shoulder_delt": shoulder_delt,
        "upper_arm": upper_arm, "elbow": elbow, "forearm": forearm,
        "hand": fist, "fist_pad": fist_pad,
        "thigh": thigh, "knee": knee, "shin": shin, "foot_paw": foot_paw,
        "bear_claw": bear_claw, "tendril_seg": tendril_seg,
        "head_cranium": head_cranium,
        "snout_hole_void": snout_hole_void, "snout_gore_rim": snout_gore_rim,
        "snout_remnant": snout_remnant, "face_flesh_bit": face_flesh_bit, "tooth": tooth,
        "eye_white": eye_white, "eye_ring": eye_ring, "eye_dot": eye_dot, "eye_glint": eye_glint, "brow": brow,
        "ear_outer": ear_outer, "ear_inner": ear_inner,
        "turkey_body": turkey_body, "turkey_cavity_rim": turkey_cavity_rim,
        "turkey_drum_meat": turkey_drum_meat, "turkey_drum_bone": turkey_drum_bone,
        "turkey_knuckle": turkey_knuckle, "turkey_wing": turkey_wing, "turkey_tail": turkey_tail,
    }


# ---------------------------------------------------------------------------
# Ham-Bear Animation Curves (Extreme Rocking Split-Spine Wave Walk + Boxing!)
# ---------------------------------------------------------------------------

def eval_ham_bear_pose(state: str, u: float, walk_phase: float, t: float) -> tuple:
    """Returns (Pose, py_off, fwd_step_delta, active_hitbox_socket_or_None)."""
    # Shared Silent Hill violent head & limb micro-twitches (active across all states, strongest in HAM_WALK)
    h_snap_r, h_shud_r = _sh_twitch(t, slot_dur=0.22, prob=0.58, seed=17)
    h_snap_y, h_shud_y = _sh_twitch(t, slot_dur=0.19, prob=0.50, seed=43)
    h_snap_p, h_shud_p = _sh_twitch(t, slot_dur=0.27, prob=0.44, seed=71)

    # Independent Polyrhythmic Slinky-Spring Head Wave (1.37x off-cadence vs body -> elastic, unsettled, consistent!)
    _ph_h = t * 8.9 + 0.85
    _h_slink_r = float(np.tanh(1.80 * np.sin(_ph_h + 0.38 * np.sin(_ph_h * 1.91))))
    _h_slink_y = float(np.tanh(1.65 * np.cos(_ph_h * 0.83 + 0.30 * np.cos(_ph_h * 2.33))))
    _h_slink_p = float(np.tanh(1.55 * np.sin(_ph_h * 1.19 + 0.45)))

    # EXAGGERATED DEMONIC SILENT HILL BACK-BEND BASELINE:
    # Hips thrust WAY forward (+0.44), back arched ~60 deg backward (-1.32), shoulders retracted back & down,
    # arms hanging straight down toward the floor completely BEHIND his torso & hips!
    ARCH_LEAN   = -1.32
    ARCH_PELVIS = 0.44
    ARCH_WZ     = -0.10
    ARCH_SH_Y   = -0.06
    ARCH_SH_Z   = -0.09
    ARCH_SWING  = 1.88
    ARCH_ELB    = 0.14
    ARCH_HP     = 0.56

    if state == "HAM_WALK":
        # Exaggerated demonic Silent Hill back-bend walk + EXTREME rocking side bends + erratic twitches!
        ph = walk_phase
        ph_w = ph + 0.42 * float(np.sin(ph * 1.63)) + 0.24 * float(np.cos(ph * 2.71))
        s1 = float(np.tanh(1.90 * np.sin(ph_w)))
        c1 = float(np.tanh(1.65 * np.cos(ph_w + 0.28 * np.sin(ph * 2.13))))
        bounce = abs(float(np.sin(ph))) ** 0.72
        arm_r_jerk, arm_r_shud = _sh_twitch(t, slot_dur=0.18, prob=0.46, seed=101)
        arm_l_jerk, arm_l_shud = _sh_twitch(t, slot_dur=0.21, prob=0.46, seed=137)
        body_jerk, body_shud   = _sh_twitch(t, slot_dur=0.26, prob=0.40, seed=173)

        # Shoulder blades pulled WAY BACK & DOWN, rolling in irregular opposite circles with sudden violent shrugs
        sh_r_y = ARCH_SH_Y + 0.10 * s1 + 0.050 * arm_r_jerk
        sh_l_y = ARCH_SH_Y - 0.10 * s1 + 0.050 * arm_l_jerk
        sh_r_z = ARCH_SH_Z + 0.075 * c1 + 0.040 * arm_r_shud
        sh_l_z = ARCH_SH_Z - 0.075 * c1 + 0.040 * arm_l_shud

        # Arms hang straight DOWN toward the floor FAR BEHIND his arched torso, waving in creepy opposite circles!
        arm_r = ArmPose(
            mode="fk",
            swing=ARCH_SWING - 0.34 * s1 + 0.26 * c1 + 0.26 * arm_r_jerk + 0.08 * arm_r_shud,
            yaw=0.06 + 0.20 * c1 + 0.20 * arm_r_jerk,
            roll=0.46 + 0.34 * s1 + 0.22 * arm_r_jerk,
            elbow=float(np.clip(ARCH_ELB + 0.36 * max(0.0, s1) + 0.36 * arm_r_jerk + 0.12 * arm_r_shud, 0.05, 1.35)),
        )
        arm_l = ArmPose(
            mode="fk",
            swing=ARCH_SWING + 0.34 * s1 - 0.26 * c1 + 0.26 * arm_l_jerk + 0.08 * arm_l_shud,
            yaw=-0.06 - 0.20 * c1 - 0.20 * arm_l_jerk,
            roll=-0.46 + 0.34 * s1 - 0.22 * arm_l_jerk,
            elbow=float(np.clip(ARCH_ELB + 0.36 * max(0.0, -s1) + 0.36 * arm_l_jerk + 0.12 * arm_l_shud, 0.05, 1.35)),
        )

        # Forward-thrust hips + demonic arched spine + EXTREME accordion rocking side-to-side bends!
        l_lift = max(0.0, float(np.sin(ph_w)))
        r_lift = max(0.0, -float(np.sin(ph_w)))
        pose = Pose(
            py_off=0.46 + 0.085 * bounce + 0.025 * abs(body_jerk),
            torso_lean=ARCH_LEAN - 0.10 * bounce + 0.14 * body_jerk,
            torso_twist=0.40 * c1 + 0.18 * body_jerk + 0.06 * body_shud,
            pelvis_pitch=ARCH_PELVIS + 0.05 * bounce,
            pelvis_roll=-0.32 * s1 - 0.12 * body_jerk,
            rag_roll=0.64 * s1 + 0.18 * body_jerk,
            waist_x_off=0.115 * s1 + 0.03 * body_jerk,
            waist_z_off=ARCH_WZ,
            # Polyrhythmic slinky-spring head wave (off-cadence from body!) + VIOLENT Silent Hill snaps!
            head_pitch=ARCH_HP + 0.24 * _h_slink_p + 0.10 * bounce + 0.22 * h_snap_p + 0.09 * h_shud_p,
            head_yaw=0.34 * _h_slink_y - 0.14 * c1 + 0.34 * h_snap_y + 0.14 * h_shud_y,
            head_roll=0.44 * _h_slink_r - 0.18 * s1 + 0.42 * h_snap_r + 0.16 * h_shud_r,
            sh_r_y=sh_r_y, sh_l_y=sh_l_y, sh_r_z=sh_r_z, sh_l_z=sh_l_z,
            foot_lunge=True,
            leg_l_ang=-0.58 - 0.48 * l_lift + 0.18 * r_lift,
            leg_r_ang=-0.58 - 0.48 * r_lift + 0.18 * l_lift,
            leg_l_roll=-0.15,
            leg_r_roll=0.15,
            knee_l_ang=0.84 + 0.65 * l_lift,
            knee_r_ang=0.84 + 0.65 * r_lift,
            arm_r=arm_r,
            arm_l=arm_l,
        )
        return pose, pose.py_off, 0.0, None

    elif state == "HAM_DASH":
        # CREEPY WOBBLY-NECK SAKURAI BURST-DASH (handoff into HAM_BITE at u=0.78 if close, else hard braking skid!):
        # 1. 0.00-0.22: Violent predatory crouch-launch — chest whips forward while spindly skull LAGS back!
        # 2. 0.22-0.78: Feral burst-sprint (+2.25m) with wobbly skeleton neck whipping wildly side-to-side!
        # 3. 0.78-1.00: If not close enough to bite: hard braking skid -> skull whips forward from inertia -> back to arch!
        step_d = heval(u, [
            (0.00, 0.00, 0.0),
            (0.20, 0.24, 2.6),   # Crisp crouch-launch
            (0.78, 2.25, 2.8),   # Handoff point into HAM_BITE (u=0.78)!
            (0.90, 2.48, 0.4),   # Hard braking skid if stopping as a dash
            (1.00, 2.48, 0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.47,  0.0),
            (0.22, 0.42, -0.1),
            (0.78, 0.43,  0.0),  # Exact match to HAM_BITE(u=0.00)!
            (0.90, 0.40,  0.0),  # Braking dip
            (1.00, 0.47,  0.0),
        ])
        # Stride waves fade smoothly to exact pose at u=0.78 so HAM_DASH(0.78) == HAM_BITE(0.00) with zero pop!
        _d_env = float(np.clip(u / 0.16, 0.0, 1.0)) * float(np.clip((0.78 - u) / 0.14, 0.0, 1.0))
        w_str = float(np.sin(u * np.pi * 3.0)) * _d_env
        # Violent wobbly skeleton neck: lags behind on launch, whips wildly during dash, jerks forward on brake!
        _neck_wob_y = float(np.sin(u * np.pi * 6.0)) * 0.48 * _d_env + 0.34 * h_snap_y * _d_env
        _neck_wob_r = float(np.cos(u * np.pi * 6.0)) * 0.56 * _d_env + 0.42 * h_snap_r * _d_env
        _neck_wob_p = float(np.sin(u * np.pi * 5.0)) * 0.32 * _d_env + 0.24 * h_snap_p * _d_env

        arm_r = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, ARCH_SWING, 0.0), (0.24, 1.42, 0.0), (0.78, 1.32, 0.0), (1.00, ARCH_SWING, 0.0)]),
            yaw=heval(u, [(0.00, 0.12, 0.0), (0.24, -0.35, 0.0), (0.78, -0.32, 0.0), (1.00, 0.12, 0.0)]),
            roll=heval(u, [(0.00, 0.52, 0.0), (0.24, 0.92, 0.0), (0.78, 0.88, 0.0), (1.00, 0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.24, 0.72, 0.0), (0.78, 0.72, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, ARCH_SWING, 0.0), (0.24, 1.48, 0.0), (0.78, 1.36, 0.0), (1.00, ARCH_SWING, 0.0)]),
            yaw=heval(u, [(0.00, -0.12, 0.0), (0.24, 0.28, 0.0), (0.78, 0.26, 0.0), (1.00, -0.12, 0.0)]),
            roll=heval(u, [(0.00, -0.52, 0.0), (0.24, -0.88, 0.0), (0.78, -0.84, 0.0), (1.00, -0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.24, 0.65, 0.0), (0.78, 0.65, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        pose = Pose(
            py_off=py_off,
            torso_lean=heval(u, [(0.00, ARCH_LEAN, 0.0), (0.24, 0.78, 0.0), (0.78, 0.72, 0.0), (0.90, 0.45, 0.0), (1.00, ARCH_LEAN, 0.0)]),
            torso_twist=0.34 * w_str,
            pelvis_pitch=heval(u, [(0.00, ARCH_PELVIS, 0.0), (0.24, -0.26, 0.0), (0.78, -0.22, 0.0), (1.00, ARCH_PELVIS, 0.0)]),
            rag_roll=0.28 * w_str,
            waist_z_off=heval(u, [(0.00, ARCH_WZ, 0.0), (0.24, 0.06, 0.0), (0.78, 0.06, 0.0), (1.00, ARCH_WZ, 0.0)]),
            # Skull lags back on launch (+0.48), whips wildly during sprint, snaps forward on brake (-0.65)!
            head_pitch=heval(u, [(0.00, ARCH_HP, 0.0), (0.16, 0.48, 0.0), (0.45, -0.35, 0.0), (0.78, -0.35, 0.0), (0.90, -0.68, 0.0), (1.00, ARCH_HP, 0.0)]) + _neck_wob_p,
            head_yaw=_neck_wob_y,
            head_roll=_neck_wob_r,
            sh_r_z=ARCH_SH_Z, sh_l_z=ARCH_SH_Z, sh_r_y=ARCH_SH_Y, sh_l_y=ARCH_SH_Y,
            foot_lunge=True,
            leg_l_ang=-0.46 + 0.78 * w_str,
            leg_r_ang=-0.46 - 0.78 * w_str,
            leg_l_roll=-0.18, leg_r_roll=0.18,
            knee_l_ang=0.76 + 0.48 * max(0.0, -w_str),
            knee_r_ang=0.76 + 0.48 * max(0.0, w_str),
            arm_r=arm_r, arm_l=arm_l,
        )
        return pose, py_off, step_d, None

    elif state == "HAM_BITE":
        # SAKURAI VIOLENT WOBBLY-NECK SKULL BITE (flows seamlessly out of HAM_DASH at u=0.78!):
        # 1. 0.00-0.28: Cobra-coil — yanks spindly neck & bloody maw WAY back with ramping Smash charge tremor!
        # 2. 0.28-0.39: 3-FRAME NUCLEAR VIPER CHOMP — spine folds violently forward (+1.18), skull/maw rockets
        #               straight ahead (+0.95m lunge) with active 3D head hitbox!
        # 3. 0.39-0.64: Rabid side-to-side skull thrash + damped back-leg recoil jiggle!
        # 4. 0.64-1.00: Snappy boxer peel-back into demonic back-bend stance.
        z_env = float(np.clip((u - 0.84) / 0.14, 0.0, 1.0))
        _b_chg = float(np.clip((u - 0.12) / 0.14, 0.0, 1.0)) * float(np.clip((0.29 - u) / 0.03, 0.0, 1.0)) * float(np.sin(t * 82.0))
        if u > 0.39:
            _bdt = (u - 0.39) * 1.15
            _b_env = float(np.exp(-6.2 * _bdt)) * float(np.clip((0.66 - u) / 0.06, 0.0, 1.0))
            _thrash_y = _b_env * float(np.sin(_bdt * 52.0))
            _thrash_r = _b_env * float(np.cos(_bdt * 48.0))
            _leg_jig = _b_env * float(np.sin(_bdt * 40.0))
        else:
            _thrash_y = _thrash_r = _leg_jig = 0.0

        step_d = heval(u, [
            (0.00,  0.00,  0.0),
            (0.26, -0.18, -0.4),  # Cobra-coil back
            (0.39,  0.96, 12.0),  # 3-FRAME VIOLENT CHOMP LUNGE!
            (0.46,  1.06,  0.3),  # Overshoot skid
            (0.64,  1.00,  0.0),
            (0.86,  0.76, -0.4),  # Snappy peel-back
            (1.00,  0.76,  0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.43,  0.0),   # Exact match to HAM_DASH(0.78)!
            (0.26, 0.46,  0.2),   # Rears slightly up like a cobra
            (0.39, 0.37, -1.5),   # Drops low into biting lunge
            (0.64, 0.39,  0.0),
            (0.86, 0.48,  0.1),
            (1.00, 0.47,  0.0),
        ]) + 0.015 * _leg_jig
        arm_r = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, 1.32, 0.0), (0.26, 1.15, 0.0), (0.39, 1.65, 6.0), (0.64, 1.50, 0.0), (0.86, ARCH_SWING, 0.0), (1.00, ARCH_SWING, 0.0)]),
            yaw=heval(u, [(0.00, -0.32, 0.0), (0.26, -0.58, 0.0), (0.39, -0.72, 0.0), (0.86, 0.12, 0.0), (1.00, 0.12, 0.0)]),
            roll=heval(u, [(0.00, 0.88, 0.0), (0.26, 1.15, 0.0), (0.39, 1.25, 0.0), (0.86, 0.52, 0.0), (1.00, 0.52, 0.0)]),
            elbow=heval(u, [(0.00, 0.72, 0.0), (0.26, 0.85, 0.0), (0.39, 0.55, 0.0), (0.86, ARCH_ELB, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, 1.36, 0.0), (0.26, 1.20, 0.0), (0.39, 1.68, 6.0), (0.64, 1.52, 0.0), (0.86, ARCH_SWING, 0.0), (1.00, ARCH_SWING, 0.0)]),
            yaw=heval(u, [(0.00, 0.26, 0.0), (0.26, 0.55, 0.0), (0.39, 0.68, 0.0), (0.86, -0.12, 0.0), (1.00, -0.12, 0.0)]),
            roll=heval(u, [(0.00, -0.84, 0.0), (0.26, -1.12, 0.0), (0.39, -1.22, 0.0), (0.86, -0.52, 0.0), (1.00, -0.52, 0.0)]),
            elbow=heval(u, [(0.00, 0.65, 0.0), (0.26, 0.80, 0.0), (0.39, 0.50, 0.0), (0.86, ARCH_ELB, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        pose = Pose(
            py_off=py_off,
            torso_lean=heval(u, [
                (0.00,  0.72,  0.0),  # Exact match to HAM_DASH(0.78)!
                (0.26, -0.38, -2.5),  # Rears spine back like a striking cobra!
                (0.39,  1.18, 22.0),  # 3-FRAME NUCLEAR FORWARD CHOMP!
                (0.45,  1.28,  0.0),  # Overshoot bite
                (0.52,  1.10,  0.0),  # Elastic recoil
                (0.64,  1.02,  0.0),
                (0.86, ARCH_LEAN - 0.10, -0.8),
                (1.00, ARCH_LEAN,  0.0),
            ]) + 0.04 * _b_chg,
            torso_twist=0.18 * _thrash_y + 0.05 * _b_chg,
            pelvis_pitch=heval(u, [(0.00, -0.22, 0.0), (0.26, 0.24, 0.0), (0.39, 0.08, -1.5), (0.64, 0.04, 0.0), (0.86, ARCH_PELVIS, 0.0), (1.00, ARCH_PELVIS, 0.0)]),
            rag_roll=0.22 * _thrash_r,
            waist_z_off=heval(u, [(0.00, 0.06, 0.0), (0.26, -0.10, 0.0), (0.39, 0.16, 0.0), (0.64, 0.12, 0.0), (0.86, ARCH_WZ, 0.0), (1.00, ARCH_WZ, 0.0)]),
            # Spindly neck whips from +0.72 coiled back -> -0.85 rammed forward + rabid side-to-side thrash!
            head_pitch=heval(u, [
                (0.00, -0.35,  0.0),
                (0.26,  0.72,  1.5),  # Jaw reared skyward!
                (0.39, -0.86, -24.0), # VIOLENT VIPER CHOMP FORWARD!
                (0.45, -0.96,  0.0),
                (0.64, -0.74,  0.0),
                (0.86, ARCH_HP, 0.0),
                (1.00, ARCH_HP, 0.0),
            ]) + 0.10 * _b_chg + 0.16 * h_snap_p * z_env,
            head_yaw=0.58 * _thrash_y + 0.08 * _b_chg + 0.20 * h_snap_y * z_env,
            head_roll=0.64 * _thrash_r + 0.22 * h_snap_r * z_env,
            sh_r_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.26, -0.14, 0.0), (0.39, -0.18, 0.0), (0.86, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_l_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.26, -0.14, 0.0), (0.39, -0.18, 0.0), (0.86, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_r_y=ARCH_SH_Y, sh_l_y=ARCH_SH_Y,
            foot_lunge=True,
            leg_r_ang=heval(u, [(0.00, -0.46, 0.0), (0.26, -0.62, 0.0), (0.39, -1.06, 0.0), (0.64, -1.00, 0.0), (0.86, -0.46, 0.0), (1.00, -0.46, 0.0)]) - 0.05 * _leg_jig,
            leg_l_ang=heval(u, [(0.00, -0.46, 0.0), (0.26, -0.30, 0.0), (0.39,  1.05, 10.0), (0.64,  0.98, 0.0), (0.86, -0.46, 0.0), (1.00, -0.46, 0.0)]) + 0.18 * _leg_jig,
            leg_l_roll=-0.18, leg_r_roll=0.18,
            knee_r_ang=heval(u, [(0.00, 0.76, 0.0), (0.26, 0.96, 0.0), (0.39, 1.44, 0.0), (0.64, 1.38, 0.0), (0.86, 0.76, 0.0), (1.00, 0.76, 0.0)]) + 0.10 * _leg_jig,
            knee_l_ang=heval(u, [(0.00, 0.76, 0.0), (0.26, 0.88, 0.0), (0.39, 0.12, -8.0), (0.64, 0.18, 0.0), (0.86, 0.76, 0.0), (1.00, 0.76, 0.0)]) + 0.20 * abs(_leg_jig),
            arm_r=arm_r, arm_l=arm_l,
        )
        hit = "head" if (0.30 < u < 0.56) else None
        return pose, py_off, step_d, hit

    elif state == "HAM_GRAB":
        # TRUE 2-SKELETON DARK SOULS GRAB (beats GUARD!):
        # 1. 0.00-0.34: Lunges forward with wide outstretched claw to snatch Mr. Teehee (active 0.18-0.34).
        # 2. 0.34-0.76: Hoists victim up in front of his bloody snout, shaking her violently & chomping twice!
        # 3. 0.76-1.00: YEET THROW — whips arm & torso violently forward, hurling her into LAUNCHED + ground bounce!
        z_env = float(np.clip((u - 0.86) / 0.12, 0.0, 1.0))
        _shk = float(np.sin((u - 0.34) * 56.0)) if (0.34 < u < 0.74) else 0.0
        _chp = float(np.sin((u - 0.38) * 28.0)) if (0.38 < u < 0.72) else 0.0
        step_d = heval(u, [
            (0.00, 0.00,  0.0),
            (0.14, -0.14, -0.5),
            (0.28, 0.88,  7.5),   # Snatch lunge!
            (0.36, 0.94,  0.0),   # Planted while hoisting & shaking
            (0.72, 0.86, -0.4),
            (0.80, 1.08,  3.0),   # Forward yeet throw step!
            (1.00, 0.90,  0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.47,  0.0),
            (0.28, 0.42,  0.0),
            (0.46, 0.50,  0.0),   # Rears tall while hoisting victim
            (0.76, 0.44,  0.0),
            (1.00, 0.47,  0.0),
        ])
        arm_r = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00, ARCH_SWING, 0.0),
                (0.14,  1.25,      0.0),   # Cocked back wide
                (0.28, -0.95,    -10.0),   # Lunging forward snatch!
                (0.46, -1.62,      0.0),   # Hoists victim high in front of jaw!
                (0.70, -1.55,      0.0),
                (0.80, -0.35,     14.0),   # VIOLENT YEET THROW FORWARD!
                (1.00, ARCH_SWING, 0.0),
            ]) + 0.14 * _shk,
            yaw=heval(u, [(0.00, 0.12, 0.0), (0.14, -0.75, 0.0), (0.28, 0.28, 0.0), (0.72, 0.25, 0.0), (0.80, 0.65, 0.0), (1.00, 0.12, 0.0)]) + 0.34 * _shk,
            roll=heval(u, [(0.00, 0.52, 0.0), (0.14, 1.05, 0.0), (0.46, 0.22, 0.0), (0.80, 0.45, 0.0), (1.00, 0.52, 0.0)]) + 0.25 * _shk,
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.28, 0.25, 0.0), (0.46, 0.72, 0.0), (0.70, 0.68, 0.0), (0.80, 0.12, 0.0), (1.00, ARCH_ELB, 0.0)]),
            thrust_z=heval(u, [(0.00, 0.0, 0.0), (0.28, 0.12, 0.0), (0.80, 0.12, 0.0), (1.00, 0.0, 0.0)]),
        )
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, ARCH_SWING, 0.0), (0.28, -0.65, 0.0), (0.46, 0.65, 0.0), (0.80, 1.35, 0.0), (1.00, ARCH_SWING, 0.0)]),
            yaw=heval(u, [(0.00, -0.12, 0.0), (0.28, -0.35, 0.0), (0.80, 0.35, 0.0), (1.00, -0.12, 0.0)]),
            roll=heval(u, [(0.00, -0.52, 0.0), (0.28, -0.85, 0.0), (1.00, -0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.46, 0.75, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        pose = Pose(
            py_off=py_off,
            torso_lean=heval(u, [(0.00, ARCH_LEAN, 0.0), (0.28, 0.68, 0.0), (0.46, 0.15, 0.0), (0.70, 0.25, 0.0), (0.80, 0.92, 0.0), (1.00, ARCH_LEAN, 0.0)]),
            torso_twist=heval(u, [(0.00, 0.0, 0.0), (0.14, -0.45, 0.0), (0.28, 0.25, 0.0), (0.72, -0.35, 0.0), (0.80, 0.68, 0.0), (1.00, 0.0, 0.0)]) + 0.26 * _shk,
            pelvis_pitch=heval(u, [(0.00, ARCH_PELVIS, 0.0), (0.28, 0.12, 0.0), (0.46, 0.32, 0.0), (0.80, 0.05, 0.0), (1.00, ARCH_PELVIS, 0.0)]),
            rag_roll=0.18 * _shk,
            waist_z_off=heval(u, [(0.00, ARCH_WZ, 0.0), (0.28, 0.08, 0.0), (0.80, 0.12, 0.0), (1.00, ARCH_WZ, 0.0)]),
            head_pitch=heval(u, [(0.00, ARCH_HP, 0.0), (0.28, -0.25, 0.0), (0.46, -0.55, 0.0), (0.80, -0.35, 0.0), (1.00, ARCH_HP, 0.0)]) + 0.42 * _chp + 0.18 * h_snap_p * z_env,
            head_yaw=0.45 * _shk + 0.22 * h_snap_y * z_env,
            head_roll=0.40 * _shk + 0.24 * h_snap_r * z_env,
            sh_r_y=ARCH_SH_Y, sh_l_y=ARCH_SH_Y, sh_r_z=ARCH_SH_Z, sh_l_z=ARCH_SH_Z,
            foot_lunge=True,
            leg_l_ang=heval(u, [(0.00, -0.46, 0.0), (0.28, -0.78, 0.0), (0.80, -0.82, 0.0), (1.00, -0.46, 0.0)]),
            leg_r_ang=heval(u, [(0.00, -0.46, 0.0), (0.28,  0.42, 0.0), (0.80,  0.52, 0.0), (1.00, -0.46, 0.0)]),
            leg_l_roll=-0.18, leg_r_roll=0.18,
            knee_l_ang=heval(u, [(0.00, 0.76, 0.0), (0.28, 1.15, 0.0), (0.80, 1.18, 0.0), (1.00, 0.76, 0.0)]),
            knee_r_ang=heval(u, [(0.00, 0.76, 0.0), (0.28, 0.55, 0.0), (0.80, 0.48, 0.0), (1.00, 0.76, 0.0)]),
            arm_r=arm_r, arm_l=arm_l,
        )
        hit = "grab_r" if (0.18 < u < 0.36) else None
        return pose, py_off, step_d, hit

    elif state == "BELLY_PAT":
        # Starts & ends in arched back-bend: leans back even further, slapping his exposed bony ribs & open cavity!
        pat_env = heval(u, [(0.00, 0.0, 0.0), (0.14, 1.0, 0.0), (0.86, 1.0, 0.0), (1.00, 0.0, 0.0)])
        pat_r = max(0.0, float(np.sin(u * 4.0 * np.pi))) * pat_env
        pat_l = max(0.0, float(np.sin(u * 4.0 * np.pi + np.pi))) * pat_env
        sway = float(np.sin(u * 2.0 * np.pi)) * pat_env
        if pat_env > 0.08:
            arm_r = ArmPose(
                mode="ik",
                ik_target=(0.14, 0.52 + 0.06 * pat_r, 0.24 + 0.12 * (1.0 - pat_r)),
                ik_pole=(0.88, -0.12, 0.45),
            )
            arm_l = ArmPose(
                mode="ik",
                ik_target=(-0.14, 0.52 + 0.06 * pat_l, 0.24 + 0.12 * (1.0 - pat_l)),
                ik_pole=(-0.88, -0.12, 0.45),
            )
        else:
            arm_r = ArmPose(mode="fk", swing=ARCH_SWING, yaw=0.12, roll=0.52, elbow=ARCH_ELB)
            arm_l = ArmPose(mode="fk", swing=ARCH_SWING, yaw=-0.12, roll=-0.52, elbow=ARCH_ELB)
        pose = Pose(
            py_off=0.47 + 0.04 * abs(sway),
            torso_lean=ARCH_LEAN - 0.16 * pat_env - 0.06 * (pat_r + pat_l),
            torso_twist=0.28 * sway,
            pelvis_pitch=ARCH_PELVIS,
            pelvis_roll=-0.16 * sway,
            rag_roll=0.38 * sway,
            waist_x_off=0.06 * sway,
            waist_z_off=ARCH_WZ,
            head_pitch=ARCH_HP + 0.08 * pat_env + 0.16 * h_snap_p,
            head_yaw=0.22 * sway + 0.24 * h_snap_y + 0.08 * h_shud_y,
            head_roll=-0.18 * sway + 0.34 * h_snap_r + 0.10 * h_shud_r,
            sh_r_y=ARCH_SH_Y + 0.06 * pat_r, sh_l_y=ARCH_SH_Y + 0.06 * pat_l,
            sh_r_z=ARCH_SH_Z * (1.0 - 0.5 * pat_env), sh_l_z=ARCH_SH_Z * (1.0 - 0.5 * pat_env),
            foot_lunge=True,
            leg_l_ang=-0.46, leg_r_ang=-0.46,
            leg_l_roll=-0.16, leg_r_roll=0.16,
            knee_l_ang=0.76, knee_r_ang=0.76,
            arm_r=arm_r, arm_l=arm_l,
        )
        return pose, pose.py_off, 0.0, None

    elif state == "CRAB_KICK":
        # Drunken-master zombie -> MUSCLES-GIVING-OUT FALL -> VERTICAL HANDSTAND -> SLOW BACK-BENDING BRIDGE DESCENT!
        # 1. 0.00-0.27: Erratic zombie twitching -> back collapses deeper as muscles give out, accelerating backward onto hand_r.
        # 2. 0.27-0.34: Impact + rapid deceleration + SPRING COMPRESSION on hand_r.
        # 3. 0.34-0.46: Explosive spring rebound UP, smoothly decelerating into weightless vertical handstand apex (~2.04m kick).
        # 4. 0.46-0.76: SLOW, CREEPY BACK-BENDING DESCENT! Spine arches deeply into a contorted one-arm bridge while
        #               hand_r stays planted on the ground and foot_r lowers slowly to touch down BEFORE hand_r lifts!
        # 5. 0.76-1.00: Foot_l plants -> hand_r peels off the dirt -> torso rises smoothly back into demonic back-bend!
        z_env = float(np.clip(1.0 - (u - 0.08) / 0.09, 0.0, 1.0)) + float(np.clip((u - 0.88) / 0.10, 0.0, 1.0))
        z_env = min(1.0, z_env)
        TWO_PI = float(2.0 * np.pi)

        step_d = heval(u, [
            (0.00,  0.00,  0.0),
            (0.13, -0.04, -0.4),  # Slow creepy tipping point
            (0.24, -0.36, -4.2),  # VIOLENT accelerating backward whip onto hand_r!
            (0.31, -0.44, -0.2),  # Rapid deceleration on hand catch
            (0.41, -0.34, -0.5),  # Snappy vertical kick snap (still drifting continuously!)
            (0.48, -0.46, -3.5),  # Creeping apex -> hips tuck & accelerate over!
            (0.56, -0.82, -5.2),  # VIOLENT WHIP DOWN onto staggered wheel-spoke feet!
            (0.70, -1.14, -1.0),  # VOLDO EXTREME BACK-BEND FOLD (both feet planted!)
            (1.00, -1.20,  0.0),
        ])
        # Violent fast launch (0.31->0.41) + creeping crest (0.41->0.46) + steep gravity-whip descent (0.46->0.57)!
        py_off = heval(u, [
            (0.00, 0.47,  0.0),
            (0.13, 0.46, -0.20),  # Slow tipping hang
            (0.24, 0.39, -2.50),  # RAPID gravity whip down onto hand_r!
            (0.31, 0.28,  0.0),   # SPRING COMPRESSION bottom!
            (0.41, 1.09,  1.50),  # VIOLENT FAST UP-KICK (still rising through the kick!)
            (0.46, 1.14, -0.60),  # Creeping apex crest -> zero dead-stop!
            (0.51, 0.96, -5.20),  # Gravity catches -> hips tuck & accelerate hard downward!
            (0.57, 0.52, -3.80),  # FAST WHIPPING DESCENT onto dirt (zero overshoot!)
            (0.63, 0.42, -0.60),  # Cushioned 1-2 foot catch into Voldo fold
            (0.70, 0.40,  0.0),   # VOLDO EXTREME BACK-BEND FOLD bottom
            (0.86, 0.45,  0.40),  # Creepy Voldo hip-thrust slither rise!
            (1.00, 0.47,  0.0),
        ])
        pelvis_pitch = heval(u, [
            (0.00, ARCH_PELVIS,          0.0),
            (0.13,  0.58,               -0.1),  # Hips thrust forward at tipping point
            (0.24, -0.54,               -9.6),  # SNAPPY accelerating backward fall!
            (0.31, -0.84,               -2.0),  # Spring compression
            (0.41, -2.35,               -3.5),  # Explosive up-kick snap (continuous momentum!)
            (0.48, -3.72,               -18.0), # DEEP HIP TUCK accelerating rapidly over!
            (0.56, -4.68,               -14.0), # WHIPPING DOWN into staggered landing!
            (0.70,  0.76 - TWO_PI,      -2.0),  # VOLDO FOLD: hips thrust WAY forward (+0.76)
            (0.86,  0.62 - TWO_PI,       1.2),  # Undulating Voldo rise
            (1.00, ARCH_PELVIS - TWO_PI, 0.0),
        ])
        torso_lean = heval(u, [
            (0.00, ARCH_LEAN,  0.0),
            (0.12, -1.66,     -2.0),   # Back collapsing deeper as muscles give out!
            (0.19, -1.78,      0.0),   # MAX limp back-bend collapse right into the whip fall!
            (0.31, -1.04,      5.0),   # Spring compression
            (0.41, -0.54,      4.5),   # Snappy vertical line -> immediately starts tucking waist toward legs!
            (0.48,  0.88,      0.0),   # DEEP TUCKED HIP FOLD!
            (0.56, -0.68,     -20.0),  # VIOLENT WHIP unfurling out of hip tuck as foot_r slams down!
            (0.70, -2.36,      0.0),   # ULTRA-FLEXIBLE VOLDO FOLD (head hanging down behind knees/heels!)
            (0.86, -1.85,      3.0),   # Slowly un-folding in a creepy back-bendy Voldo stand-up!
            (1.00, ARCH_LEAN,  0.0),
        ])
        spin_yaw = heval(u, [
            (0.00,  0.00,  0.0),
            (0.39,  0.00,  0.0),
            (0.48, -0.18, -1.2),
            (0.58, -0.24,  0.5),
            (0.80,  0.00,  0.0),
            (1.00,  0.00,  0.0),
        ])
        torso_twist = heval(u, [
            (0.00,  0.00, 0.0),
            (0.12, -0.24, 0.0),
            (0.24, -0.38, 0.0),
            (0.41, -0.24, -0.5),
            (0.51, -0.38, 0.0),
            (0.61, -0.16, 0.0),
            (0.75,  0.28, 0.0),
            (0.89, -0.18, 0.0),
            (1.00,  0.00, 0.0),
        ])
        pelvis_roll = heval(u, [
            (0.00,  0.00, 0.0),
            (0.31,  0.24, 0.0),
            (0.41,  0.54, 0.8),   # Still dropping non-kicking hip slightly through the creeping apex!
            (0.46,  0.60, -0.8),
            (0.51,  0.42, -3.2),
            (0.59,  0.14, -1.6),
            (0.75, -0.20, 0.0),
            (0.89,  0.12, 0.0),
            (1.00,  0.00, 0.0),
        ])
        rag_roll = heval(u, [
            (0.00,  0.00, 0.0),
            (0.24, -0.26, 0.0),
            (0.31, -0.34, 0.0),
            (0.41, -0.26, -0.6),
            (0.51, -0.48, 0.0),
            (0.61, -0.14, 0.0),
            (0.75,  0.32, 0.0),
            (0.89, -0.18, 0.0),
            (1.00,  0.00, 0.0),
        ])
        r_sw = heval(u, [
            (0.00, ARCH_SWING,          0.0),
            (0.12, 2.38,                1.8),
            (0.24, 2.95,                1.2),
            (0.31, 2.92,                0.6),
            (0.41, 3.62,                2.8),
            (0.48, 4.08,                11.0),
            (0.56, 6.75,                20.0),
            (0.70, 2.55 + TWO_PI,       0.0),
            (1.00, ARCH_SWING + TWO_PI, 0.0),
        ])
        r_elb = heval(u, [
            (0.00, ARCH_ELB, 0.0),
            (0.12, 0.12,     0.0),
            (0.24, 0.16,     5.8),   # Snappy impact bend!
            (0.31, 0.98,     0.0),   # MAX SPRING COMPRESSION!
            (0.41, 0.05,     0.3),   # Explosive lock-out into vertical kick!
            (0.48, 0.14,     0.8),
            (0.56, 0.22,     0.8),
            (0.70, 0.18,     0.0),
            (1.00, ARCH_ELB, 0.0),
        ])
        arm_r = ArmPose(
            mode="fk",
            swing=r_sw,
            yaw=heval(u, [(0.00, 0.12, 0.0), (0.24, -0.18, 0.0), (0.41, -0.12, 0.0), (0.56, -0.10, 0.0), (1.00, 0.12, 0.0)]),
            roll=heval(u, [(0.00, 0.52, 0.0), (0.24, 0.26, 0.0), (0.31, 0.44, 0.0), (0.41, 0.14, 0.0), (0.56, 0.16, 0.0), (0.70, 0.46, 0.0), (1.00, 0.52, 0.0)]),
            elbow=r_elb,
        )
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00, ARCH_SWING, 0.0),
                (0.12, 1.35,      -2.0),
                (0.24, -0.15,     -3.0),
                (0.41,  1.22,     -1.2),  # Keeps swinging smoothly through the creeping apex!
                (0.48,  1.02,     -0.8),
                (0.56,  1.20,      4.5),
                (0.70,  2.45,      0.0),
                (1.00, ARCH_SWING, 0.0),
            ]),
            yaw=heval(u, [(0.00, -0.12, 0.0), (0.41, -0.28, 0.0), (0.56, -0.25, 0.0), (1.00, -0.12, 0.0)]),
            roll=heval(u, [(0.00, -0.52, 0.0), (0.24, -0.62, 0.0), (0.41, -1.25, 0.0), (0.56, -1.05, 0.0), (0.70, -0.48, 0.0), (1.00, -0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.24, 0.50, 0.0), (0.41, 0.44, 0.0), (0.56, 0.52, 0.0), (0.70, 0.22, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        sh_r_y = heval(u, [
            (0.00, ARCH_SH_Y, 0.0),
            (0.24, -0.02,     0.0),
            (0.31, -0.15,     0.0),
            (0.41,  0.04,     0.0),
            (0.56,  0.00,     0.0),
            (0.70, -0.08,     0.0),
            (1.00, ARCH_SH_Y, 0.0),
        ])
        # WHIPPY STAGGERED WHEEL-SPOKE LEGS with ZERO mid-air stall (snappy 1-2 crack onto dirt!)
        leg_r_ang = heval(u, [
            (0.00, -0.46,   0.0),
            (0.12, -0.54,   0.0),
            (0.24, -0.58,   0.0),
            (0.31, -0.68,   0.0),
            (0.41,  0.52,  -5.0),   # Balance leg ALREADY unfolding downward as attacking leg peaks!
            (0.48, -0.85, -22.0),   # FIRST WHEEL SPOKE WHIPS DOWN HARD (no mid-air stall!)
            (0.56, -1.82,  -4.0),   # FOOT_R CRACKS FLAT INTO DIRT FIRST!
            (0.70, -0.82,   3.5),   # Deep bent Voldo-fold legs
            (1.00, -0.46,   0.0),
        ])
        knee_r_ang = heval(u, [
            (0.00, 0.76,  0.0),
            (0.12, 0.92,  0.0),
            (0.24, 1.48,  0.0),
            (0.31, 1.72,  0.0),
            (0.41, 1.62, -6.5),
            (0.48, 0.42, -5.0),
            (0.56, 0.50,  5.5),
            (0.70, 1.24,  0.0),
            (1.00, 0.76,  0.0),
        ])
        leg_l_ang = heval(u, [
            (0.00, -0.46,   0.0),
            (0.12, -0.58,  -0.8),
            (0.24, -1.25,  -4.8),
            (0.31, -1.48,  -1.5),
            (0.41, -0.32,  -1.8),   # VIOLENT UP-KICK SNAP -> continuous creeping sweep past vertical!
            (0.48, -0.46,  -4.5),   # Wide wheel-spoke split while foot_r whips down first!
            (0.55, -0.96, -18.5),   # WHIPPING DOWN VIOLENTLY as second spoke!
            (0.61, -1.62,   3.0),   # FOOT_L CRACKS DOWN SECOND (0.14s after foot_r)!
            (0.71, -0.82,   3.8),   # Deep bent Voldo-fold legs
            (1.00, -0.46,   0.0),
        ])
        knee_l_ang = heval(u, [
            (0.00, 0.76,  0.0),
            (0.12, 0.92,  0.0),
            (0.30, 1.54,  0.0),
            (0.41, 0.03,  0.5),     # Razor-straight snap kick -> immediately stays alive!
            (0.48, 0.14,  2.2),
            (0.55, 0.42,  6.0),
            (0.62, 0.86,  5.0),
            (0.71, 1.24,  0.0),
            (1.00, 0.76,  0.0),
        ])
        pose = Pose(
            py_off=py_off,
            spin_yaw=spin_yaw,
            torso_lean=torso_lean,
            torso_twist=torso_twist,
            pelvis_pitch=pelvis_pitch,
            pelvis_roll=pelvis_roll,
            rag_roll=rag_roll,
            waist_z_off=heval(u, [(0.00, ARCH_WZ, 0.0), (0.19, -0.14, 0.0), (0.41, -0.02, 0.0), (0.70, -0.16, 0.0), (1.00, ARCH_WZ, 0.0)]),
            head_pitch=heval(u, [(0.00, ARCH_HP, 0.0), (0.19, 0.10, 0.0), (0.31, 0.65, 0.0), (0.41, 0.78, 0.0), (0.56, 0.25, 0.0), (0.70, -0.25, 0.0), (1.00, ARCH_HP, 0.0)]) + 0.24 * h_snap_p * z_env,
            head_yaw=heval(u, [(0.00, 0.0, 0.0), (0.41, 0.30, 0.0), (0.56, 0.32, 0.0), (0.75, -0.22, 0.0), (1.00, 0.0, 0.0)]) + 0.34 * h_snap_y * z_env,
            head_roll=heval(u, [(0.00, 0.0, 0.0), (0.75, 0.28, 0.0), (1.00, 0.0, 0.0)]) + 0.40 * h_snap_r * z_env + 0.14 * h_shud_r * z_env,
            sh_r_y=sh_r_y,
            sh_l_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.41, 0.08, 0.0), (0.56, 0.06, 0.0), (0.70, -0.08, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_r_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.31, -0.14, 0.0), (0.41, -0.04, 0.0), (0.56, -0.06, 0.0), (0.70, -0.14, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_l_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.70, -0.14, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            foot_lunge=True,
            leg_l_ang=leg_l_ang,
            leg_r_ang=leg_r_ang,
            leg_l_roll=heval(u, [(0.00, -0.16, 0.0), (0.41, -0.16, 0.0), (0.56, -0.26, 0.0), (0.70, -0.24, 0.0), (1.00, -0.16, 0.0)]),
            leg_r_roll=heval(u, [(0.00, 0.18, 0.0), (0.41, 0.58, 0.0), (0.56, 0.32, 0.0), (0.70, 0.24, 0.0), (1.00, 0.18, 0.0)]),
            knee_l_ang=knee_l_ang,
            knee_r_ang=knee_r_ang,
            arm_r=arm_r,
            arm_l=arm_l,
        )
        hit = "foot_l" if (0.35 < u < 0.47) else None
        return pose, py_off, step_d, hit

    elif state == "CAPOEIRA_KICK":
        # 1. CAPOEIRA / VOLDO SLINGSHOT PLANT:
        #    0.00-0.14: Aggressive FORWARD hip thrust (+0.52m) while whipping hand_r straight into the dirt!
        #    0.14-0.30: Instant slingshot rebound off hand_r -> vertical foot_l kick (active 0.18-0.34, advancing!).
        #    0.30-0.56: Continuous creeping apex -> fast staggered wheel-spoke whip-down onto feet.
        #    0.56-1.00: Deep Voldo backbend fold -> undulating slither rise back to stance.
        z_env = float(np.clip(1.0 - (u - 0.05) / 0.07, 0.0, 1.0)) + float(np.clip((u - 0.86) / 0.12, 0.0, 1.0))
        z_env = min(1.0, z_env)
        TWO_PI = float(2.0 * np.pi)

        step_d = heval(u, [
            (0.00,  0.00,  0.0),
            (0.14,  0.52,  4.8),  # AGGRESSIVE forward hip-thrust dive onto hand_r!
            (0.28,  0.76,  0.8),  # Slingshot forward into vertical kick!
            (0.38,  0.70, -1.8),  # Creeping apex crest
            (0.54,  0.34, -2.6),  # Wheel-spoke whip down
            (0.70,  0.22, -0.4),  # Voldo fold (net forward advance!)
            (1.00,  0.20,  0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.47,  0.0),
            (0.11, 0.42, -1.0),   # Snappy hand-plant drop (clean ground contact!)
            (0.16, 0.40,  2.2),   # Crisp spring catch on hand_r
            (0.28, 1.14,  1.6),   # EXPLOSIVE slingshot up-kick!
            (0.36, 1.18, -0.8),   # Creeping apex (zero freeze)
            (0.46, 0.84, -4.6),   # Gravity whip down
            (0.56, 0.48, -1.0),   # Crisp 1-2 foot touchdown
            (0.70, 0.45,  0.0),   # Voldo backbend fold
            (0.86, 0.46,  0.25),  # Creepy Voldo rise
            (1.00, 0.47,  0.0),
        ])
        pelvis_pitch = heval(u, [
            (0.00, ARCH_PELVIS,          0.0),
            (0.14, -0.92,               -12.0),  # Whipped straight into plant!
            (0.28, -2.42,               -4.5),   # Vertical slingshot kick!
            (0.38, -3.72,               -16.0),  # Hip tuck over apex
            (0.54, -4.78,               -10.0),  # Staggered wheel-spoke landing
            (0.70,  0.74 - TWO_PI,      -1.5),   # Voldo fold
            (1.00, ARCH_PELVIS - TWO_PI, 0.0),
        ])
        torso_lean = heval(u, [
            (0.00, ARCH_LEAN,  0.0),
            (0.14, -1.10,      4.5),
            (0.28, -0.48,      4.5),
            (0.38,  0.84,      0.0),
            (0.54, -0.72,    -18.0),
            (0.70, -2.32,      0.0),
            (0.86, -1.80,      3.0),
            (1.00, ARCH_LEAN,  0.0),
        ])
        r_sw = heval(u, [
            (0.00, ARCH_SWING,          0.0),
            (0.14, 2.95,                2.5),
            (0.28, 3.62,                3.0),
            (0.38, 4.18,               12.0),
            (0.54, 6.72,               18.0),
            (0.70, 2.55 + TWO_PI,       0.0),
            (1.00, ARCH_SWING + TWO_PI, 0.0),
        ])
        r_elb = heval(u, [
            (0.00, ARCH_ELB, 0.0),
            (0.14, 0.82,     0.0),   # Snappy spring compression on plant
            (0.28, 0.05,     0.3),   # Locked straight on rebound!
            (0.54, 0.22,     0.6),
            (0.70, 0.18,     0.0),
            (1.00, ARCH_ELB, 0.0),
        ])
        arm_r = ArmPose(
            mode="fk", swing=r_sw,
            yaw=heval(u, [(0.00, 0.12, 0.0), (0.14, -0.18, 0.0), (0.28, -0.12, 0.0), (1.00, 0.12, 0.0)]),
            roll=heval(u, [(0.00, 0.52, 0.0), (0.14, 0.42, 0.0), (0.28, 0.14, 0.0), (0.70, 0.46, 0.0), (1.00, 0.52, 0.0)]),
            elbow=r_elb,
        )
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, ARCH_SWING, 0.0), (0.14, -0.25, -2.5), (0.28, 1.25, -1.0), (0.54, 1.20, 4.0), (0.70, 2.45, 0.0), (1.00, ARCH_SWING, 0.0)]),
            yaw=heval(u, [(0.00, -0.12, 0.0), (0.28, -0.32, 0.0), (1.00, -0.12, 0.0)]),
            roll=heval(u, [(0.00, -0.52, 0.0), (0.28, -1.28, 0.0), (0.70, -0.48, 0.0), (1.00, -0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.28, 0.42, 0.0), (0.70, 0.22, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        leg_l_ang = heval(u, [
            (0.00, -0.46,  0.0),
            (0.14, -0.88, -6.0),   # Whipped straight through into kick!
            (0.28, -1.58, -1.2),   # HIGH vertical capoeira kick!
            (0.38, -1.42,  2.5),
            (0.54, -1.78,  0.0),
            (0.70, -0.82,  3.2),
            (1.00, -0.46,  0.0),
        ])
        leg_r_ang = heval(u, [
            (0.00, -0.46,   0.0),
            (0.14, -0.62,   0.0),
            (0.28,  0.54,  -4.5),  # Counter-balance leg
            (0.38, -0.88, -20.0),  # First wheel spoke cracks down!
            (0.54, -1.80,  -3.5),
            (0.70, -0.82,   3.2),
            (1.00, -0.46,   0.0),
        ])
        knee_l_ang = heval(u, [
            (0.00, 0.76, 0.0), (0.14, 1.35, -8.0), (0.28, 0.03, 0.5),
            (0.38, 0.16, 2.5), (0.54, 0.80, 4.5), (0.70, 1.24, 0.0), (1.00, 0.76, 0.0),
        ])
        knee_r_ang = heval(u, [
            (0.00, 0.76, 0.0), (0.14, 1.55, 0.0), (0.28, 1.58, -6.0),
            (0.38, 0.42, -4.5), (0.54, 0.52, 5.0), (0.70, 1.24, 0.0), (1.00, 0.76, 0.0),
        ])
        pose = Pose(
            py_off=py_off,
            spin_yaw=heval(u, [(0.00, 0.0, 0.0), (0.14, 0.22, 0.0), (0.28, 0.05, -0.8), (0.46, -0.22, 0.0), (0.78, 0.0, 0.0), (1.00, 0.0, 0.0)]),
            torso_lean=torso_lean,
            torso_twist=heval(u, [(0.00, 0.0, 0.0), (0.14, -0.36, 0.0), (0.28, -0.22, 0.0), (0.54, -0.18, 0.0), (0.74, 0.26, 0.0), (1.00, 0.0, 0.0)]),
            pelvis_pitch=pelvis_pitch,
            pelvis_roll=heval(u, [(0.00, 0.0, 0.0), (0.14, 0.22, 0.0), (0.28, 0.56, 0.5), (0.36, 0.58, -1.2), (0.54, 0.16, -1.6), (0.74, -0.18, 0.0), (1.00, 0.0, 0.0)]),
            rag_roll=heval(u, [(0.00, 0.0, 0.0), (0.14, -0.32, 0.0), (0.28, -0.24, 0.0), (0.42, -0.44, 0.0), (0.74, 0.28, 0.0), (1.00, 0.0, 0.0)]),
            waist_z_off=heval(u, [(0.00, ARCH_WZ, 0.0), (0.14, -0.10, 0.0), (0.28, -0.02, 0.0), (0.70, -0.16, 0.0), (1.00, ARCH_WZ, 0.0)]),
            head_pitch=heval(u, [(0.00, ARCH_HP, 0.0), (0.14, 0.58, 0.0), (0.28, 0.80, 0.0), (0.54, 0.22, 0.0), (0.70, -0.24, 0.0), (1.00, ARCH_HP, 0.0)]) + 0.22 * h_snap_p * z_env,
            head_yaw=heval(u, [(0.00, 0.0, 0.0), (0.28, 0.30, 0.0), (0.74, -0.20, 0.0), (1.00, 0.0, 0.0)]) + 0.32 * h_snap_y * z_env,
            head_roll=heval(u, [(0.00, 0.0, 0.0), (0.74, 0.26, 0.0), (1.00, 0.0, 0.0)]) + 0.38 * h_snap_r * z_env,
            sh_r_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.14, -0.14, 0.0), (0.28, 0.04, 0.0), (0.70, -0.08, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_l_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.28, 0.08, 0.0), (0.70, -0.08, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_r_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.14, -0.14, 0.0), (0.28, -0.04, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_l_z=ARCH_SH_Z,
            foot_lunge=True,
            leg_l_ang=leg_l_ang, leg_r_ang=leg_r_ang,
            leg_l_roll=-0.16, leg_r_roll=heval(u, [(0.00, 0.18, 0.0), (0.28, 0.56, 0.0), (0.54, 0.30, 0.0), (1.00, 0.18, 0.0)]),
            knee_l_ang=knee_l_ang, knee_r_ang=knee_r_ang,
            arm_r=arm_r, arm_l=arm_l,
        )
        hit = "foot_l" if (0.18 < u < 0.34) else None
        return pose, py_off, step_d, hit

    elif state == "LIMBO_KICK":
        # 2. MATRIX / LIMBO DODGE -> COUNTER KICK:
        #    0.00-0.12: Ultra-snappy 0.20s MATRIX LIMBO DROP (torso slams flat & low under horizontal sword swings!).
        #    0.12-0.17: Crisp 2-frame coil on hand_r right near the dirt.
        #    0.17-0.32: Explosive upward counter-kick surging FORWARD (+0.38m) into the opponent's chin!
        #    0.32-0.55: Tight wheel-spoke whip-down onto feet.
        #    0.55-1.00: Creepy Voldo fold -> slither rise back to stance.
        z_env = float(np.clip(1.0 - (u - 0.05) / 0.06, 0.0, 1.0)) + float(np.clip((u - 0.86) / 0.12, 0.0, 1.0))
        z_env = min(1.0, z_env)
        TWO_PI = float(2.0 * np.pi)

        step_d = heval(u, [
            (0.00,  0.00,  0.0),
            (0.12, -0.24, -2.4),  # Snappy matrix limbo duck!
            (0.17, -0.26,  1.2),  # Spring coil under the blade
            (0.30,  0.38,  4.2),  # EXPLOSIVE forward surge counter-kick!
            (0.40,  0.34, -1.6),  # Apex crest
            (0.55,  0.05, -2.0),  # Wheel-spoke landing
            (0.72, -0.05, -0.2),  # Voldo fold
            (1.00, -0.05,  0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.47,  0.0),
            (0.11, 0.36, -1.6),   # ULTRA-LOW limbo duck under swings (feet grounded!)
            (0.17, 0.34,  1.8),   # Spring compression at lowest point
            (0.30, 1.12,  1.8),   # VIOLENT chin-check counter kick!
            (0.38, 1.15, -0.9),   # Creeping apex
            (0.50, 0.66, -4.2),   # Fast whip down
            (0.58, 0.46, -0.6),   # Foot catch
            (0.72, 0.44,  0.0),   # Voldo fold
            (1.00, 0.47,  0.0),
        ])
        pelvis_pitch = heval(u, [
            (0.00, ARCH_PELVIS,          0.0),
            (0.12,  0.68,                0.0),   # Hips thrust forward in deep Matrix limbo!
            (0.17, -0.68,               -14.0),  # Instant coil flip onto hand_r!
            (0.30, -2.38,               -4.5),   # Vertical counter kick!
            (0.40, -3.70,               -16.0),  # Hip tuck
            (0.55, -4.74,               -10.0),  # Staggered touchdown
            (0.72,  0.74 - TWO_PI,      -1.5),   # Voldo fold
            (1.00, ARCH_PELVIS - TWO_PI, 0.0),
        ])
        torso_lean = heval(u, [
            (0.00, ARCH_LEAN,  0.0),
            (0.12, -2.18,     -3.0),   # FLAT MATRIX LIMBO (head way down under the sword!)
            (0.17, -1.25,      9.0),   # Spring snap
            (0.30, -0.50,      4.2),   # Vertical kick line
            (0.40,  0.86,      0.0),   # Deep hip tuck
            (0.55, -0.70,    -18.0),
            (0.72, -2.34,      0.0),
            (1.00, ARCH_LEAN,  0.0),
        ])
        r_sw = heval(u, [
            (0.00, ARCH_SWING,          0.0),
            (0.12, 2.75,                3.5),
            (0.17, 2.95,                2.0),
            (0.30, 3.60,                3.0),
            (0.40, 4.14,               12.0),
            (0.55, 6.72,               18.0),
            (0.72, 2.55 + TWO_PI,       0.0),
            (1.00, ARCH_SWING + TWO_PI, 0.0),
        ])
        r_elb = heval(u, [
            (0.00, ARCH_ELB, 0.0), (0.12, 0.55, 4.0), (0.17, 0.92, 0.0),
            (0.30, 0.05, 0.3), (0.55, 0.22, 0.5), (0.72, 0.18, 0.0), (1.00, ARCH_ELB, 0.0),
        ])
        arm_r = ArmPose(
            mode="fk", swing=r_sw,
            yaw=heval(u, [(0.00, 0.12, 0.0), (0.17, -0.18, 0.0), (0.30, -0.12, 0.0), (1.00, 0.12, 0.0)]),
            roll=heval(u, [(0.00, 0.52, 0.0), (0.17, 0.44, 0.0), (0.30, 0.14, 0.0), (1.00, 0.52, 0.0)]),
            elbow=r_elb,
        )
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, ARCH_SWING, 0.0), (0.12, 2.10, -2.0), (0.17, -0.15, -3.0), (0.30, 1.24, -1.0), (0.55, 1.20, 4.0), (0.72, 2.45, 0.0), (1.00, ARCH_SWING, 0.0)]),
            yaw=heval(u, [(0.00, -0.12, 0.0), (0.30, -0.28, 0.0), (1.00, -0.12, 0.0)]),
            roll=heval(u, [(0.00, -0.52, 0.0), (0.12, -0.95, 0.0), (0.30, -1.25, 0.0), (1.00, -0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.12, 0.35, 0.0), (0.30, 0.44, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        leg_l_ang = heval(u, [
            (0.00, -0.46,  0.0), (0.12, -0.78, -2.5), (0.17, -0.92, -6.5),
            (0.30, -1.56, -1.0), (0.40, -1.40,  2.5), (0.55, -1.78,  0.0), (0.72, -0.82, 3.0), (1.00, -0.46, 0.0),
        ])
        leg_r_ang = heval(u, [
            (0.00, -0.46,   0.0), (0.12, -0.74, 0.0), (0.17, -0.70, 0.0),
            (0.30,  0.52,  -4.5), (0.40, -0.86, -20.0), (0.55, -1.80, -3.5), (0.72, -0.82, 3.0), (1.00, -0.46, 0.0),
        ])
        knee_l_ang = heval(u, [
            (0.00, 0.76, 0.0), (0.12, 1.72, 0.0), (0.17, 1.50, -9.0),
            (0.30, 0.03, 0.5), (0.40, 0.16, 2.5), (0.55, 0.80, 4.5), (0.72, 1.24, 0.0), (1.00, 0.76, 0.0),
        ])
        knee_r_ang = heval(u, [
            (0.00, 0.76, 0.0), (0.12, 1.76, 0.0), (0.30, 1.58, -6.0),
            (0.40, 0.42, -4.5), (0.55, 0.52, 5.0), (0.72, 1.24, 0.0), (1.00, 0.76, 0.0),
        ])
        pose = Pose(
            py_off=py_off,
            spin_yaw=heval(u, [(0.00, 0.0, 0.0), (0.38, 0.0, 0.0), (0.48, -0.22, 0.0), (0.78, 0.0, 0.0), (1.00, 0.0, 0.0)]),
            torso_lean=torso_lean,
            torso_twist=heval(u, [(0.00, 0.0, 0.0), (0.12, -0.32, 0.0), (0.30, -0.22, 0.0), (0.74, 0.26, 0.0), (1.00, 0.0, 0.0)]),
            pelvis_pitch=pelvis_pitch,
            pelvis_roll=heval(u, [(0.00, 0.0, 0.0), (0.17, 0.24, 0.0), (0.30, 0.56, 0.6), (0.55, 0.14, -1.6), (0.74, -0.18, 0.0), (1.00, 0.0, 0.0)]),
            rag_roll=heval(u, [(0.00, 0.0, 0.0), (0.12, -0.28, 0.0), (0.42, -0.44, 0.0), (0.74, 0.28, 0.0), (1.00, 0.0, 0.0)]),
            waist_z_off=heval(u, [(0.00, ARCH_WZ, 0.0), (0.12, -0.18, 0.0), (0.30, -0.02, 0.0), (0.72, -0.16, 0.0), (1.00, ARCH_WZ, 0.0)]),
            head_pitch=heval(u, [(0.00, ARCH_HP, 0.0), (0.12, -0.15, 0.0), (0.30, 0.78, 0.0), (0.55, 0.22, 0.0), (0.72, -0.24, 0.0), (1.00, ARCH_HP, 0.0)]) + 0.22 * h_snap_p * z_env,
            head_yaw=heval(u, [(0.00, 0.0, 0.0), (0.30, 0.30, 0.0), (0.74, -0.20, 0.0), (1.00, 0.0, 0.0)]) + 0.32 * h_snap_y * z_env,
            head_roll=heval(u, [(0.00, 0.0, 0.0), (0.74, 0.26, 0.0), (1.00, 0.0, 0.0)]) + 0.38 * h_snap_r * z_env,
            sh_r_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.17, -0.15, 0.0), (0.30, 0.04, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_l_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.30, 0.08, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_r_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.17, -0.14, 0.0), (0.30, -0.04, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_l_z=ARCH_SH_Z,
            foot_lunge=True,
            leg_l_ang=leg_l_ang, leg_r_ang=leg_r_ang,
            leg_l_roll=-0.16, leg_r_roll=heval(u, [(0.00, 0.18, 0.0), (0.30, 0.56, 0.0), (0.55, 0.30, 0.0), (1.00, 0.18, 0.0)]),
            knee_l_ang=knee_l_ang, knee_r_ang=knee_r_ang,
            arm_r=arm_r, arm_l=arm_l,
        )
        hit = "foot_l" if (0.17 < u < 0.44) else None
        return pose, py_off, step_d, hit

    elif state == "FLASH_KICK":
        # 3. GUILE / FOX UP-SMASH FLASH-KICK LAUNCH (KICK FIRST, HAND-CATCH AFTER!):
        #    0.00-0.10: Crisp 0.16s spring-loaded crouch anticipation.
        #    0.10-0.28: AIRBORNE EXPLOSIVE BACKFLIP FLASH KICK (launches straight up + forward, foot_l crescent slash!).
        #    0.28-0.46: Mid-flip hand_r catches the dirt to pivot him over into staggered wheel-spoke whip-down!
        #    0.46-0.64: Feet crack down onto the dirt -> Voldo fold.
        #    0.64-1.00: Creepy Voldo backbend stand-up.
        z_env = float(np.clip(1.0 - (u - 0.04) / 0.05, 0.0, 1.0)) + float(np.clip((u - 0.86) / 0.12, 0.0, 1.0))
        z_env = min(1.0, z_env)
        TWO_PI = float(2.0 * np.pi)

        step_d = heval(u, [
            (0.00,  0.00,  0.0),
            (0.10, -0.08, -0.8),  # Micro spring-load
            (0.24,  0.52,  3.8),  # AIRBORNE forward flash-kick arc!
            (0.42,  0.46, -1.8),  # Mid-flip hand_r pivot catch
            (0.60,  0.12, -1.6),  # Wheel-spoke feet snap down
            (0.76,  0.06, -0.2),  # Voldo fold
            (1.00,  0.06,  0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.47,  0.0),
            (0.10, 0.40, -0.6),   # Spring-loaded crouch
            (0.24, 1.36,  2.2),   # HIGH AIRBORNE FLASH-KICK APEX!
            (0.34, 1.26, -3.5),   # Rotating over into hand catch
            (0.44, 0.68, -4.4),   # hand_r catches dirt mid-flip!
            (0.58, 0.47, -0.8),   # Staggered feet touch down
            (0.74, 0.45,  0.0),   # Voldo backbend fold
            (1.00, 0.47,  0.0),
        ])
        pelvis_pitch = heval(u, [
            (0.00, ARCH_PELVIS,          0.0),
            (0.10,  0.56,                0.0),
            (0.24, -2.55,               -16.0),  # VIOLENT airborne somersault kick!
            (0.42, -4.25,               -12.0),  # Hand-catch pivot!
            (0.58, -5.08,               -6.0),   # Staggered touchdown
            (0.74,  0.74 - TWO_PI,      -1.2),   # Voldo fold
            (1.00, ARCH_PELVIS - TWO_PI, 0.0),
        ])
        torso_lean = heval(u, [
            (0.00, ARCH_LEAN,  0.0),
            (0.10, -0.90,      4.0),   # Coiled spring crouch
            (0.24, -0.35,      3.5),   # Full vertical crescent extension in mid-air!
            (0.38,  0.82,      0.0),   # Tucked flip into hand catch
            (0.56, -0.78,    -16.0),
            (0.74, -2.30,      0.0),
            (1.00, ARCH_LEAN,  0.0),
        ])
        r_sw = heval(u, [
            (0.00, ARCH_SWING,          0.0),
            (0.10, 0.85,               -4.0),   # Cocked down for jump
            (0.24, 3.25,                6.0),   # Reaching overhead mid-backflip!
            (0.42, 4.45,               10.0),   # Hand catches dirt to pivot!
            (0.58, 6.72,               16.0),
            (0.74, 2.55 + TWO_PI,       0.0),
            (1.00, ARCH_SWING + TWO_PI, 0.0),
        ])
        r_elb = heval(u, [
            (0.00, ARCH_ELB, 0.0), (0.10, 1.15, 0.0), (0.24, 0.25, 0.0),
            (0.42, 0.78, 0.0),  # Spring catch bend on landing!
            (0.58, 0.22, 0.0), (0.74, 0.18, 0.0), (1.00, ARCH_ELB, 0.0),
        ])
        arm_r = ArmPose(
            mode="fk", swing=r_sw,
            yaw=heval(u, [(0.00, 0.12, 0.0), (0.24, -0.14, 0.0), (0.42, -0.16, 0.0), (1.00, 0.12, 0.0)]),
            roll=heval(u, [(0.00, 0.52, 0.0), (0.24, 0.22, 0.0), (0.42, 0.36, 0.0), (1.00, 0.52, 0.0)]),
            elbow=r_elb,
        )
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, ARCH_SWING, 0.0), (0.10, 0.75, -3.0), (0.24, 1.65, 2.0), (0.42, 1.15, 3.0), (0.74, 2.45, 0.0), (1.00, ARCH_SWING, 0.0)]),
            yaw=heval(u, [(0.00, -0.12, 0.0), (0.24, -0.35, 0.0), (1.00, -0.12, 0.0)]),
            roll=heval(u, [(0.00, -0.52, 0.0), (0.24, -1.35, 0.0), (1.00, -0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.10, 1.15, 0.0), (0.24, 0.42, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        leg_l_ang = heval(u, [
            (0.00, -0.46,  0.0), (0.10, -0.76, -3.0),
            (0.24, -1.72, -2.0),  # RAZOR CRESCENT FLASH KICK!
            (0.42, -1.38,  3.5), (0.58, -1.78, 0.0), (0.74, -0.82, 3.0), (1.00, -0.46, 0.0),
        ])
        leg_r_ang = heval(u, [
            (0.00, -0.46,   0.0), (0.10, -0.76, 0.0),
            (0.24,  0.62,  -4.0),  # Split scissor flash-kick silhouette!
            (0.42, -0.95, -18.0), (0.58, -1.80, -3.0), (0.74, -0.82, 3.0), (1.00, -0.46, 0.0),
        ])
        knee_l_ang = heval(u, [
            (0.00, 0.76, 0.0), (0.10, 1.48, -6.0), (0.24, 0.02, 0.3),
            (0.42, 0.24, 3.0), (0.58, 0.80, 4.5), (0.74, 1.24, 0.0), (1.00, 0.76, 0.0),
        ])
        knee_r_ang = heval(u, [
            (0.00, 0.76, 0.0), (0.10, 1.48, 0.0), (0.24, 1.45, -5.0),
            (0.42, 0.44, -4.5), (0.58, 0.52, 5.0), (0.74, 1.24, 0.0), (1.00, 0.76, 0.0),
        ])
        pose = Pose(
            py_off=py_off,
            spin_yaw=heval(u, [(0.00, 0.0, 0.0), (0.24, -0.16, 0.0), (0.42, -0.26, 0.0), (0.78, 0.0, 0.0), (1.00, 0.0, 0.0)]),
            torso_lean=torso_lean,
            torso_twist=heval(u, [(0.00, 0.0, 0.0), (0.24, -0.28, 0.0), (0.74, 0.24, 0.0), (1.00, 0.0, 0.0)]),
            pelvis_pitch=pelvis_pitch,
            pelvis_roll=heval(u, [(0.00, 0.0, 0.0), (0.24, 0.48, 0.4), (0.42, 0.34, -2.0), (0.74, -0.16, 0.0), (1.00, 0.0, 0.0)]),
            rag_roll=heval(u, [(0.00, 0.0, 0.0), (0.24, -0.30, 0.0), (0.42, -0.40, 0.0), (0.74, 0.26, 0.0), (1.00, 0.0, 0.0)]),
            waist_z_off=heval(u, [(0.00, ARCH_WZ, 0.0), (0.10, -0.20, 0.0), (0.24, 0.02, 0.0), (0.74, -0.16, 0.0), (1.00, ARCH_WZ, 0.0)]),
            head_pitch=heval(u, [(0.00, ARCH_HP, 0.0), (0.24, 0.85, 0.0), (0.58, 0.20, 0.0), (0.74, -0.24, 0.0), (1.00, ARCH_HP, 0.0)]) + 0.22 * h_snap_p * z_env,
            head_yaw=heval(u, [(0.00, 0.0, 0.0), (0.24, 0.28, 0.0), (0.74, -0.20, 0.0), (1.00, 0.0, 0.0)]) + 0.32 * h_snap_y * z_env,
            head_roll=heval(u, [(0.00, 0.0, 0.0), (0.74, 0.24, 0.0), (1.00, 0.0, 0.0)]) + 0.38 * h_snap_r * z_env,
            sh_r_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.24, 0.06, 0.0), (0.42, -0.12, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_l_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.24, 0.08, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_r_z=ARCH_SH_Z, sh_l_z=ARCH_SH_Z,
            foot_lunge=True,
            leg_l_ang=leg_l_ang, leg_r_ang=leg_r_ang,
            leg_l_roll=-0.16, leg_r_roll=heval(u, [(0.00, 0.18, 0.0), (0.24, 0.54, 0.0), (0.58, 0.30, 0.0), (1.00, 0.18, 0.0)]),
            knee_l_ang=knee_l_ang, knee_r_ang=knee_r_ang,
            arm_r=arm_r, arm_l=arm_l,
        )
        hit = "foot_l" if (0.14 < u < 0.30) else None
        return pose, py_off, step_d, hit

    elif state == "SLINKY_KICK":
        # 4. EXPERIMENTAL SURREAL MARIO-64 RUBBER-BAND SPLIT-SPINE KICK!
        #    0.00-0.18: Falls/coils back onto hand_r, tucking legs tight like a catapult.
        #    0.18-0.44: BOTTOM HALF LAUNCHES FORWARD (+1.40m flying lunge kick!) while UPPER TORSO + ARMS + HEAD
        #               STAY ANCHORED BEHIND (waist_z_off -> -1.65m!), stretching his exposed bony spine & crimson
        #               sinew like a Mario 64 N64 long-jump rubber band!
        #    0.44-0.64: Foot plants forward -> taut spine VIOLENTLY YANKS his upper half through the air to catch up
        #               (overshooting PAST his pelvis to +0.34m!).
        #    0.64-0.84: Violent snap-back reattachment onto pelvis with Mario 64 squash-bounce & rattling head!
        #    0.84-1.00: Settles back into demonic backbend stance.
        z_env = float(np.clip(1.0 - (u - 0.06) / 0.06, 0.0, 1.0)) + float(np.clip((u - 0.86) / 0.12, 0.0, 1.0))
        z_env = min(1.0, z_env)

        step_d = heval(u, [
            (0.00,  0.00,  0.0),
            (0.18, -0.22, -1.4),  # Falls back & coils onto hand_r
            (0.32,  0.98,  9.5),  # BOTTOM HALF ROCKETS FORWARD into flying kick!
            (0.44,  1.38,  1.4),  # Peak leg extension (+1.60m burst from coil!)
            (0.58,  1.44,  0.2),  # Feet planted, bracing as upper torso gets yanked forward!
            (0.70,  1.52,  0.6),  # Slight skid forward when upper half slams back onto pelvis!
            (0.84,  1.48, -0.2),  # Elastic settle
            (1.00,  1.48,  0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.47,  0.0),
            (0.18, 0.42, -0.4),   # Low coil on hand_r
            (0.32, 0.78,  1.2),   # Pelvis rockets airborne forward!
            (0.44, 0.64, -1.4),   # Flying kick crest -> dropping to plant
            (0.56, 0.48, -0.4),   # Feet planted firmly, bracing for the torso yank
            (0.66, 0.42, -0.5),   # SQUASH compression as upper body slams back onto pelvis!
            (0.76, 0.52,  0.4),   # Elastic rebound overshoot!
            (0.86, 0.46,  0.0),
            (1.00, 0.47,  0.0),
        ])
        # SURREAL SPINE STRETCH: upper half lags WAY behind (-1.55m!) then rubber-bands violently PAST pelvis (+0.52m!) into a bite + maul!
        waist_z = heval(u, [
            (0.00, ARCH_WZ,   0.0),
            (0.18, -0.26,    -0.5),   # Coiled
            (0.32, -1.28,    -8.0),   # PELVIS ROCKETS AWAY while chest stays anchored back!
            (0.44, -1.55,     0.0),   # MAX RUBBER-BAND STRETCH (~2.5m bony slinky spine!)
            (0.56, -0.25,    16.0),   # VIOLENT RUBBER-BAND YANK pulling upper half forward!
            (0.64,  0.52,     2.0),   # FEROCIOUS FORWARD OVERSHOOT LUNGE into double-arm maul + bite!
            (0.73,  0.22,    -5.0),   # Bite-thrash hold before snapping back
            (0.82, -0.54,    -1.5),   # Elastic recoil bounce backward!
            (0.91, -0.24,     0.4),   # Secondary damped wobble!
            (1.00, ARCH_WZ,   0.0),
        ])
        # Positive waist_y_off compensates for pelvis_pitch tilt so upper torso trails HORIZONTALLY above the ground!
        waist_y = heval(u, [
            (0.00,  0.00,  0.0),
            (0.18,  0.08,  1.2),
            (0.32,  0.86,  3.5),  # Keeps trailing chest & head cleanly ~0.8m above dirt during launch!
            (0.44,  0.96,  0.0),  # Horizontal elastic suspension at max stretch!
            (0.56,  0.42, -2.2),  # Zips forward at chest height during rubber-band yank!
            (0.64,  0.22, -0.4),  # Stays cleanly elevated & parallel while chomping & mauling forward!
            (0.76,  0.14, -0.4),  # Rebound pop
            (0.88,  0.00,  0.0),
            (1.00,  0.00,  0.0),
        ])
        # MARIO 64 N64 LONG-JUMP SQUASH-AND-STRETCH:
        # Stretches long along Z & thin in X/Y during launch + yank, then squashes wide/tall on bite-maul snap!
        st_z = heval(u, [
            (0.00, 1.00,  0.0),
            (0.18, 0.94,  0.0),
            (0.34, 1.54,  2.2),   # Peak Mario-64 horizontal elongation!
            (0.44, 1.62,  0.0),   # Max surreal stretch!
            (0.56, 1.48, -3.5),   # Stretched flying into the pounce!
            (0.65, 1.24, -4.0),   # Lunging forward into bite + claw reach!
            (0.74, 0.72, -0.8),   # JUICY SQUASH ON SNAP-BACK IMPACT!
            (0.84, 1.12,  0.6),   # Elastic rebound stretch
            (0.92, 0.96,  0.0),
            (1.00, 1.00,  0.0),
        ])
        st_x = float(1.0 / np.sqrt(max(0.55, st_z)))
        st_y = heval(u, [
            (0.00, 1.00,  0.0),
            (0.34, 0.80,  0.0),   # Thin & stretched during launch
            (0.44, 0.78,  0.0),
            (0.64, 0.88,  0.0),
            (0.74, 1.26,  1.0),   # Pops tall/fat on impact squash!
            (0.84, 0.94,  0.0),
            (0.92, 1.00,  0.0),
            (1.00, 1.00,  0.0),
        ])

        pelvis_pitch = heval(u, [
            (0.00, ARCH_PELVIS,  0.0),
            (0.18, -0.32,       -3.0),  # Falls back & coils
            (0.34, -0.58,       -0.4),  # Pelvis tilted back so kicking leg spears forward!
            (0.46, -0.45,        2.2),
            (0.58,  0.14,        2.2),  # Upright braced stance to catch upper torso
            (0.66,  0.26,        0.0),  # Keeps torso parallel instead of nosediving into dirt!
            (0.82, ARCH_PELVIS,  0.0),
            (1.00, ARCH_PELVIS,  0.0),
        ])
        torso_lean = heval(u, [
            (0.00, ARCH_LEAN,  0.0),
            (0.18, -1.55,     -1.5),   # Falling back
            (0.44, -0.82,      2.5),   # Dragged taut horizontally behind pelvis!
            (0.56,  0.48,      6.5),   # FLIES HEAD-FIRST FORWARD parallel to ground!
            (0.64,  0.74,      0.8),   # FEROCIOUS PARALLEL FORWARD POUNCE at chest/face height!
            (0.73,  0.58,     -6.0),   # Chomping & raking at peak reach
            (0.83, -1.68,     -3.0),   # Whiplash bounce backward into deep arch!
            (0.92, ARCH_LEAN,  0.0),
            (1.00, ARCH_LEAN,  0.0),
        ])
        # FEROCIOUS DOUBLE-ARM FLYOVER POUNCE + FORWARD CLAW & TURKEY-MAUL RAKE (parallel at chest height!)
        _arm_thrust = heval(u, [(0.00, 0.0, 0.0), (0.52, 0.0, 0.0), (0.63, 0.12, 0.0), (0.72, 0.10, 0.0), (0.84, 0.0, 0.0), (1.00, 0.0, 0.0)])
        arm_r = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00, ARCH_SWING,  0.0),
                (0.18,  2.85,       2.0),   # Plants back on dirt during fall
                (0.44,  2.70,      -1.0),   # Anchored back as pelvis rockets away
                (0.54,  2.75,      -3.0),   # Winds wide overhead mid-flyover!
                (0.63, -0.92,     -12.0),   # VIOLENT FORWARD CLAW LUNGE straight ahead!
                (0.72, -0.78,       3.5),   # Raking claw swipe through target!
                (0.86, ARCH_SWING,  0.0),
                (1.00, ARCH_SWING,  0.0),
            ]),
            yaw=heval(u, [(0.00, 0.12, 0.0), (0.54, -0.55, 0.0), (0.63, 0.45, 4.0), (0.72, 0.82, 0.0), (0.86, 0.12, 0.0), (1.00, 0.12, 0.0)]),
            roll=heval(u, [(0.00, 0.52, 0.0), (0.54, 1.15, 0.0), (0.63, 0.25, 0.0), (0.72, -0.15, 0.0), (0.86, 0.52, 0.0), (1.00, 0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.18, 0.65, 0.0), (0.54, 0.55, 0.0), (0.63, 0.16, 0.0), (0.72, 0.82, 0.0), (0.86, ARCH_ELB, 0.0), (1.00, ARCH_ELB, 0.0)]),
            thrust_z=_arm_thrust,
        )
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00, ARCH_SWING,  0.0),
                (0.18,  2.15,       0.0),
                (0.44,  2.55,       0.0),   # Heavy turkey dragging behind during stretch
                (0.54,  2.85,      -3.0),   # Hoists raw turkey maul wide overhead mid-flight!
                (0.64, -1.00,     -12.0),   # FEROCIOUS FORWARD TURKEY-MAUL SLAM straight ahead!
                (0.73, -0.80,       3.5),   # Crushing inward maul rake!
                (0.88, ARCH_SWING,  0.0),
                (1.00, ARCH_SWING,  0.0),
            ]),
            yaw=heval(u, [(0.00, -0.12, 0.0), (0.54, 0.55, 0.0), (0.64, -0.45, -4.0), (0.73, -0.82, 0.0), (0.88, -0.12, 0.0), (1.00, -0.12, 0.0)]),
            roll=heval(u, [(0.00, -0.52, 0.0), (0.54, -1.20, 0.0), (0.64, -0.22, 0.0), (0.73, 0.18, 0.0), (0.88, -0.52, 0.0), (1.00, -0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.54, 0.50, 0.0), (0.64, 0.14, 0.0), (0.73, 0.78, 0.0), (0.88, ARCH_ELB, 0.0), (1.00, ARCH_ELB, 0.0)]),
            thrust_z=_arm_thrust,
        )
        # Flying horizontal/upward catapult kick (foot_l spears straight forward, leg_r tucks tight!)
        leg_l_ang = heval(u, [
            (0.00, -0.46,  0.0),
            (0.18, -0.95, -4.5),   # Coiled tight
            (0.34, -1.52, -1.0),   # FLYING FORWARD SPEAR KICK!
            (0.44, -1.48,  1.5),   # Peak extension
            (0.56, -0.68,  2.5),   # Plants firmly on dirt
            (0.66, -0.86,  0.0),   # Deep lunge brace during forward bite & maul!
            (0.84, -0.46,  0.0),
            (1.00, -0.46,  0.0),
        ])
        knee_l_ang = heval(u, [
            (0.00, 0.76,  0.0),
            (0.18, 1.68, -8.0),    # Tight catapult coil
            (0.34, 0.04,  0.0),    # RAZOR-STRAIGHT flying kick!
            (0.44, 0.08,  2.0),
            (0.56, 0.92,  2.0),    # Plants knee bent
            (0.66, 1.35,  0.0),    # Deep brace for bite-maul!
            (0.84, 0.76,  0.0),
            (1.00, 0.76,  0.0),
        ])
        leg_r_ang = heval(u, [
            (0.00, -0.46, 0.0), (0.18, -0.88, 0.0), (0.34, -0.25, 2.0),
            (0.44, -0.35, -2.0), (0.56, -0.55, 0.0), (0.66, -0.68, 0.0), (1.00, -0.46, 0.0),
        ])
        knee_r_ang = heval(u, [
            (0.00, 0.76, 0.0), (0.18, 1.65, 0.0), (0.34, 1.48, 0.0),
            (0.56, 0.96, 0.0), (0.66, 1.35, 0.0), (1.00, 0.76, 0.0),
        ])
        # RABID SKULL-BITE THRASH (0.62-0.78) + violent neck rattle on snap-back!
        _bite_thrash = float(np.sin((u - 0.62) * 72.0) * np.exp(-6.5 * (u - 0.62))) if (0.62 < u < 0.84) else 0.0
        pose = Pose(
            py_off=py_off,
            torso_lean=torso_lean,
            torso_twist=heval(u, [(0.00, 0.0, 0.0), (0.34, -0.26, 0.0), (0.64, 0.24, 0.0), (0.74, -0.22, 0.0), (1.00, 0.0, 0.0)]) + 0.16 * _bite_thrash,
            pelvis_pitch=pelvis_pitch,
            pelvis_roll=heval(u, [(0.00, 0.0, 0.0), (0.34, 0.28, 0.0), (0.66, -0.18, 0.0), (1.00, 0.0, 0.0)]),
            rag_roll=0.22 * _bite_thrash,
            waist_z_off=waist_z,
            waist_y_off=waist_y,
            stretch_vec=(st_x, st_y, st_z),
            # Cock head back open mid-flight (0.56), then VIOLENTLY CHOMP DOWN-FORWARD (0.63) & thrash rabidly!
            head_pitch=heval(u, [
                (0.00, ARCH_HP, 0.0),
                (0.34, -0.45,   0.0),
                (0.56, -0.68,  -3.0),   # Jaw/skull cocked wide back mid-flight!
                (0.63,  0.88,  14.0),   # VIOLENT VIPER CHOMP FORWARD-DOWN!
                (0.73,  0.65,  -4.0),   # Gnashing & thrashing!
                (0.84, -0.35,   0.0),   # Snap-back whiplash
                (0.93, ARCH_HP, 0.0),
                (1.00, ARCH_HP, 0.0),
            ]) + 0.38 * _bite_thrash + 0.22 * h_snap_p * z_env,
            head_yaw=0.62 * _bite_thrash + 0.30 * h_snap_y * z_env,
            head_roll=0.68 * _bite_thrash + 0.36 * h_snap_r * z_env,
            sh_r_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.54, 0.10, 0.0), (0.64, 0.04, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_l_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.54, 0.10, 0.0), (0.64, 0.04, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_r_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.64, 0.12, 0.0), (0.86, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_l_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.64, 0.12, 0.0), (0.86, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            foot_lunge=True,
            leg_l_ang=leg_l_ang, leg_r_ang=leg_r_ang,
            leg_l_roll=-0.16, leg_r_roll=0.20,
            knee_l_ang=knee_l_ang, knee_r_ang=knee_r_ang,
            arm_r=arm_r, arm_l=arm_l,
        )
        # TWO-STAGE MULTI-HIT: 1) Flying leg kick (0.28-0.46), 2) Flying head-bite + double-arm maul (0.57-0.72)!
        if 0.28 < u < 0.46:
            hit = "foot_l"
        elif 0.57 < u < 0.72:
            hit = "head"
        else:
            hit = None
        return pose, py_off, step_d, hit

    elif state == "TURKEY_HOOK":
        # HIT 1 OF 3-HIT TURKEY COMBO (cancelable into TURKEY_HOOK_2 at u=0.56, or snappy boxer recoil if ending!)
        # 1. 0.00-0.36: Sakurai anticipation & tension breath — drops weight onto back foot, coils left/turkey hip &
        #               shoulder WAY back (right hip & shoulder forward) while dragging the heavy turkey low behind.
        # 2. 0.36-0.47: Kinetic-chain whip (hips 0.34 -> chest 0.37 -> turkey arm 0.39) + 3-frame snap across!
        # 3. 0.47-0.56: Overshoot & elastic recoil into H1_HANDOFF (u=0.56) where right arm is ALREADY coiled!
        # 4. 0.56-1.00: If ending here: brief heavy catch (0.56->0.64) -> SNAPPY boxer guard-snap back to demonic arch!
        z_env = float(np.clip(1.0 - (u - 0.14) / 0.12, 0.0, 1.0)) + float(np.clip((u - 0.84) / 0.14, 0.0, 1.0))
        z_env = min(1.0, z_env)

        step_d = heval(u, [
            (0.00,  0.00,  0.0),
            (0.28, -0.22, -0.3),  # Loads onto back foot
            (0.36, -0.26,  0.0),  # Tension breath at max coil
            (0.45,  0.76,  8.5),  # EXPLOSIVE forward lunge driving the hook!
            (0.51,  0.92,  0.4),  # Overshoot skid
            (0.56,  0.90,  0.0),  # H1_HANDOFF
            (0.64,  0.88, -0.4),  # Brief heavy catch
            (0.80,  0.65, -0.6),  # SNAPPY boxer step-back recovery!
            (1.00,  0.65,  0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.47,  0.0),
            (0.28, 0.42, -0.1),   # Loads weight into back leg (feet cleanly planted)
            (0.36, 0.41,  0.0),   # Loaded spring!
            (0.45, 0.46,  0.4),   # Drives up and through the hook
            (0.51, 0.43, -0.1),   # Heavy follow-through sink
            (0.56, 0.43,  0.0),   # H1_HANDOFF
            (0.64, 0.42,  0.0),
            (0.79, 0.48,  0.1),   # Snappy boxer pop-up
            (1.00, 0.47,  0.0),
        ])
        spin_yaw = heval(u, [
            (0.00,  0.00,  0.0),
            (0.28, -0.52, -0.4),  # Left/turkey hip coils BACK, right hip FORWARD!
            (0.34, -0.58,  0.0),  # Creeping tension peak -> fires FIRST!
            (0.43,  0.58, 10.0),  # Hips snap around FORWARD BEFORE the arm!
            (0.49,  0.68,  0.0),  # Overshoot
            (0.56,  0.56,  0.0),  # H1_HANDOFF (elastic recoil settle)
            (0.64,  0.52, -0.8),  # Brief poised catch
            (0.80, -0.04, -0.5),  # SNAPPY boxer guard-snap (tiny overshoot!)
            (1.00,  0.00,  0.0),
        ])
        torso_twist = heval(u, [
            (0.00,  0.00,  0.0),
            (0.28, -0.88, -0.6),  # Turkey (left) shoulder wound WAY BACK, right shoulder FORWARD!
            (0.37, -1.00,  0.0),  # Extra 2 frames of lag while hips already fire -> huge torso stretch!
            (0.45,  1.08, 16.0),  # VIOLENT torso whip forward & across!
            (0.50,  1.22,  0.0),  # Overshoot yanked by the 40-lb turkey!
            (0.56,  1.00,  0.0),  # H1_HANDOFF
            (0.64,  0.92, -1.5),  # Fighting the turkey's weight
            (0.80, -0.08, -0.8),  # SNAPPY boxer snap-back with tiny elastic settle!
            (1.00,  0.00,  0.0),
        ])
        torso_lean = heval(u, [
            (0.00, ARCH_LEAN,  0.0),
            (0.28, -1.46,     -0.3),  # Even deeper arched coil
            (0.37, -1.50,      0.0),  # Tension breath
            (0.46,  0.34,     14.0),  # Catapults forward out of the back-bend into the hook!
            (0.51,  0.48,      0.0),  # Overshoot lean
            (0.56,  0.30,      0.0),  # H1_HANDOFF
            (0.64,  0.22,     -1.5),  # Brief heavy catch
            (0.82, ARCH_LEAN - 0.10, -0.6),  # SNAPPY snap back into demonic back-bend!
            (1.00, ARCH_LEAN,  0.0),
        ])
        pelvis_pitch = heval(u, [
            (0.00, ARCH_PELVIS, 0.0),
            (0.34,  0.40,       0.0),
            (0.46, -0.06,      -2.0),
            (0.56, -0.02,       0.0),  # H1_HANDOFF
            (0.64,  0.02,       0.8),
            (0.82, ARCH_PELVIS, 0.0),
            (1.00, ARCH_PELVIS, 0.0),
        ])
        rag_roll = heval(u, [
            (0.00,  0.00,  0.0),
            (0.36,  0.42,  0.0),
            (0.46, -0.40, -6.0),
            (0.51, -0.48,  0.0),
            (0.56, -0.32,  0.0),  # H1_HANDOFF
            (0.64, -0.26,  0.8),
            (0.82,  0.04,  0.0),
            (1.00,  0.00,  0.0),
        ])
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00, ARCH_SWING,  0.0),
                (0.28,  0.95,       0.4),
                (0.39,  1.05,       0.0),
                (0.47, -0.78,     -18.0),
                (0.51, -0.62,       0.0),
                (0.56, -0.70,       0.0),  # H1_HANDOFF
                (0.64, -0.58,       1.5),
                (0.82, ARCH_SWING + 0.12, 0.5),  # Snappy boxer retraction + settle!
                (1.00, ARCH_SWING,  0.0),
            ]),
            yaw=heval(u, [
                (0.00, -0.12,  0.0),
                (0.28, -0.95, -0.5),
                (0.39, -1.12,  0.0),
                (0.47,  0.92, 22.0),
                (0.51,  1.10,  0.0),
                (0.56,  0.88,  0.0),  # H1_HANDOFF
                (0.64,  0.76, -1.8),
                (0.82, -0.18, -0.4),  # Snappy return
                (1.00, -0.12,  0.0),
            ]),
            roll=heval(u, [
                (0.00, -0.52,  0.0),
                (0.28, -1.12,  0.0),
                (0.39, -1.22,  0.0),
                (0.47, -1.02,  0.0),
                (0.56, -0.92,  0.0),  # H1_HANDOFF
                (0.64, -0.84,  0.0),
                (0.82, -0.50,  0.0),
                (1.00, -0.52,  0.0),
            ]),
            elbow=heval(u, [
                (0.00, ARCH_ELB, 0.0),
                (0.28,  0.52,    0.0),
                (0.39,  0.65,    0.0),
                (0.47,  0.42,    0.0),
                (0.56,  0.58,    0.0),  # H1_HANDOFF
                (0.64,  0.58,    0.0),
                (0.82, ARCH_ELB, 0.0),
                (1.00, ARCH_ELB, 0.0),
            ]),
        )
        arm_r = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00, ARCH_SWING, 0.0),
                (0.34, -0.58,      0.0),
                (0.47,  1.15,      8.0),
                (0.56,  1.28,      0.0),  # H1_HANDOFF (coiled & ready for Hit 2!)
                (0.64,  1.20,      0.0),
                (0.82, ARCH_SWING, 0.0),
                (1.00, ARCH_SWING, 0.0),
            ]),
            yaw=heval(u, [
                (0.00,  0.12, 0.0),
                (0.34,  0.35, 0.0),
                (0.47, -0.55, 0.0),
                (0.56, -0.52, 0.0),  # H1_HANDOFF
                (0.64, -0.42, 0.0),
                (0.82,  0.12, 0.0),
                (1.00,  0.12, 0.0),
            ]),
            roll=heval(u, [
                (0.00, 0.52, 0.0),
                (0.34, 0.38, 0.0),
                (0.47, 0.88, 0.0),
                (0.56, 0.88, 0.0),  # H1_HANDOFF
                (0.64, 0.82, 0.0),
                (0.82, 0.52, 0.0),
                (1.00, 0.52, 0.0),
            ]),
            elbow=heval(u, [
                (0.00, ARCH_ELB, 0.0),
                (0.34,  0.92,    0.0),
                (0.47,  1.15,    0.0),
                (0.56,  1.15,    0.0),  # H1_HANDOFF
                (0.64,  1.05,    0.0),
                (0.82, ARCH_ELB, 0.0),
                (1.00, ARCH_ELB, 0.0),
            ]),
        )
        pose = Pose(
            py_off=py_off,
            spin_yaw=spin_yaw,
            torso_lean=torso_lean,
            torso_twist=torso_twist,
            pelvis_pitch=pelvis_pitch,
            pelvis_roll=heval(u, [(0.00, 0.0, 0.0), (0.34, 0.16, 0.0), (0.47, -0.14, 0.0), (0.56, -0.11, 0.0), (0.64, -0.09, 0.0), (0.82, 0.0, 0.0), (1.00, 0.0, 0.0)]),
            rag_roll=rag_roll,
            waist_z_off=heval(u, [(0.00, ARCH_WZ, 0.0), (0.36, -0.10, 0.0), (0.47, 0.04, 0.0), (0.56, 0.03, 0.0), (0.64, 0.01, 0.0), (0.82, ARCH_WZ, 0.0), (1.00, ARCH_WZ, 0.0)]),
            head_pitch=heval(u, [(0.00, ARCH_HP, 0.0), (0.36, 0.28, 0.0), (0.47, -0.24, 0.0), (0.56, -0.18, 0.0), (0.64, -0.12, 0.0), (0.82, ARCH_HP, 0.0), (1.00, ARCH_HP, 0.0)]) + 0.16 * h_snap_p * z_env,
            head_yaw=heval(u, [(0.00, 0.0, 0.0), (0.36, 0.68, 0.0), (0.47, -0.42, 0.0), (0.56, -0.38, 0.0), (0.64, -0.30, 0.0), (0.82, 0.0, 0.0), (1.00, 0.0, 0.0)]) + 0.22 * h_snap_y * z_env,
            head_roll=heval(u, [(0.00, 0.0, 0.0), (0.36, -0.26, 0.0), (0.47, 0.30, 0.0), (0.56, 0.16, 0.0), (0.64, 0.12, 0.0), (0.82, 0.0, 0.0), (1.00, 0.0, 0.0)]) + 0.26 * h_snap_r * z_env + 0.09 * h_shud_r * z_env,
            sh_l_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.36, -0.18, 0.0), (0.47,  0.18, 0.0), (0.56,  0.15, 0.0), (0.64,  0.12, 0.0), (0.82, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_r_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.36,  0.14, 0.0), (0.47, -0.16, 0.0), (0.56, -0.13, 0.0), (0.64, -0.10, 0.0), (0.82, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_l_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.36, -0.06, 0.0), (0.47,  0.08, 0.0), (0.56,  0.05, 0.0), (0.64,  0.03, 0.0), (0.82, ARCH_SH_Y, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_r_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.36,  0.05, 0.0), (0.47, -0.04, 0.0), (0.56, -0.03, 0.0), (0.64, -0.02, 0.0), (0.82, ARCH_SH_Y, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            foot_lunge=True,
            leg_r_ang=heval(u, [(0.00, -0.46, 0.0), (0.34, -0.68, 0.0), (0.46, -0.82, 0.0), (0.56, -0.78, 0.0), (0.64, -0.74, 0.0), (0.82, -0.46, 0.0), (1.00, -0.46, 0.0)]),
            leg_l_ang=heval(u, [(0.00, -0.46, 0.0), (0.34, -0.58, 0.0), (0.46,  0.30, 0.0), (0.56,  0.26, 0.0), (0.64,  0.22, 0.0), (0.82, -0.46, 0.0), (1.00, -0.46, 0.0)]),
            leg_l_roll=-0.20,
            leg_r_roll=0.20,
            knee_r_ang=heval(u, [(0.00, 0.76, 0.0), (0.34, 1.08, 0.0), (0.46, 1.10, 0.0), (0.56, 1.07, 0.0), (0.64, 1.04, 0.0), (0.82, 0.76, 0.0), (1.00, 0.76, 0.0)]),
            knee_l_ang=heval(u, [(0.00, 0.76, 0.0), (0.34, 1.04, 0.0), (0.46, 0.28, 0.0), (0.56, 0.35, 0.0), (0.64, 0.40, 0.0), (0.82, 0.76, 0.0), (1.00, 0.76, 0.0)]),
            arm_r=arm_r,
            arm_l=arm_l,
        )
        hit = "hand_l" if (0.40 < u < 0.50) else None
        return pose, py_off, step_d, hit

    elif state == "TURKEY_HOOK_2":
        # HIT 2 OF 3-HIT TURKEY COMBO: QUICK LIGHTER RIGHT-HAND SNAP HOOK / CROSS!
        # Starts seamlessly from H1_HANDOFF (u=0.00 == TURKEY_HOOK at u=0.56), where right fist is ALREADY coiled!
        # Cancelable into TURKEY_HOOK_3 at u=0.56 (H2_HANDOFF), or snappy boxer recoil back to arch (0.56->1.00)!
        z_env = float(np.clip((u - 0.84) / 0.14, 0.0, 1.0))

        step_d = heval(u, [
            (0.00,  0.00,  0.0),
            (0.14, -0.04,  0.0),  # Tiny crisp plant
            (0.34,  0.48,  4.0),  # Quick boxing step-in!
            (0.44,  0.56,  0.2),  # Crisp settle
            (0.56,  0.54,  0.0),  # H2_HANDOFF
            (0.78,  0.40, -0.3),  # Snappy boxer recovery
            (1.00,  0.40,  0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.43,  0.0),
            (0.14, 0.41,  0.0),
            (0.34, 0.46,  0.2),
            (0.46, 0.44,  0.0),
            (0.56, 0.44,  0.0),  # H2_HANDOFF
            (0.78, 0.48,  0.1),
            (1.00, 0.47,  0.0),
        ])
        spin_yaw = heval(u, [
            (0.00,  0.56,  0.0),  # Exact match to H1_HANDOFF!
            (0.12,  0.62,  0.0),  # Micro-cock
            (0.30, -0.48, -9.0),  # Fast hip snap left!
            (0.40, -0.54,  0.0),  # Crisp overshoot
            (0.56, -0.45,  0.0),  # H2_HANDOFF
            (0.78,  0.04,  0.4),  # Snappy boxer guard-snap
            (1.00,  0.00,  0.0),
        ])
        torso_twist = heval(u, [
            (0.00,  1.00,  0.0),  # Exact match to H1_HANDOFF!
            (0.14,  1.08,  0.0),  # Micro-cock
            (0.34, -0.96, -15.0), # FAST snappy right-hand cross whip!
            (0.42, -1.06,  0.0),  # Overshoot
            (0.56, -0.88,  0.0),  # H2_HANDOFF (left/turkey shoulder now cocked back for Hit 3!)
            (0.78,  0.06,  0.6),  # Snappy boxer return
            (1.00,  0.00,  0.0),
        ])
        torso_lean = heval(u, [
            (0.00,  0.30,  0.0),  # Exact match to H1_HANDOFF!
            (0.14,  0.22,  0.0),
            (0.34,  0.38,  1.5),  # Compact athletic boxing lean
            (0.44,  0.26,  0.0),
            (0.56,  0.18,  0.0),  # H2_HANDOFF
            (0.80, ARCH_LEAN - 0.08, -0.5),
            (1.00, ARCH_LEAN,  0.0),
        ])
        pelvis_pitch = heval(u, [
            (0.00, -0.02,  0.0),
            (0.34, -0.04,  0.0),
            (0.56,  0.00,  0.0),  # H2_HANDOFF
            (0.80, ARCH_PELVIS, 0.0),
            (1.00, ARCH_PELVIS, 0.0),
        ])
        rag_roll = heval(u, [
            (0.00, -0.32,  0.0),  # Exact match to H1_HANDOFF!
            (0.14, -0.36,  0.0),
            (0.34,  0.32,  4.0),
            (0.44,  0.36,  0.0),
            (0.56,  0.24,  0.0),  # H2_HANDOFF
            (0.80, -0.03,  0.0),
            (1.00,  0.00,  0.0),
        ])
        # Right (non-turkey) arm fires a FAST, LIGHTER, CRISP boxing hook/cross!
        arm_r = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00,  1.28,  0.0),  # Exact match to H1_HANDOFF (already coiled behind!)
                (0.14,  1.34,  0.0),  # Crisp micro-load
                (0.34, -0.84, -18.0), # FAST snappy right-hand punch!
                (0.42, -0.92,  0.0),  # Tiny overshoot
                (0.56, -0.72,  0.0),  # H2_HANDOFF (elastic recoil settle)
                (0.80, ARCH_SWING, 0.0),
                (1.00, ARCH_SWING, 0.0),
            ]),
            yaw=heval(u, [
                (0.00, -0.52,  0.0),  # Exact match to H1_HANDOFF!
                (0.14, -0.62,  0.0),
                (0.34,  0.88, 16.0),  # Snaps across to the left!
                (0.42,  0.98,  0.0),
                (0.56,  0.76,  0.0),  # H2_HANDOFF
                (0.80,  0.12,  0.0),
                (1.00,  0.12,  0.0),
            ]),
            roll=heval(u, [
                (0.00,  0.88, 0.0),
                (0.34,  0.94, 0.0),
                (0.56,  0.84, 0.0),  # H2_HANDOFF
                (0.80,  0.52, 0.0),
                (1.00,  0.52, 0.0),
            ]),
            elbow=heval(u, [
                (0.00,  1.15, 0.0),
                (0.14,  1.22, 0.0),
                (0.34,  0.34, 0.0),  # Crisp extension on impact!
                (0.56,  0.54, 0.0),  # H2_HANDOFF
                (0.80, ARCH_ELB, 0.0),
                (1.00, ARCH_ELB, 0.0),
            ]),
        )
        # Left (turkey) arm pulls back as counterweight -> COCKED AND READY FOR HIT 3 OVERHEAD SMASH!
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00, -0.70, 0.0),  # Exact match to H1_HANDOFF!
                (0.34,  0.72, 6.0),  # Yanks back behind left hip as counterweight
                (0.56,  0.85, 0.0),  # H2_HANDOFF
                (0.80, ARCH_SWING, 0.0),
                (1.00, ARCH_SWING, 0.0),
            ]),
            yaw=heval(u, [
                (0.00,  0.88, 0.0),
                (0.34, -0.85, 0.0),
                (0.56, -0.95, 0.0),  # H2_HANDOFF
                (0.80, -0.12, 0.0),
                (1.00, -0.12, 0.0),
            ]),
            roll=heval(u, [
                (0.00, -0.92, 0.0),
                (0.34, -1.08, 0.0),
                (0.56, -1.10, 0.0),  # H2_HANDOFF
                (0.80, -0.52, 0.0),
                (1.00, -0.52, 0.0),
            ]),
            elbow=heval(u, [
                (0.00,  0.58, 0.0),
                (0.34,  0.62, 0.0),
                (0.56,  0.55, 0.0),  # H2_HANDOFF
                (0.80, ARCH_ELB, 0.0),
                (1.00, ARCH_ELB, 0.0),
            ]),
        )
        pose = Pose(
            py_off=py_off,
            spin_yaw=spin_yaw,
            torso_lean=torso_lean,
            torso_twist=torso_twist,
            pelvis_pitch=pelvis_pitch,
            pelvis_roll=heval(u, [(0.00, -0.11, 0.0), (0.34, 0.12, 0.0), (0.56, 0.09, 0.0), (0.80, 0.0, 0.0), (1.00, 0.0, 0.0)]),
            rag_roll=rag_roll,
            waist_z_off=heval(u, [(0.00, 0.03, 0.0), (0.34, 0.03, 0.0), (0.56, 0.01, 0.0), (0.80, ARCH_WZ, 0.0), (1.00, ARCH_WZ, 0.0)]),
            head_pitch=heval(u, [(0.00, -0.18, 0.0), (0.34, -0.16, 0.0), (0.56, -0.10, 0.0), (0.80, ARCH_HP, 0.0), (1.00, ARCH_HP, 0.0)]) + 0.14 * h_snap_p * z_env,
            head_yaw=heval(u, [(0.00, -0.38, 0.0), (0.34, 0.42, 0.0), (0.56, 0.32, 0.0), (0.80, 0.0, 0.0), (1.00, 0.0, 0.0)]) + 0.20 * h_snap_y * z_env,
            head_roll=heval(u, [(0.00, 0.16, 0.0), (0.34, -0.22, 0.0), (0.56, -0.14, 0.0), (0.80, 0.0, 0.0), (1.00, 0.0, 0.0)]) + 0.22 * h_snap_r * z_env,
            sh_l_z=heval(u, [(0.00,  0.15, 0.0), (0.34, -0.16, 0.0), (0.56, -0.14, 0.0), (0.80, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_r_z=heval(u, [(0.00, -0.13, 0.0), (0.34,  0.18, 0.0), (0.56,  0.14, 0.0), (0.80, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_l_y=heval(u, [(0.00,  0.05, 0.0), (0.34, -0.04, 0.0), (0.56, -0.03, 0.0), (0.80, ARCH_SH_Y, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_r_y=heval(u, [(0.00, -0.03, 0.0), (0.34,  0.08, 0.0), (0.56,  0.05, 0.0), (0.80, ARCH_SH_Y, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            foot_lunge=True,
            leg_r_ang=heval(u, [(0.00, -0.78, 0.0), (0.34,  0.22, 0.0), (0.56,  0.16, 0.0), (0.80, -0.46, 0.0), (1.00, -0.46, 0.0)]),
            leg_l_ang=heval(u, [(0.00,  0.26, 0.0), (0.34, -0.76, 0.0), (0.56, -0.68, 0.0), (0.80, -0.46, 0.0), (1.00, -0.46, 0.0)]),
            leg_l_roll=-0.20,
            leg_r_roll=0.20,
            knee_r_ang=heval(u, [(0.00, 1.07, 0.0), (0.34, 0.36, 0.0), (0.56, 0.42, 0.0), (0.80, 0.76, 0.0), (1.00, 0.76, 0.0)]),
            knee_l_ang=heval(u, [(0.00, 0.35, 0.0), (0.34, 1.04, 0.0), (0.56, 0.98, 0.0), (0.80, 0.76, 0.0), (1.00, 0.76, 0.0)]),
            arm_r=arm_r,
            arm_l=arm_l,
        )
        hit = "hand_r" if (0.24 < u < 0.40) else None
        return pose, py_off, step_d, hit

    elif state == "TURKEY_HOOK_3":
        # HIT 3 OF 3-HIT TURKEY COMBO: DEVASTATING VERTICAL TURKEY GROUND-SMASH FINISHER!
        # Starts seamlessly from H2_HANDOFF (u=0.00 == TURKEY_HOOK_2 at u=0.56).
        # 1. 0.00-0.38: Unwinds into an EXTREME demonic back-bend catapult, hoisting the raw turkey HIGH OVERHEAD
        #               with a creepy Sakurai tension-breath at the peak (0.34->0.41)!
        # 2. 0.41-0.51: 3-FRAME DEVASTATING VERTICAL SMASH! Spine folds violently forward, knees drop, and the
        #               turkey slams straight into the dirt!
        # 3. 0.51-0.66: Heavy dirt-embed crunch + elastic recoil (sells the 40-lb impact weight).
        # 4. 0.66-1.00: Pries the turkey off the ground & snaps crisply back into his demonic back-bend!
        z_env = float(np.clip((u - 0.85) / 0.13, 0.0, 1.0))

        step_d = heval(u, [
            (0.00,  0.00,  0.0),
            (0.32, -0.18, -0.3),  # Rocks back onto heels as he hoists the turkey skyward!
            (0.41, -0.22,  0.0),  # Tension breath at zenith
            (0.51,  0.62,  6.5),  # EXPLOSIVE forward stomp into the vertical slam!
            (0.66,  0.68,  0.0),  # Embedded in dirt
            (0.86,  0.54, -0.4),  # Snappy boxer peel-back
            (1.00,  0.54,  0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.44,  0.0),
            (0.32, 0.54,  0.3),   # Rises tall on toes hoisting the turkey overhead!
            (0.41, 0.56,  0.0),   # Zenith hang
            (0.51, 0.37, -3.6),   # DROPS HARD into deep slam crouch (feet cleanly planted!)
            (0.57, 0.35,  0.0),   # Dirt-embed compression bottom
            (0.66, 0.37,  0.3),   # Begins prying turkey up
            (0.84, 0.48,  0.2),   # Snappy rise into demonic arch
            (1.00, 0.47,  0.0),
        ])
        spin_yaw = heval(u, [
            (0.00, -0.45,  0.0),  # Exact match to H2_HANDOFF!
            (0.34, -0.14,  0.4),  # Squares up slightly to aim the overhead slam
            (0.41, -0.10,  0.0),
            (0.51,  0.14,  1.2),  # Drives left/turkey side straight down into the dirt!
            (0.66,  0.14,  0.0),
            (0.86,  0.00,  0.0),
            (1.00,  0.00,  0.0),
        ])
        torso_twist = heval(u, [
            (0.00, -0.88,  0.0),  # Exact match to H2_HANDOFF!
            (0.34, -0.28,  0.6),  # Opens chest skyward with left/turkey shoulder cocked high
            (0.41, -0.24,  0.0),
            (0.51,  0.26,  3.0),  # Drives left shoulder down into the ground-smash!
            (0.66,  0.22,  0.0),
            (0.86,  0.00,  0.0),
            (1.00,  0.00,  0.0),
        ])
        torso_lean = heval(u, [
            (0.00,  0.18,   0.0),  # Exact match to H2_HANDOFF!
            (0.34, -1.58,  -1.5),  # EXTREME CATAPULT BACK-BEND hoisting the turkey!
            (0.41, -1.68,   0.0),  # Creepy tension breath at max arch!
            (0.51,  1.12,  24.0),  # VIOLENT FULL-SPINE FORWARD FOLD SLAMMING DIRT!
            (0.57,  1.24,   0.0),  # Overshoot crunch into the ground!
            (0.66,  1.04,  -1.2),  # Heavy embed hold -> prying up
            (0.86, ARCH_LEAN - 0.10, -0.8),  # Snappy whip back to demonic back-bend!
            (1.00, ARCH_LEAN,  0.0),
        ])
        pelvis_pitch = heval(u, [
            (0.00,  0.00,  0.0),
            (0.34,  0.46,  0.3),  # Hips thrust way forward on overhead hoist
            (0.41,  0.50,  0.0),
            (0.51, -0.28, -4.0),  # Deep hip hinge into the ground smash!
            (0.66, -0.22,  0.4),
            (0.86, ARCH_PELVIS, 0.0),
            (1.00, ARCH_PELVIS, 0.0),
        ])
        rag_roll = heval(u, [
            (0.00,  0.24,  0.0),  # Exact match to H2_HANDOFF!
            (0.34,  0.18,  0.0),
            (0.41,  0.20,  0.0),
            (0.51, -0.26, -3.0),  # Leans weight over the left/turkey impact!
            (0.66, -0.22,  0.0),
            (0.86,  0.00,  0.0),
            (1.00,  0.00,  0.0),
        ])
        # Left (turkey) arm: hoists SKY HIGH overhead (-2.80) -> SLAMS VERTICALLY INTO THE DIRT!
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00,  0.85,   0.0),  # Exact match to H2_HANDOFF!
                (0.34, -2.55,  -2.5),  # Hoists giant raw turkey HIGH OVERHEAD!
                (0.41, -2.72,   0.0),  # Creepy tension breath at zenith!
                (0.51, -0.05,  28.0),  # DEVASTATING 3-FRAME VERTICAL SLAM INTO DIRT!
                (0.57,  0.08,   0.0),  # Embedded heavy in the ground!
                (0.66,  0.04,   0.5),  # Prying up off the dirt
                (0.86, ARCH_SWING + 0.10, 0.5),  # Snappy retraction
                (1.00, ARCH_SWING,  0.0),
            ]),
            yaw=heval(u, [
                (0.00, -0.95, 0.0),  # Exact match to H2_HANDOFF!
                (0.34, -0.15, 0.0),  # Brings overhead in line with spine
                (0.41, -0.10, 0.0),
                (0.51,  0.12, 0.0),  # Slams straight down in front of center!
                (0.66,  0.10, 0.0),
                (0.86, -0.12, 0.0),
                (1.00, -0.12, 0.0),
            ]),
            roll=heval(u, [
                (0.00, -1.10, 0.0),  # Exact match to H2_HANDOFF!
                (0.34, -0.32, 0.0),  # High narrow overhead hoist
                (0.41, -0.28, 0.0),
                (0.51, -0.22, 0.0),  # Straight vertical smash!
                (0.66, -0.26, 0.0),
                (0.86, -0.52, 0.0),
                (1.00, -0.52, 0.0),
            ]),
            elbow=heval(u, [
                (0.00,  0.55, 0.0),  # Exact match to H2_HANDOFF!
                (0.34,  0.32, 0.0),  # Nearly straight skyward hoist
                (0.41,  0.24, 0.0),
                (0.51,  0.18, 0.0),  # Full reach straight down into dirt!
                (0.66,  0.34, 0.0),
                (0.86, ARCH_ELB, 0.0),
                (1.00, ARCH_ELB, 0.0),
            ]),
        )
        # Right arm counter-balances low/back on hoist, braces wide on the ground smash!
        arm_r = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00, -0.72, 0.0),  # Exact match to H2_HANDOFF!
                (0.34,  0.95, 0.0),  # Flings back as counterweight on overhead hoist
                (0.41,  1.05, 0.0),
                (0.51,  1.25, 0.0),  # Flung high behind him as left arm slams the ground!
                (0.66,  1.15, 0.0),
                (0.86, ARCH_SWING, 0.0),
                (1.00, ARCH_SWING, 0.0),
            ]),
            yaw=heval(u, [(0.00, 0.76, 0.0), (0.34, -0.25, 0.0), (0.51, -0.35, 0.0), (0.86, 0.12, 0.0), (1.00, 0.12, 0.0)]),
            roll=heval(u, [(0.00, 0.84, 0.0), (0.34, 0.72, 0.0), (0.51, 0.96, 0.0), (0.86, 0.52, 0.0), (1.00, 0.52, 0.0)]),
            elbow=heval(u, [(0.00, 0.54, 0.0), (0.34, 0.65, 0.0), (0.51, 0.82, 0.0), (0.86, ARCH_ELB, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        pose = Pose(
            py_off=py_off,
            spin_yaw=spin_yaw,
            torso_lean=torso_lean,
            torso_twist=torso_twist,
            pelvis_pitch=pelvis_pitch,
            pelvis_roll=heval(u, [(0.00, 0.09, 0.0), (0.34, 0.08, 0.0), (0.51, -0.10, 0.0), (0.66, -0.08, 0.0), (0.86, 0.0, 0.0), (1.00, 0.0, 0.0)]),
            rag_roll=rag_roll,
            waist_z_off=heval(u, [(0.00, 0.01, 0.0), (0.34, -0.14, 0.0), (0.51, 0.08, 0.0), (0.66, 0.06, 0.0), (0.86, ARCH_WZ, 0.0), (1.00, ARCH_WZ, 0.0)]),
            head_pitch=heval(u, [(0.00, -0.10, 0.0), (0.34, 0.45, 0.0), (0.41, 0.52, 0.0), (0.51, -0.45, 0.0), (0.66, -0.35, 0.0), (0.86, ARCH_HP, 0.0), (1.00, ARCH_HP, 0.0)]) + 0.16 * h_snap_p * z_env,
            head_yaw=heval(u, [(0.00, 0.32, 0.0), (0.34, 0.08, 0.0), (0.51, -0.12, 0.0), (0.86, 0.0, 0.0), (1.00, 0.0, 0.0)]) + 0.22 * h_snap_y * z_env,
            head_roll=heval(u, [(0.00, -0.14, 0.0), (0.34, -0.12, 0.0), (0.51, 0.18, 0.0), (0.86, 0.0, 0.0), (1.00, 0.0, 0.0)]) + 0.26 * h_snap_r * z_env + 0.09 * h_shud_r * z_env,
            sh_l_z=heval(u, [(0.00, -0.14, 0.0), (0.34, -0.10, 0.0), (0.51, 0.18, 0.0), (0.66, 0.15, 0.0), (0.86, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_r_z=heval(u, [(0.00,  0.14, 0.0), (0.34, -0.06, 0.0), (0.51, -0.14, 0.0), (0.66, -0.12, 0.0), (0.86, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_l_y=heval(u, [(0.00, -0.03, 0.0), (0.34,  0.14, 0.0), (0.51, -0.10, 0.0), (0.66, -0.08, 0.0), (0.86, ARCH_SH_Y, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_r_y=heval(u, [(0.00,  0.05, 0.0), (0.34, -0.04, 0.0), (0.51,  0.06, 0.0), (0.86, ARCH_SH_Y, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            foot_lunge=True,
            leg_r_ang=heval(u, [(0.00,  0.16, 0.0), (0.34, -0.22, 0.0), (0.51, -0.95, 0.0), (0.66, -0.90, 0.0), (0.86, -0.46, 0.0), (1.00, -0.46, 0.0)]),
            leg_l_ang=heval(u, [(0.00, -0.68, 0.0), (0.34, -0.32, 0.0), (0.51, -0.82, 0.0), (0.66, -0.78, 0.0), (0.86, -0.46, 0.0), (1.00, -0.46, 0.0)]),
            leg_l_roll=-0.22,
            leg_r_roll=0.22,
            knee_r_ang=heval(u, [(0.00, 0.42, 0.0), (0.34, 0.34, 0.0), (0.51, 1.46, 0.0), (0.66, 1.42, 0.0), (0.86, 0.76, 0.0), (1.00, 0.76, 0.0)]),
            knee_l_ang=heval(u, [(0.00, 0.98, 0.0), (0.34, 0.42, 0.0), (0.51, 1.38, 0.0), (0.66, 1.34, 0.0), (0.86, 0.76, 0.0), (1.00, 0.76, 0.0)]),
            arm_r=arm_r,
            arm_l=arm_l,
        )
        hit = "hand_l" if (0.43 < u < 0.56) else None
        return pose, py_off, step_d, hit

    elif state == "TURKEY_JAB":
        # CAPTAIN FALCON FORWARD-SMASH INSPIRED SUPER-CHARGED TURKEY JAB!
        # 1. 0.00-0.42: Deep sprinter's charge — drops low, coils turkey (left) hip & shoulder way back with turkey
        #               tucked tight at his hip like a loaded cannon + ramping Smash-style charge vibration!
        # 2. 0.42-0.50: 3-FRAME NUCLEAR MISSILE LUNGE — blasts 1.45m forward into a 45-deg diagonal line, back leg
        #               locked razor-straight behind him, raw turkey rammed straight forward like a piston!
        # 3. 0.50-0.78: Iconic Captain Falcon hold + DAMPED BACK-LEG RECOIL JIGGLE (shockwave quiver down the
        #               extended back leg & subtle hip suspension bounce selling massive kinetic force!).
        # 4. 0.78-1.00: Snappy boxer recovery back into his demonic back-bend stance.
        z_env = float(np.clip(1.0 - (u - 0.10) / 0.10, 0.0, 1.0)) + float(np.clip((u - 0.88) / 0.10, 0.0, 1.0))
        z_env = min(1.0, z_env)

        # Smash-style ramping charge tremor (u = 0.20 -> 0.42)
        chg_env = float(np.clip((u - 0.18) / 0.18, 0.0, 1.0)) * float(np.clip((0.43 - u) / 0.03, 0.0, 1.0))
        chg_vib = chg_env * float(np.sin(t * 78.0))

        # Captain Falcon damped recoil jiggle after slamming into full extension (u = 0.50 -> 0.78)!
        if u > 0.50:
            _rdt = (u - 0.50) * 2.4
            _rec_env = float(np.exp(-5.8 * _rdt)) * float(np.clip((0.79 - u) / 0.05, 0.0, 1.0))
            leg_jig = _rec_env * float(np.sin(_rdt * 42.0))
            leg_jig_hi = _rec_env * float(np.sin(_rdt * 58.0 + 0.5))
        else:
            leg_jig = 0.0
            leg_jig_hi = 0.0

        step_d = heval(u, [
            (0.00,  0.00,  0.0),
            (0.24, -0.24, -0.4),  # Coils back into deep sprinter crouch
            (0.42, -0.32,  0.0),  # Max charge!
            (0.50,  1.12, 16.0),  # NUCLEAR 1.44m MISSILE LUNGE!
            (0.56,  1.24,  0.3),  # Braking skid into hold
            (0.78,  1.20,  0.0),  # Iconic diagonal missile hold
            (0.92,  0.96, -0.5),  # Snappy boxer peel-back
            (1.00,  0.96,  0.0),
        ])
        py_off = heval(u, [
            (0.00, 0.47,  0.0),
            (0.24, 0.38, -0.2),   # Drops low into loaded sprinter's crouch
            (0.42, 0.35,  0.0),   # Compressed coil!
            (0.50, 0.36,  0.4),   # Low aerodynamic missile lunge!
            (0.56, 0.35,  0.0),
            (0.78, 0.36,  0.0),
            (0.90, 0.48,  0.2),   # Snappy rise into demonic arch
            (1.00, 0.47,  0.0),
        ]) + 0.018 * leg_jig + 0.006 * chg_vib

        spin_yaw = heval(u, [
            (0.00,  0.00,  0.0),
            (0.24, -0.48, -0.4),  # Coils left/turkey hip back, right hip forward
            (0.42, -0.56,  0.0),  # Tension hold
            (0.50,  0.32,  9.0),  # Drives left hip violently forward into the spear-jab!
            (0.56,  0.38,  0.0),  # Slight overshoot
            (0.78,  0.32,  0.0),
            (0.92,  0.00,  0.0),
            (1.00,  0.00,  0.0),
        ]) + 0.03 * chg_vib

        torso_twist = heval(u, [
            (0.00,  0.00,  0.0),
            (0.24, -0.86, -0.5),  # Turkey shoulder wound WAY back, right shoulder forward
            (0.42, -0.96,  0.0),  # Loaded coil!
            (0.50,  0.54, 16.0),  # PISTON SHOULDER DRIVE straight forward!
            (0.55,  0.62,  0.0),  # Peak extension overshoot
            (0.60,  0.52,  0.0),  # Elastic settle into iconic hold
            (0.78,  0.48,  0.0),
            (0.92, -0.05, -0.4),  # Snappy boxer snap-back
            (1.00,  0.00,  0.0),
        ]) + 0.05 * chg_vib + 0.04 * leg_jig

        torso_lean = heval(u, [
            (0.00, ARCH_LEAN,  0.0),
            (0.24,  0.38,      0.6),  # Drops out of demonic arch into low forward-leaning sprinter crouch!
            (0.42,  0.46,      0.0),  # Coiled low like Captain Falcon frames 06-17!
            (0.50,  0.96,      8.0),  # 45-DEGREE FORWARD MISSILE LINE!
            (0.55,  1.04,      0.0),  # Overshoot thrust
            (0.60,  0.94,      0.0),  # Elastic recoil settle
            (0.78,  0.90,      0.0),  # Holds iconic missile pose
            (0.92, ARCH_LEAN - 0.10, -0.6),  # Snappy whip back to demonic back-bend!
            (1.00, ARCH_LEAN,  0.0),
        ]) + 0.03 * leg_jig

        pelvis_pitch = heval(u, [
            (0.00, ARCH_PELVIS, 0.0),
            (0.24, -0.14,       0.0),
            (0.42, -0.18,       0.0),
            (0.50, -0.42,      -3.0),  # Straight diagonal spine-to-back-leg line!
            (0.78, -0.38,       0.0),
            (0.92, ARCH_PELVIS, 0.0),
            (1.00, ARCH_PELVIS, 0.0),
        ])

        rag_roll = heval(u, [
            (0.00,  0.00,  0.0),
            (0.42,  0.24,  0.0),
            (0.50, -0.18, -3.0),
            (0.78, -0.14,  0.0),
            (0.92,  0.00,  0.0),
            (1.00,  0.00,  0.0),
        ])

        # Left (turkey) arm: tucked tight at back hip on charge -> RAMMED STRAIGHT FORWARD like a piston!
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00, ARCH_SWING,  0.0),
                (0.24,  0.88,       0.4),  # Cocked tight back at left hip!
                (0.42,  0.98,       0.0),  # Max stored charge!
                (0.50, -1.62,     -28.0),  # 3-FRAME NUCLEAR PISTON JAB STRAIGHT FORWARD!
                (0.54, -1.72,       0.0),  # Peak overshoot!
                (0.59, -1.58,       0.0),  # Elastic recoil settle
                (0.78, -1.54,       0.0),  # Iconic extended ram hold
                (0.92, ARCH_SWING + 0.10, 0.4),
                (1.00, ARCH_SWING,  0.0),
            ]) + 0.06 * chg_vib + 0.05 * leg_jig,
            yaw=heval(u, [
                (0.00, -0.12,  0.0),
                (0.24, -0.48,  0.0),  # Tight tucked coil
                (0.42, -0.54,  0.0),
                (0.50, -0.78, -4.0),  # Compensates torso twist -> aims DEAD STRAIGHT AHEAD along +Z!
                (0.78, -0.72,  0.0),
                (0.92, -0.12,  0.0),
                (1.00, -0.12,  0.0),
            ]),
            roll=heval(u, [
                (0.00, -0.52,  0.0),
                (0.42, -0.58,  0.0),
                (0.50, -0.18,  0.0),  # Tight straight spear line!
                (0.78, -0.20,  0.0),
                (0.92, -0.52,  0.0),
                (1.00, -0.52,  0.0),
            ]),
            elbow=heval(u, [
                (0.00, ARCH_ELB,  0.0),
                (0.24,  1.38,     0.0),  # Tightly chambered piston bend!
                (0.42,  1.48,     0.0),  # Max compression!
                (0.50,  0.08,   -18.0),  # RAZOR-STRAIGHT PISTON LOCK-OUT!
                (0.78,  0.12,     0.0),
                (0.92, ARCH_ELB,  0.0),
                (1.00, ARCH_ELB,  0.0),
            ]) + 0.04 * abs(leg_jig),
        )
        # Right (non-turkey) arm: guards forward on charge -> punches violently back behind ribs on thrust!
        arm_r = ArmPose(
            mode="fk",
            swing=heval(u, [
                (0.00, ARCH_SWING, 0.0),
                (0.24, -0.78,      0.0),  # Boxer's sighting guard in front during charge
                (0.42, -0.84,      0.0),
                (0.50,  1.32,     18.0),  # Yanks violently back behind ribs like Captain Falcon!
                (0.78,  1.26,      0.0),
                (0.92, ARCH_SWING, 0.0),
                (1.00, ARCH_SWING, 0.0),
            ]),
            yaw=heval(u, [(0.00, 0.12, 0.0), (0.42, 0.42, 0.0), (0.50, -0.28, 0.0), (0.78, -0.24, 0.0), (0.92, 0.12, 0.0), (1.00, 0.12, 0.0)]),
            roll=heval(u, [(0.00, 0.52, 0.0), (0.42, 0.42, 0.0), (0.50, 0.68, 0.0), (0.78, 0.62, 0.0), (0.92, 0.52, 0.0), (1.00, 0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.42, 1.32, 0.0), (0.50, 1.42, 0.0), (0.78, 1.35, 0.0), (0.92, ARCH_ELB, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )

        # Front leg (right): deep athletic lunge bend; Back leg (left): LOCKED RAZOR-STRAIGHT + CAPTAIN FALCON RECOIL JIGGLE!
        leg_r_ang = heval(u, [
            (0.00, -0.46, 0.0),
            (0.24, -0.88, 0.0),
            (0.42, -0.94, 0.0),
            (0.50, -1.10, 0.0),  # Deep forward sprinter lunge!
            (0.78, -1.04, 0.0),
            (0.92, -0.46, 0.0),
            (1.00, -0.46, 0.0),
        ]) + 0.06 * leg_jig
        knee_r_ang = heval(u, [
            (0.00, 0.76, 0.0),
            (0.24, 1.24, 0.0),
            (0.42, 1.32, 0.0),
            (0.50, 1.48, 0.0),   # Deep bent front knee absorbing the missile lunge!
            (0.78, 1.42, 0.0),
            (0.92, 0.76, 0.0),
            (1.00, 0.76, 0.0),
        ]) + 0.12 * leg_jig
        leg_l_ang = heval(u, [
            (0.00, -0.46, 0.0),
            (0.24, -0.42, 0.0),
            (0.42, -0.36, 0.0),
            (0.50,  1.22, 14.0), # FULL RAZOR-STRAIGHT DIAGONAL BACK LEG (Captain Falcon F-Smash!)
            (0.78,  1.16, 0.0),
            (0.92, -0.46, 0.0),
            (1.00, -0.46, 0.0),
        ]) + 0.22 * leg_jig + 0.08 * leg_jig_hi  # CAPTAIN FALCON BACK-LEG RECOIL JIGGLE!
        knee_l_ang = heval(u, [
            (0.00, 0.76, 0.0),
            (0.24, 1.10, 0.0),
            (0.42, 1.18, 0.0),
            (0.50, 0.08, -10.0), # Locked straight!
            (0.78, 0.12, 0.0),
            (0.92, 0.76, 0.0),
            (1.00, 0.76, 0.0),
        ]) + 0.24 * abs(leg_jig)  # Knee-bend recoil quiver down the extended leg!

        pose = Pose(
            py_off=py_off,
            spin_yaw=spin_yaw,
            torso_lean=torso_lean,
            torso_twist=torso_twist,
            pelvis_pitch=pelvis_pitch,
            pelvis_roll=heval(u, [(0.00, 0.0, 0.0), (0.42, 0.14, 0.0), (0.50, -0.14, 0.0), (0.78, -0.10, 0.0), (0.92, 0.0, 0.0), (1.00, 0.0, 0.0)]),
            rag_roll=rag_roll,
            waist_z_off=heval(u, [(0.00, ARCH_WZ, 0.0), (0.42, -0.06, 0.0), (0.50, 0.08, 0.0), (0.78, 0.06, 0.0), (0.92, ARCH_WZ, 0.0), (1.00, ARCH_WZ, 0.0)]),
            # Head locked fiercely forward on target through charge AND missile thrust!
            head_pitch=heval(u, [(0.00, ARCH_HP, 0.0), (0.42, -0.28, 0.0), (0.50, -0.62, 0.0), (0.78, -0.58, 0.0), (0.92, ARCH_HP, 0.0), (1.00, ARCH_HP, 0.0)]) + 0.14 * h_snap_p * z_env,
            head_yaw=heval(u, [(0.00, 0.0, 0.0), (0.42, 0.62, 0.0), (0.50, -0.42, 0.0), (0.78, -0.38, 0.0), (0.92, 0.0, 0.0), (1.00, 0.0, 0.0)]) + 0.18 * h_snap_y * z_env,
            head_roll=heval(u, [(0.00, 0.0, 0.0), (0.42, -0.18, 0.0), (0.50, 0.22, 0.0), (0.78, 0.18, 0.0), (0.92, 0.0, 0.0), (1.00, 0.0, 0.0)]) + 0.22 * h_snap_r * z_env,
            sh_l_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.42, -0.20, 0.0), (0.50,  0.22, 0.0), (0.78,  0.18, 0.0), (0.92, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]) + 0.015 * chg_vib,
            sh_r_z=heval(u, [(0.00, ARCH_SH_Z, 0.0), (0.42,  0.16, 0.0), (0.50, -0.18, 0.0), (0.78, -0.15, 0.0), (0.92, ARCH_SH_Z, 0.0), (1.00, ARCH_SH_Z, 0.0)]),
            sh_l_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.42, -0.05, 0.0), (0.50,  0.04, 0.0), (0.78,  0.03, 0.0), (0.92, ARCH_SH_Y, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            sh_r_y=heval(u, [(0.00, ARCH_SH_Y, 0.0), (0.42,  0.04, 0.0), (0.50, -0.04, 0.0), (0.78, -0.03, 0.0), (0.92, ARCH_SH_Y, 0.0), (1.00, ARCH_SH_Y, 0.0)]),
            foot_lunge=True,
            leg_l_ang=leg_l_ang,
            leg_r_ang=leg_r_ang,
            leg_l_roll=-0.16,
            leg_r_roll=0.18,
            knee_l_ang=knee_l_ang,
            knee_r_ang=knee_r_ang,
            arm_r=arm_r,
            arm_l=arm_l,
        )
        hit = "hand_l" if (0.44 < u < 0.56) else None
        return pose, py_off, step_d, hit

    else:
        # FLINCH: Stagger-recoil when Teehee breaks Ham-Bear's poise with a heavy greatsword blow!
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.28, -0.58, -1.5), (0.65, -0.62, 0.0), (1.00, -0.52, 0.0)])
        py_off = heval(u, [(0.00, 0.47, 0.0), (0.28, 0.43, 0.0), (1.00, 0.47, 0.0)])
        arm_r = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, ARCH_SWING, 0.0), (0.28, -0.45, 0.0), (1.00, ARCH_SWING, 0.0)]),
            yaw=heval(u, [(0.00, 0.12, 0.0), (0.28, -0.65, 0.0), (1.00, 0.12, 0.0)]),
            roll=heval(u, [(0.00, 0.52, 0.0), (0.28, 1.05, 0.0), (1.00, 0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.28, 0.65, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, ARCH_SWING, 0.0), (0.28, -0.35, 0.0), (1.00, ARCH_SWING, 0.0)]),
            yaw=heval(u, [(0.00, -0.12, 0.0), (0.28, 0.65, 0.0), (1.00, -0.12, 0.0)]),
            roll=heval(u, [(0.00, -0.52, 0.0), (0.28, -1.05, 0.0), (1.00, -0.52, 0.0)]),
            elbow=heval(u, [(0.00, ARCH_ELB, 0.0), (0.28, 0.65, 0.0), (1.00, ARCH_ELB, 0.0)]),
        )
        pose = Pose(
            py_off=py_off,
            torso_lean=heval(u, [(0.00, ARCH_LEAN, 0.0), (0.28, ARCH_LEAN - 0.55, 0.0), (0.65, ARCH_LEAN - 0.25, 0.0), (1.00, ARCH_LEAN, 0.0)]),
            torso_twist=heval(u, [(0.00, 0.0, 0.0), (0.28, -0.45, 0.0), (1.00, 0.0, 0.0)]),
            pelvis_pitch=heval(u, [(0.00, ARCH_PELVIS, 0.0), (0.28, 0.52, 0.0), (1.00, ARCH_PELVIS, 0.0)]),
            waist_z_off=ARCH_WZ,
            rag_roll=heval(u, [(0.00, 0.0, 0.0), (0.28, 0.36, 0.0), (1.00, 0.0, 0.0)]),
            head_pitch=heval(u, [(0.00, ARCH_HP, 0.0), (0.28, 0.65, 0.0), (1.00, ARCH_HP, 0.0)]),
            head_roll=heval(u, [(0.00, 0.0, 0.0), (0.28, -0.42, 0.0), (1.00, 0.0, 0.0)]),
            sh_r_z=ARCH_SH_Z, sh_l_z=ARCH_SH_Z, sh_r_y=ARCH_SH_Y, sh_l_y=ARCH_SH_Y,
            foot_lunge=True,
            leg_l_ang=heval(u, [(0.00, -0.46, 0.0), (0.28, -0.68, 0.0), (1.00, -0.46, 0.0)]),
            leg_r_ang=heval(u, [(0.00, -0.46, 0.0), (0.28, -0.22, 0.0), (1.00, -0.46, 0.0)]),
            leg_l_roll=-0.18, leg_r_roll=0.18,
            knee_l_ang=heval(u, [(0.00, 0.76, 0.0), (0.28, 1.02, 0.0), (1.00, 0.76, 0.0)]),
            knee_r_ang=heval(u, [(0.00, 0.76, 0.0), (0.28, 0.52, 0.0), (1.00, 0.76, 0.0)]),
            arm_r=arm_r, arm_l=arm_l,
        )
        return pose, py_off, step_d, None


# ---------------------------------------------------------------------------
# Renderer (uses visuals/rig.py eval_skeleton + draw_limbs!)
# ---------------------------------------------------------------------------

def draw_ham_bear(draw_fn, joints: dict, meshes: dict, pose: Pose, emissive: float = 0.0, t: float = 0.0, actor: dict = None) -> None:
    """Draws Ham-Bear's ReDead split-cavity torso, bending bony spine, raw ribs, SpringChain torn flesh, Sakurai limb-scale pops, and expressive face."""
    p_root = joints["pelvis"]
    u_torso = joints["torso"]
    h_root_raw = joints["head"]

    # Sakurai combat state context (hyper-armor glow, active-frame limb-scale exaggeration, expressive face!)
    st = actor.get("state", "HAM_WALK") if actor is not None else "HAM_WALK"
    u_st = float(actor.get("u", 0.0)) if actor is not None else 0.0
    hb = actor.get("hit_bone") if actor is not None else None
    meta = HAM_BEAR_MOVES.get(st, {})
    is_hyper = bool(meta.get("hyper_armor", False)) and (0.14 <= u_st <= 0.66)
    ha_glow = (0.28 + 0.22 * abs(float(np.sin(t * 28.0)))) if is_hyper else 0.0
    jab_glint = 0.52 if (st == "TURKEY_JAB" and 0.26 <= u_st <= 0.44) else 0.0
    is_aggro = st in ("TURKEY_JAB", "TURKEY_HOOK", "TURKEY_HOOK_2", "TURKEY_HOOK_3", "HAM_DASH", "HAM_BITE", "HAM_GRAB", "SLINKY_KICK")
    is_hurt = st in ("FLINCH", "LAUNCHED")

    # Sakurai active-frame limb scaling (DK/Bowser/Falcon big-hit extremity pop!)
    tk_pop = 1.28 if (hb == "hand_l" or (st in ("TURKEY_JAB", "TURKEY_HOOK_3") and 0.36 <= u_st <= 0.62)) else 1.0
    foot_l_pop = 1.30 if (hb == "foot_l" or (st == "SLINKY_KICK" and 0.24 <= u_st <= 0.50)) else 1.0
    head_pop = 1.22 if (hb == "head" or (st in ("HAM_BITE", "HAM_GRAB") and 0.25 <= u_st <= 0.60)) else 1.0
    h_root = (h_root_raw @ mat4_scale(head_pop, head_pop, head_pop)) if head_pop != 1.0 else h_root_raw

    _sx, _sy, _sz = pose.stretch_vec
    _has_stretch = (_sx != 1.0 or _sy != 1.0 or _sz != 1.0)
    _st_mat = mat4_scale(_sx, _sy, _sz) if _has_stretch else None
    p_draw = (p_root @ _st_mat) if _has_stretch else p_root
    u_draw = (u_torso @ _st_mat) if _has_stretch else u_torso

    # 1. Leaner decrepit pelvis half + bloody hollowed-out rim + shredded pink belly remnant + blood drips + tail
    _stex = meshes.get("sherpa_tex")
    draw_fn(meshes["torso_lower"], p_draw, tex=_stex, emissive=emissive, fur="ham_curl")
    draw_fn(meshes["pelvis_gore_rim"], p_draw, emissive=emissive + 0.06)
    draw_fn(meshes["belly_patch"], p_draw @ mat4_translate(0.0, 0.15, 0.20) @ mat4_scale(1.00, 0.72, 0.62), emissive=emissive + 0.03)
    draw_fn(meshes["tail_puff"], p_draw @ mat4_translate(0.0, 0.15, -0.24), tex=_stex, emissive=emissive, fur="ham_curl")
    # Sculptural 3D wool bobble clusters wrapping Ham Bear's plush pelvis!
    if "wool_bobble" in meshes:
        for bi, (bx, by, bz, bsc) in enumerate((
            (-0.24, 0.16, 0.08, 1.05), (0.24, 0.16, 0.08, 1.05),
            (-0.22, 0.12, -0.14, 0.95), (0.22, 0.12, -0.14, 0.95),
            (-0.14, 0.08, 0.18, 0.88), (0.14, 0.08, 0.18, 0.88),
        )):
            draw_fn(meshes["wool_bobble_mid" if bi % 2 == 0 else "wool_bobble"], p_draw @ mat4_translate(bx, by, bz) @ mat4_rot_y(bi * 1.1) @ mat4_scale(bsc, bsc, bsc), tex=_stex, emissive=emissive, fur="ham_curl")
    # Blood stains & dripping streaks hugging the leaner eaten pelvis rim
    for bx_s, by_s, bz_s, bsc in (
        (-0.14, 0.23, 0.20, 0.90), (0.13, 0.22, 0.21, 0.95), (0.01, 0.25, 0.23, 0.80),
        (-0.21, 0.22, 0.08, 0.78), (0.21, 0.23, 0.09, 0.82), (0.0, 0.24, -0.21, 0.85),
    ):
        draw_fn(meshes["blood_stain"], p_draw @ mat4_translate(bx_s, by_s, bz_s) @ mat4_scale(bsc, bsc * 0.65, bsc * 0.65), emissive=emissive + 0.08)
        draw_fn(meshes["blood_drip"], p_draw @ mat4_translate(bx_s, by_s, bz_s + (0.025 if bz_s > 0 else -0.025)), emissive=emissive + 0.08)

    # 2. Leaner upper muscular gorilla chest half + bloody hollowed-out bottom rim (coily plush sherpa hair!)
    draw_fn(meshes["torso_upper"], u_draw, tex=_stex, emissive=emissive, fur="ham_curl")
    draw_fn(meshes["chest_gore_rim"], u_draw, emissive=emissive + 0.06)
    # 3D sculpted corkscrew wool-coil tufts along his shoulders & back!
    if "coil_tuft" in meshes:
        for ci, (cx, cy, cz, crx, crz, csc) in enumerate((
            (-0.24, 0.90, 0.02, 0.25, 0.85, 1.05), (0.24, 0.90, 0.02, 0.25, -0.85, 1.05),
            (-0.18, 0.94, -0.10, -0.55, 0.50, 0.95), (0.18, 0.94, -0.10, -0.55, -0.50, 0.95),
            (0.0, 0.92, -0.18, -0.95, 0.0, 1.00), (-0.26, 0.78, -0.06, -0.20, 1.10, 0.88),
            (0.26, 0.78, -0.06, -0.20, -1.10, 0.88),
        )):
            cbob = float(np.sin(t * 7.5 + ci * 1.4)) * 0.14
            draw_fn(
                meshes["coil_tuft" if ci % 2 == 0 else "coil_tuft_hi"],
                u_draw @ mat4_translate(cx, cy, cz) @ mat4_rot_x(crx + cbob) @ mat4_rot_z(crz) @ mat4_scale(csc, csc, csc),
                emissive=emissive,
            )
    # Sculptural 3D wool bobble clusters puffing out along his shoulders, chest, & upper back!
    if "wool_bobble" in meshes:
        for bi, (bx, by, bz, bsc) in enumerate((
            (-0.25, 0.84, 0.12, 1.12), (0.25, 0.84, 0.12, 1.12),
            (-0.22, 0.74, 0.18, 0.96), (0.22, 0.74, 0.18, 0.96),
            (0.0, 0.86, 0.20, 1.04), (-0.12, 0.92, 0.10, 0.92), (0.12, 0.92, 0.10, 0.92),
            (-0.24, 0.80, -0.16, 1.08), (0.24, 0.80, -0.16, 1.08), (0.0, 0.84, -0.22, 1.14),
        )):
            draw_fn(meshes["wool_bobble" if bi % 2 == 0 else "wool_bobble_mid"], u_draw @ mat4_translate(bx, by, bz) @ mat4_rot_y(bi * 0.9) @ mat4_scale(bsc, bsc, bsc), tex=_stex, emissive=emissive, fur="ham_curl")

    # 3. Exposed Articulated Bony Spine connecting pelvis (0, 0.25, -0.06) -> chest (0, 0.63, -0.06)!
    # Dynamically adds vertebrae & stretches taut when pelvis and upper torso separate (e.g. SLINKY_KICK)!
    _sp0 = (p_root @ np.array([0.0, 0.25, -0.06, 1.0], dtype=np.float32))[:3]
    _sp1 = (u_torso @ np.array([0.0, 0.63, -0.06, 1.0], dtype=np.float32))[:3]
    _sp_dir = _sp1 - _sp0
    _sp_len = float(np.linalg.norm(_sp_dir)) + 1e-6
    _sp_stretch = max(1.0, _sp_len / (0.48 * HAM_BEAR_RIG.root_scale))
    _n_verts = int(np.clip(round(5.0 * _sp_stretch), 5, 13))
    _sp_rot_base = p_root.copy()
    _sp_rot_base[:3, 3] = 0.0
    # When stretched far apart, build an axis-aligned frame along _sp_dir so vertebrae & crimson tendons bridge cleanly!
    _sp_u = _sp_dir / _sp_len
    _sp_ref = np.array([0.0, 1.0, 0.0], dtype=np.float32) if abs(float(_sp_u[1])) < 0.90 else np.array([1.0, 0.0, 0.0], dtype=np.float32)
    _sp_x = np.cross(_sp_u, _sp_ref)
    _sp_x /= float(np.linalg.norm(_sp_x)) + 1e-6
    _sp_z = np.cross(_sp_x, _sp_u)
    _sp_align = np.eye(4, dtype=np.float32)
    _sp_align[:3, 0], _sp_align[:3, 1], _sp_align[:3, 2] = _sp_x, _sp_u, _sp_z
    _sp_sag = max(0.0, (_sp_stretch - 1.25) * 0.14)
    for vi in range(_n_verts):
        fv = vi / max(1.0, float(_n_verts - 1))
        _vp = _sp0 * (1.0 - fv) + _sp1 * fv
        if _sp_sag > 0.0:
            _vp = _vp + np.array([0.0, -_sp_sag * float(np.sin(fv * np.pi)), 0.0], dtype=np.float32)
        if _sp_stretch > 1.35:
            _v_sc = min(1.85, 0.85 + 0.35 * _sp_stretch)
            v_mat = (
                mat4_translate(float(_vp[0]), float(_vp[1]), float(_vp[2]))
                @ _sp_align
                @ mat4_scale(0.88 * HAM_BEAR_RIG.root_scale, _v_sc * HAM_BEAR_RIG.root_scale, 0.88 * HAM_BEAR_RIG.root_scale)
            )
            _btex = meshes.get("bone_tex")
            draw_fn(meshes["spine_vert"], v_mat, tex=_btex, emissive=emissive + 0.10)
            draw_fn(meshes["spine_disc"], v_mat @ mat4_translate(0.0, 0.046, 0.0), emissive=emissive + 0.06)
            draw_fn(meshes["spine_spike"], v_mat @ mat4_translate(0.0, 0.0, -0.044) @ mat4_rot_x(-1.18), tex=_btex, emissive=emissive + 0.08)
            for _sw_s in (-1.0, 1.0):
                draw_fn(meshes["spine_wing"], v_mat @ mat4_translate(_sw_s * 0.034, 0.0, -0.014) @ mat4_rot_z(-_sw_s * 1.48) @ mat4_rot_x(-0.22), tex=_btex, emissive=emissive + 0.08)
            # Taut crimson gore-sinew strands stretching between pelvis and chest!
            if vi < _n_verts - 1:
                for _ts in (-0.065, 0.065):
                    draw_fn(
                        meshes["blood_drip"],
                        v_mat @ mat4_translate(_ts, 0.05, 0.03) @ mat4_scale(0.85, 1.35, 0.85),
                        emissive=emissive + 0.14,
                    )
        else:
            _btex = meshes.get("bone_tex")
            v_mat = (
                mat4_translate(float(_vp[0]), float(_vp[1]), float(_vp[2]))
                @ _sp_rot_base
                @ mat4_rot_y(pose.torso_twist * 0.72 * fv)
                @ mat4_rot_x(pose.torso_lean * 0.78 * fv)
                @ mat4_rot_z(pose.rag_roll * 0.75 * fv)
            )
            draw_fn(meshes["spine_vert"], v_mat, tex=_btex, emissive=emissive + 0.08 + ha_glow)
            draw_fn(meshes["spine_disc"], v_mat @ mat4_translate(0.0, 0.046, 0.0), emissive=emissive + 0.05)
            draw_fn(meshes["spine_spike"], v_mat @ mat4_translate(0.0, 0.0, -0.044) @ mat4_rot_x(-1.18), tex=_btex, emissive=emissive + 0.06 + ha_glow)
            for _sw_s in (-1.0, 1.0):
                draw_fn(meshes["spine_wing"], v_mat @ mat4_translate(_sw_s * 0.034, 0.0, -0.014) @ mat4_rot_z(-_sw_s * 1.48) @ mat4_rot_x(-0.22), tex=_btex, emissive=emissive + 0.06 + ha_glow)

    # 4. 3 Rows of Anatomical Flattened Bony Ribs + Knobby Rib-Heads curving forward from the spine!
    _btex = meshes.get("bone_tex")
    for ri, (ry, rsc) in enumerate(((0.61, 0.84), (0.55, 0.76), (0.49, 0.64))):
        for side in (-1.0, 1.0):
            rb_m = (
                u_torso
                @ mat4_translate(side * 0.035, ry, -0.06)
                @ mat4_rot_z(-side * 1.38)
                @ mat4_rot_x(0.42 + ri * 0.06)
                @ mat4_scale(rsc, rsc, rsc)
            )
            draw_fn(meshes["rib_head"], rb_m, tex=_btex, emissive=emissive + 0.08 + ha_glow * 0.85)
            draw_fn(meshes["rib_back"], rb_m, tex=_btex, emissive=emissive + 0.09 + ha_glow * 0.85)
            rf_m = (
                rb_m
                @ mat4_translate(0.0, 0.21, 0.0)
                @ mat4_rot_x(0.78)
                @ mat4_rot_z(side * 0.85)
            )
            draw_fn(meshes["rib_front"], rf_m, tex=_btex, emissive=emissive + 0.08 + ha_glow * 0.85)

    # 5. Hanging Torn, Irregular Striated Flesh Tendrils (ragged rim fringe + 5 physics-driven SpringChain whipping shreds!)
    _ftex = meshes.get("flesh_tex")
    sway_inert = -pose.rag_roll * 0.55
    for ti, (ang_f, rad_f, is_long, ph_f, sc_y, tw_y) in enumerate((
        (0.22, 0.20, True,  0.0, 1.18, 0.4), (0.78, 0.21, False, 1.1, 0.88, -0.7), (1.38, 0.21, True,  2.2, 1.05, 1.1),
        (2.05, 0.20, False, 3.3, 1.24, -0.3), (2.78, 0.19, True,  4.1, 0.92, 0.8), (3.48, 0.19, False, 5.0, 1.15, -1.2),
        (4.18, 0.20, True,  0.7, 1.28, 0.5), (4.88, 0.21, False, 1.9, 0.82, -0.6), (5.48, 0.21, True,  2.8, 1.12, 0.9),
        (5.96, 0.20, False, 3.9, 0.96, -0.4),
    )):
        fx = float(np.sin(ang_f)) * rad_f * 1.04
        fz = float(np.cos(ang_f)) * rad_f * 0.88
        sw_z = sway_inert + 0.18 * float(np.sin(t * 5.2 + ph_f))
        sw_x = 0.16 * float(np.cos(t * 4.4 + ph_f)) - pose.torso_lean * 0.35
        fm = u_torso @ mat4_translate(fx, 0.62, fz) @ mat4_rot_y(tw_y) @ mat4_rot_z(sw_z) @ mat4_rot_x(sw_x) @ mat4_scale(1.0, sc_y, 1.0)
        draw_fn(meshes["flesh_strip_long" if is_long else "flesh_strip_short"], fm, tex=_ftex, emissive=emissive + 0.10)

    if actor is not None:
        t_chains = actor.get("tendril_chains")
        if t_chains is None or len(t_chains) != 5:
            t_chains = [SpringChain(num_nodes=4, seg_len=0.115 + (ci % 2) * 0.025, gravity=-11.5, drag=0.84, constraint_iters=3) for ci in range(5)]
            actor["tendril_chains"] = t_chains
        for tci, ang_c in enumerate((0.45, 1.85, 3.15, 4.45, 5.55)):
            ax_c = float(np.sin(ang_c)) * 0.21
            az_c = float(np.cos(ang_c)) * 0.18
            anch_w = (u_torso @ np.array([ax_c, 0.61, az_c, 1.0], dtype=np.float32))[:3]
            t_chains[tci].step(anch_w, 1.0 / 30.0)
            for si_t, sm_t in enumerate(t_chains[tci].segment_matrices(0.125)):
                _t_sc = max(0.45, 1.08 - si_t * 0.20)
                draw_fn(meshes["tendril_seg"], sm_t @ mat4_rot_y(tci * 1.1 + si_t * 0.7) @ mat4_scale(_t_sc, 1.0, _t_sc), tex=_ftex, emissive=emissive + 0.12)

    # Articulated gorilla deltoids / shoulders
    for s_col, sy, sz in ((-1.0, pose.sh_l_y, pose.sh_l_z), (1.0, pose.sh_r_y, pose.sh_r_z)):
        draw_fn(meshes["shoulder_delt"], u_torso @ mat4_translate(s_col * 0.29, 0.79 + sy, sz), emissive=emissive)

    # Articulated 2-bone muscular arms, boxer fists + claws, & springy athletic legs + clawed paws!
    def _ham_curl_draw(mesh, model, emissive=0.0, alpha=1.0, **kw):
        draw_fn(mesh, model, tex=_stex, emissive=emissive, alpha=alpha, fur="ham_curl", **kw)
    draw_limbs(_ham_curl_draw, joints, meshes, emissive=emissive)
    draw_fn(meshes["fist_pad"], joints["hand_r"] @ mat4_translate(0.0, -0.02, 0.06), emissive=emissive)
    for cx_f in (-0.045, 0.0, 0.045):
        draw_fn(meshes["bear_claw"], joints["hand_r"] @ mat4_translate(cx_f, -0.055, 0.105) @ mat4_rot_x(1.35), emissive=emissive + 0.06)
    for k in ("r", "l"):
        _fp_sc = foot_l_pop if k == "l" else 1.0
        _fp_m = joints[f"foot_{k}"] @ mat4_translate(0.0, 0.035, 0.02) @ mat4_scale(_fp_sc, _fp_sc, _fp_sc) @ mat4_rot_x(float(np.pi * 0.5))
        draw_fn(meshes["foot_paw"], _fp_m, emissive=emissive + (ha_glow * 0.6 if k == "l" and foot_l_pop > 1.0 else 0.0))
        for cx_p in (-0.055, 0.0, 0.055):
            draw_fn(meshes["bear_claw"], _fp_m @ mat4_translate(cx_p, 0.22, -0.01) @ mat4_rot_x(0.22), emissive=emissive + 0.06)

    # 5b. RAW UNCOOKED TURKEY MAUL slid right over Ham-Bear's LEFT fist (with Sakurai active-frame pop + hyper-armor/charge glow!)
    _tk_s = 0.80 * tk_pop
    _tk_em = emissive + 0.06 + ha_glow * 0.9 + jab_glint
    tk_m = joints["hand_l"] @ mat4_translate(0.0, 0.06, -0.01) @ mat4_rot_y(float(np.pi)) @ mat4_scale(_tk_s, _tk_s, _tk_s)
    draw_fn(meshes["turkey_body"], tk_m, emissive=_tk_em)
    draw_fn(meshes["turkey_cavity_rim"], tk_m, emissive=_tk_em)
    draw_fn(meshes["turkey_tail"], tk_m @ mat4_translate(0.0, 0.04, -0.14) @ mat4_rot_x(-0.9), emissive=_tk_em)
    # Two distinctive drumsticks jutting outward & backward with ivory bone ends!
    for s_leg in (-1.0, 1.0):
        dm_m = (
            tk_m
            @ mat4_translate(s_leg * 0.145, -0.06, 0.06)
            @ mat4_rot_z(-s_leg * 0.72)
            @ mat4_rot_x(0.88)
        )
        draw_fn(meshes["turkey_drum_meat"], dm_m, emissive=_tk_em)
        db_m = dm_m @ mat4_translate(0.0, 0.23, 0.0)
        draw_fn(meshes["turkey_drum_bone"], db_m, emissive=_tk_em + 0.04)
        draw_fn(meshes["turkey_knuckle"], db_m @ mat4_translate(-0.018, 0.13, 0.0), emissive=_tk_em + 0.04)
        draw_fn(meshes["turkey_knuckle"], db_m @ mat4_translate(0.018, 0.13, 0.0), emissive=_tk_em + 0.04)
        # Tucked little raw poultry wings on upper sides of turkey breast
        wg_m = tk_m @ mat4_translate(s_leg * 0.175, -0.20, -0.02) @ mat4_rot_z(s_leg * 0.25) @ mat4_rot_x(0.35)
        draw_fn(meshes["turkey_wing"], wg_m, emissive=_tk_em)

    # 6. Spindly Articulated 3-Vertebra Cervical Neck matching his exposed spine (prevents head clipping into chest!)
    _nk0 = (u_torso @ np.array([0.0, 0.93, -0.02, 1.0], dtype=np.float32))[:3]
    _nk1 = (h_root @ np.array([0.0, -0.02, 0.0, 1.0], dtype=np.float32))[:3]
    _nk_rot = u_torso.copy()
    _nk_rot[:3, 3] = 0.0
    for ni in range(3):
        fn = (ni + 0.5) / 3.0
        _bow = float(np.sin(fn * np.pi))
        _bow_local = np.array([pose.head_roll * 0.045 * _bow, 0.0, pose.head_pitch * 0.035 * _bow, 0.0], dtype=np.float32)
        _np = _nk0 * (1.0 - fn) + _nk1 * fn + (_nk_rot @ _bow_local)[:3]
        n_mat = (
            mat4_translate(float(_np[0]), float(_np[1]), float(_np[2]))
            @ _nk_rot
            @ mat4_rot_y(pose.head_yaw * fn)
            @ mat4_rot_x(pose.head_pitch * fn)
            @ mat4_rot_z(pose.head_roll * fn)
        )
        draw_fn(meshes["neck_vert"], n_mat, emissive=emissive + 0.06)
        if ni == 0:
            draw_fn(meshes["neck_sinew"], n_mat, emissive=emissive)
        draw_fn(meshes["spine_spike"], n_mat @ mat4_translate(0.0, 0.0, -0.035) @ mat4_rot_x(-1.15) @ mat4_scale(0.8, 0.8, 0.8), emissive=emissive + 0.05)

    # 7. Wind Waker ReDead-tapered bear head with MAULED / EATEN-OFF BLOODY SNOUT CAVITY + Coily Sherpa Hair!
    draw_fn(meshes["head_cranium"], h_root, tex=_stex, emissive=emissive, fur="ham_curl")
    if "coil_tuft" in meshes:
        for ci, (cx, cy, cz, crx, crz, csc) in enumerate((
            (0.0, 0.25, 0.02, 0.15, 0.0, 1.12), (-0.09, 0.24, 0.04, 0.22, 0.48, 0.96),
            (0.09, 0.24, 0.04, 0.22, -0.48, 0.96), (-0.15, 0.16, -0.04, -0.35, 0.92, 0.88),
            (0.15, 0.16, -0.04, -0.35, -0.92, 0.88), (0.0, 0.22, -0.12, -0.85, 0.0, 0.95),
            (-0.14, 0.06, 0.04, 0.20, 1.15, 0.82), (0.14, 0.06, 0.04, 0.20, -1.15, 0.82),
        )):
            cbob = float(np.sin(t * 8.2 + ci * 1.9)) * 0.16
            draw_fn(
                meshes["coil_tuft_hi" if ci % 2 == 0 else "coil_tuft"],
                h_root @ mat4_translate(cx, cy, cz) @ mat4_rot_x(crx + cbob) @ mat4_rot_z(crz) @ mat4_scale(csc, csc, csc),
                emissive=emissive,
            )
    if "wool_bobble" in meshes:
        for bi, (bx, by, bz, bsc) in enumerate((
            (0.0, 0.33, 0.02, 0.98), (-0.14, 0.28, 0.02, 0.86), (0.14, 0.28, 0.02, 0.86),
            (-0.19, 0.15, 0.04, 0.90), (0.19, 0.15, 0.04, 0.90),
            (-0.14, 0.22, -0.14, 0.92), (0.14, 0.22, -0.14, 0.92), (0.0, 0.24, -0.18, 0.96),
        )):
            draw_fn(meshes["wool_bobble" if bi % 2 == 0 else "wool_bobble_mid"], h_root @ mat4_translate(bx, by, bz) @ mat4_rot_y(bi * 1.3) @ mat4_scale(bsc, bsc, bsc), tex=_stex, emissive=emissive, fur="ham_curl")
    # Jagged crimson rim + deep dark-red bloody cavity hole where his snout used to be
    _hole_m = h_root @ mat4_translate(0.0, 0.075, 0.145) @ mat4_rot_x(np.pi * 0.50)
    draw_fn(meshes["snout_gore_rim"], _hole_m, emissive=emissive + 0.08)
    draw_fn(meshes["snout_hole_void"], _hole_m @ mat4_translate(0.0, 0.025, 0.0), emissive=emissive)
    # Shredded pastel-pink snout remnants clinging to the torn wound edges
    for rx_r, ry_r, rz_r, rsc_r in ((-0.105, 0.095, 0.17, 0.85), (0.100, 0.105, 0.165, 0.78), (0.01, 0.145, 0.175, 0.70)):
        draw_fn(meshes["snout_remnant"], h_root @ mat4_translate(rx_r, ry_r, rz_r) @ mat4_scale(rsc_r, rsc_r * 0.75, rsc_r * 0.70), emissive=emissive)
    # Exposed crooked jaw/snout bone shards & teeth inside the mauled bloody hole
    for tx_b, ty_b, tz_b, trz_b in (
        (-0.055, 0.115, 0.20, 0.28), (0.048, 0.112, 0.20, -0.22),
        (-0.038, 0.030, 0.195, -0.18), (0.042, 0.032, 0.195, 0.24),
    ):
        draw_fn(meshes["tooth"], h_root @ mat4_translate(tx_b, ty_b, tz_b) @ mat4_rot_z(trz_b), emissive=emissive + 0.08)
    # Swaying ragged bloody flesh bits dripping from the lower torn jaw rim
    for fi_b, (fx_b, fy_b, fz_b, fph_b) in enumerate((
        (-0.075, 0.025, 0.185, 0.3), (-0.022, 0.005, 0.195, 1.5),
        (0.030, 0.008, 0.195, 2.7), (0.078, 0.028, 0.185, 4.0),
    )):
        _fsw = 0.18 * float(np.sin(t * 6.2 + fph_b)) - pose.head_roll * 0.45
        draw_fn(meshes["face_flesh_bit"], h_root @ mat4_translate(fx_b, fy_b, fz_b) @ mat4_rot_z(_fsw), emissive=emissive + 0.08)

    # Expressive Sakurai × Silent Hill animated eyes, brows & ears!
    _eye_mult = 1.24 if is_hurt else (1.08 if is_aggro else 1.0)
    _px_jit = float(np.sin(t * 48.0)) * (0.014 if is_aggro else 0.005)
    _py_jit = float(np.cos(t * 37.0)) * (0.010 if is_aggro else 0.004)
    _brow_y = 0.295 if is_hurt else (0.246 if is_aggro else 0.265)
    _brow_ang = 0.22 if is_hurt else (-0.46 if is_aggro else -0.22)
    _iris_em = emissive + (0.55 if (is_aggro or is_hyper) else 0.28)
    _se_tex = meshes.get("surreal_eye_tex")
    for s_eye, sc_e, px_off in ((-1.0, 1.06, -0.008), (1.0, 0.92, 0.012)):
        ey_m = h_root @ mat4_translate(s_eye * 0.085, 0.195, 0.185) @ mat4_scale(sc_e * _eye_mult, sc_e * 1.15 * _eye_mult, sc_e)
        draw_fn(meshes["eye_white"], ey_m, tex=_se_tex, emissive=emissive + 0.18)
        draw_fn(meshes["eye_ring"], ey_m @ mat4_translate(px_off + _px_jit * s_eye, -0.005 + _py_jit, 0.048), emissive=_iris_em)
        draw_fn(meshes["eye_dot"], ey_m @ mat4_translate((px_off + _px_jit * s_eye) * 1.2, -0.008 + _py_jit, 0.068), emissive=emissive)
        draw_fn(meshes["eye_glint"], ey_m @ mat4_translate((px_off + _px_jit * s_eye) * 1.1 - 0.016, 0.014 + _py_jit, 0.074), emissive=1.45)
        draw_fn(meshes["brow"], h_root @ mat4_translate(s_eye * 0.095, _brow_y, 0.175) @ mat4_rot_z(s_eye * _brow_ang), emissive=emissive)

    _ear_pitch = 0.15 if is_hurt else (-0.52 if is_aggro else float(np.sin(t * 6.5)) * 0.08)
    _ear_roll_base = 0.24 if is_hurt else (0.64 if is_aggro else 0.42)
    for s_ear in (-1.0, 1.0):
        er_m = h_root @ mat4_translate(s_ear * 0.155, 0.27, -0.01) @ mat4_rot_x(_ear_pitch) @ mat4_rot_z(-s_ear * _ear_roll_base)
        draw_fn(meshes["ear_outer"], er_m, emissive=emissive)
        draw_fn(meshes["ear_inner"], er_m @ mat4_translate(0.0, 0.01, 0.025), emissive=emissive + 0.06)


# ---------------------------------------------------------------------------
# Generic Combat Actor Spec (plugs straight into visuals/combat_actor.py!)
# ---------------------------------------------------------------------------

def pick_ham_bear_move(actor: dict, dist: float, rng) -> str:
    """Focused 4-move Dark Souls Boss AI for Ham-Bear (strictly enabled moves):
      1. TURKEY_HOOK (3-hit roll-catch combo) — close bread-and-butter
      2. TURKEY_JAB (Captain Falcon missile)  — mid-range heavy punish
      3. HAM_DASH -> HAM_BITE                 — fast gap-closer + vicious bite
      4. SLINKY_KICK (2-hit rubber-band)      — surreal mid/long roll-catch catapult
    """
    ctx = actor.get("target_ctx", {})
    closing_vel = float(ctx.get("closing_vel", 0.0))
    mid_kicks = enabled_ham_bear_moves("mid_kick")
    r_pick = float(rng.random())

    # 1. Close Range (< 2.50m): 3-hit Turkey Hook combo, anti-guard HAM_GRAB, and fast HAM_BITE!
    if dist < 2.50:
        if r_pick < 0.52:
            return "TURKEY_HOOK"
        if r_pick < 0.76:
            return "HAM_GRAB"
        return "HAM_BITE"

    # 2. Retreat-Punish (target running away at > 2.40m): mix Dash->Bite, Falcon Turkey Jab, and Slinky Kick!
    if closing_vel < -0.70 and dist > 2.40:
        if r_pick < 0.45:
            return "HAM_DASH"
        if r_pick < 0.75:
            return "TURKEY_JAB"
        return mid_kicks[int(rng.integers(0, len(mid_kicks)))] if mid_kicks else "HAM_DASH"

    # 3. Mid Range (2.50m - 3.45m): Captain Falcon Turkey Jab, Slinky Kick, or advancing Turkey Hook!
    if dist < 3.45:
        if r_pick < 0.42:
            return "TURKEY_JAB"
        if mid_kicks and r_pick < 0.75:
            return mid_kicks[int(rng.integers(0, len(mid_kicks)))]
        return "TURKEY_HOOK"

    # 4. Far Range (>= 3.45m): Burst-Dash->Bite, Slinky catapult, or charging Turkey Jab!
    if r_pick < 0.60:
        return "HAM_DASH"
    if mid_kicks and r_pick < 0.85:
        return mid_kicks[int(rng.integers(0, len(mid_kicks)))]
    return "TURKEY_JAB"


from combat_actor import ActorSpec
from fur_fx import displace_sherpa_bumps, make_corkscrew_coil_mesh, make_wool_bobble_cluster_mesh  # noqa: E402

HAM_BEAR_SPEC = ActorSpec(
    name="ham_bear",
    rig=HAM_BEAR_RIG,
    moves=HAM_BEAR_MOVES,
    eval_pose=eval_ham_bear_pose,
    draw_actor=draw_ham_bear,
    pick_move=pick_ham_bear_move,
    walk_state="HAM_WALK",
    flinch_state="FLINCH",
    hit_capsules={
        "head":   ("torso",   "head",   0.34),  # Bloody jaw/skull bite!
        "foot_l": ("knee_l",  "foot_l", 0.24),  # High kicks & Slinky Kick!
        "hand_l": ("elbow_l", "hand_l", 0.28),  # Giant raw turkey maul!
        "hand_r": ("elbow_r", "hand_r", 0.18),  # Boxer right fist!
        "grab_r": ("torso",   "hand_r", 0.36),  # Wide anti-guard snatch reach!
    },
    body_capsule_radius=0.38,
    shadow_radius=1.45,
    max_hp=160,
    max_poise=75.0,
    is_boss=False,
    display_name="HAM-BEAR",
)

