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
    height_scale=1.70,
    root_scale=1.04,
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
    "WHIP_CRACK": {
        "enabled": True, "dur": 1.32, "demo_dur": 1.65, "track_end": 0.34, "track_speed": 5.2,
        "active": (0.34, 0.56), "threat_range": 4.35, "is_heavy": False, "dmg": 12,
        "category": "whip_mid",
        "chains": (
            {"at_u": 0.62, "max_dist": 4.50, "prob": 0.52, "next": "IVY_SHATTER_SWEEP"},
        ),
    },
    "IVY_SHATTER_SWEEP": {
        "enabled": True, "dur": 1.68, "demo_dur": 2.05, "track_end": 0.38, "track_speed": 5.6,
        "active": (0.38, 0.66), "threat_range": 4.55, "is_heavy": True, "dmg": 17,
        "category": "whip_sweep",
        "chains": (
            {"at_u": 0.70, "max_dist": 4.40, "prob": 0.45, "next": "BELMONT_SLAM"},
        ),
    },
    "BELMONT_SLAM": {
        "enabled": True, "dur": 1.72, "demo_dur": 2.10, "track_end": 0.42, "track_speed": 5.0,
        "active": (0.42, 0.62), "threat_range": 4.65, "is_heavy": True, "dmg": 20, "hyper_armor": True,
        "category": "whip_heavy",
        "dust_events": (
            {"u0": 0.46, "u1": 0.58, "socket": "hand_r", "count": 4, "spread": 0.32, "vx": 2.4, "vy": (0.7, 1.8), "life": 0.52, "shake": 0.22},
        ),
    },
    "FLINCH": {
        "enabled": True, "dur": 0.56, "demo_dur": 0.70, "track_end": 0.0,
        "active": None, "threat_range": 0.0, "is_heavy": False, "dmg": 0,
        "category": "hitreact",
    },
}

CANDLE_SACK_MOVES = {
    "PALM_FLICK": {
        "enabled": True, "dur": 0.70, "demo_dur": 1.00, "track_end": 0.24, "track_speed": 7.5,
        "active": (0.24, 0.44), "threat_range": 3.35, "is_heavy": False, "dmg": 9,
        "category": "fast_stick",
        "chains": (
            {"at_u": 0.54, "max_dist": 3.40, "prob": 0.45, "next": "PALM_FLICK"},
            {"at_u": 0.56, "max_dist": 3.70, "prob": 0.68, "next": "SACK_SLAM"},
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
            {"at_u": 0.70, "max_dist": 3.40, "prob": 0.55, "next": "PALM_FLICK"},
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
    pewter_hi   = (0.76, 0.78, 0.82)  # Burnished tarnished silver highlight
    pewter_mid  = (0.56, 0.58, 0.63)  # Cast pewter robe body
    pewter_dark = (0.34, 0.35, 0.40)  # Deep oxidized crevices & beard shadows
    pewter_fur  = (0.64, 0.65, 0.68)  # Textured pewter coat trim
    candle_red  = (0.78, 0.10, 0.18)  # Crimson red taper candle!
    wick_white  = (0.94, 0.92, 0.86)  # Unlit white wick
    flame_core  = (1.00, 0.94, 0.58)  # Hot flickering candle flame core
    flame_outer = (1.00, 0.42, 0.12)  # Outer ember flame aura
    bell_gold   = (0.92, 0.76, 0.34)  # Reindeer's little bell
    whip_metal  = (0.82, 0.84, 0.88)  # Ivy-style segmented silver whip blades!
    whip_rope   = (0.48, 0.46, 0.50)  # Braided pewter/rope whip core
    stick_wood  = (0.52, 0.48, 0.44)  # Pewter-bark surreal vertical stick
    teddy_col   = (0.68, 0.64, 0.62)  # Creepy pewter teddy bear peeking from sack!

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

    # 2. Gaunt bearded Father Christmas head + cylindrical candle-holder cap + RED TAPER CANDLE!
    head = upload_mesh(make_lathe([
        (0.065, -0.04), (0.108, 0.02), (0.115, 0.11), (0.105, 0.19), (0.085, 0.24),
    ], segs=10, color=pewter_hi, rx_scale=0.94, rz_scale=1.02))
    beard = upload_mesh(make_lathe([
        (0.015, -0.32), (0.052, -0.20), (0.092, -0.06), (0.105, 0.04), (0.060, 0.06),
    ], segs=8, color=pewter_dark, rx_scale=1.08, rz_scale=0.68))
    cap_socket = upload_mesh(make_lathe([
        (0.115, 0.18), (0.122, 0.24), (0.110, 0.36), (0.102, 0.44), (0.075, 0.45),
    ], segs=10, color=pewter_mid))
    eye_glow = upload_mesh(make_octa_puff(0.018, (1.0, 0.52, 0.18)))

    # Crimson red taper candle jutting straight from his crown + wick + flickering frenzy flame!
    candle_body = upload_mesh(make_lathe([
        (0.046, 0.43), (0.044, 0.65), (0.040, 0.88), (0.032, 0.98), (0.010, 1.03),
    ], segs=8, color=candle_red))
    candle_wick = upload_mesh(make_lathe([(0.006, 1.02), (0.004, 1.11)], segs=5, color=wick_white))
    flame_in = upload_mesh(make_lathe([
        (0.006, 1.06), (0.032, 1.13), (0.022, 1.24), (0.004, 1.34),
    ], segs=6, color=flame_core))
    flame_out = upload_mesh(make_lathe([
        (0.010, 1.04), (0.052, 1.14), (0.036, 1.28), (0.006, 1.42),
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

    # 4. Whip-Twin Props: Wicker Backpack + Segmented Ivy/Belmont Whip + Silver Reindeer Familiar!
    backpack = upload_mesh(make_lathe([
        (0.085, 0.56), (0.115, 0.64), (0.118, 0.88), (0.105, 0.98), (0.065, 1.00),
    ], segs=8, color=pewter_dark, rx_scale=1.18, rz_scale=0.68))
    whip_handle = upload_mesh(make_lathe([(0.024, -0.12), (0.030, 0.04), (0.022, 0.18)], segs=7, color=pewter_dark))
    # Continuous tapered whip segments oriented along -Y (0 -> -1.0) for seamless make_limb_mat() chaining!
    whip_cord_thick = upload_mesh(make_lathe([(0.024, 0.0), (0.020, -0.5), (0.017, -1.0)], segs=7, color=whip_rope))
    whip_cord_mid   = upload_mesh(make_lathe([(0.018, 0.0), (0.015, -0.5), (0.012, -1.0)], segs=7, color=whip_metal))
    whip_cord_thin  = upload_mesh(make_lathe([(0.013, 0.0), (0.009, -0.5), (0.004, -1.0)], segs=6, color=(0.94, 0.96, 1.00)))
    whip_shard      = upload_mesh(make_octa_puff(0.032, (0.92, 0.94, 0.98)))
    whip_seg_link   = upload_mesh(make_lathe([(0.015, 0.0), (0.015, 0.22)], segs=6, color=whip_rope))

    # Spindly Silver Reindeer Familiar wearing a little golden bell!
    deer_body = upload_mesh(make_lathe([
        (0.045, -0.16), (0.082, -0.06), (0.085, 0.08), (0.062, 0.18), (0.020, 0.22),
    ], segs=8, color=pewter_hi, rx_scale=0.82, rz_scale=1.0))
    deer_neck = upload_mesh(make_lathe([(0.038, 0.0), (0.030, 0.18), (0.028, 0.28)], segs=7, color=pewter_hi))
    deer_head = upload_mesh(make_lathe([(0.025, -0.06), (0.052, 0.0), (0.038, 0.10), (0.016, 0.16)], segs=7, color=pewter_hi))
    deer_leg = upload_mesh(make_lathe([(0.020, 0.0), (0.014, -0.30), (0.018, -0.52)], segs=6, color=pewter_mid))
    deer_antler = upload_mesh(make_lathe([(0.008, 0.0), (0.006, 0.12), (0.003, 0.20)], segs=5, color=pewter_dark))
    deer_bell = upload_mesh(make_lathe([(0.028, -0.035), (0.022, 0.0), (0.010, 0.028)], segs=7, color=bell_gold))

    # 5. Sack-Twin Props: Surreal Basketball-Cupped Vertical Stick + Heavy Present Sack w/ Teddy Bear!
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
    ], segs=8, color=teddy_col))
    teddy_ear = upload_mesh(make_octa_puff(0.030, pewter_dark))
    teddy_snout = upload_mesh(make_octa_puff(0.028, pewter_hi))

    return {
        "robe_lower": robe_lower, "robe_hem": robe_hem, "torso_upper": torso_upper,
        "coat_trim": coat_trim, "belt": belt, "buckle": buckle,
        "head": head, "beard": beard, "cap_socket": cap_socket, "eye_glow": eye_glow,
        "candle_body": candle_body, "candle_wick": candle_wick,
        "flame_in": flame_in, "flame_out": flame_out,
        "upper_arm": upper_arm, "elbow": elbow, "forearm": forearm, "hand": hand,
        "thigh": thigh, "knee": knee, "shin": shin,
        "backpack": backpack, "whip_handle": whip_handle,
        "whip_cord_thick": whip_cord_thick, "whip_cord_mid": whip_cord_mid,
        "whip_cord_thin": whip_cord_thin, "whip_shard": whip_shard, "whip_seg_link": whip_seg_link,
        "deer_body": deer_body, "deer_neck": deer_neck, "deer_head": deer_head,
        "deer_leg": deer_leg, "deer_antler": deer_antler, "deer_bell": deer_bell,
        "palm_stick": palm_stick, "stick_knob": stick_knob,
        "present_sack": present_sack, "gift_box": gift_box,
        "teddy_head": teddy_head, "teddy_ear": teddy_ear, "teddy_snout": teddy_snout,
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

    draw_fn(meshes["robe_lower"], p_root, emissive=em_b)
    draw_fn(meshes["robe_hem"], p_root, emissive=em_b)
    draw_fn(meshes["torso_upper"], u_torso, emissive=em_b)
    draw_fn(meshes["coat_trim"], u_torso @ mat4_translate(0.0, 0.25, 0.14), emissive=em_b)
    draw_fn(meshes["belt"], p_root, emissive=em_b)
    draw_fn(meshes["buckle"], p_root @ mat4_translate(0.0, 0.49, 0.145), emissive=em_b + 0.08)

    # Spindly Slenderman arms (legs mostly hidden inside long pewter robe column)
    draw_limbs(draw_fn, joints, meshes, emissive=em_b)

    # Gaunt bearded Father Christmas head + cylindrical cap socket + RED TAPER CANDLE!
    draw_fn(meshes["head"], h_root, emissive=em_b)
    draw_fn(meshes["beard"], h_root @ mat4_translate(0.0, 0.02, 0.095), emissive=em_b)
    draw_fn(meshes["cap_socket"], h_root, emissive=em_b)
    draw_fn(meshes["candle_body"], h_root, emissive=emissive + (0.28 if frenzied else 0.05))
    draw_fn(meshes["candle_wick"], h_root, emissive=emissive + (0.65 if frenzied else 0.05))

    if frenzied:
        # FRENZY IGNITION: flickering hot candle flame + glowing ember eyes!
        fl_sy = 0.92 + 0.24 * float(np.sin(t * 38.0))
        fl_sx = 0.90 + 0.16 * float(np.cos(t * 31.0))
        fl_m = h_root @ mat4_translate(0.0, 1.05, 0.0) @ mat4_scale(fl_sx, fl_sy, fl_sx) @ mat4_translate(0.0, -1.05, 0.0)
        draw_fn(meshes["flame_out"], fl_m, emissive=1.15, alpha=0.82)
        draw_fn(meshes["flame_in"], fl_m, emissive=1.55)
        for sx_e in (-0.042, 0.042):
            draw_fn(meshes["eye_glow"], h_root @ mat4_translate(sx_e, 0.125, 0.105), emissive=1.35)


def draw_candle_whip(draw_fn, joints: dict, meshes: dict, pose: Pose, emissive: float = 0.0, t: float = 0.0, actor: dict = None) -> None:
    """Draws the Whip + Wicker Backpack + Silver Reindeer Familiar Candle-Wraith."""
    frenzied = _update_frenzy(actor)
    _draw_candle_body(draw_fn, joints, meshes, emissive, t, frenzied)

    u_torso = joints["torso"]
    p_root = joints["pelvis"]
    st = actor.get("state", "CREEP_WALK") if actor is not None else "CREEP_WALK"
    u_st = float(actor.get("u", 0.0)) if actor is not None else 0.0

    # Woven wicker backpack on his back (matches right reference candle holder!)
    draw_fn(meshes["backpack"], u_torso @ mat4_translate(0.0, 0.0, -0.145), emissive=emissive)

    # Authentic Connected Tapered Whip with Traveling-Loop Snap Physics + Tip Shards on Crack!
    hr = joints["hand_r"]
    draw_fn(meshes["whip_handle"], hr, emissive=emissive)

    is_whipping = st in ("WHIP_CRACK", "IVY_SHATTER_SWEEP", "BELMONT_SLAM")
    if is_whipping:
        n_segs = 14
        base_w = hr[:3, 3]
        fwd_w = p_root[:3, 2]
        right_w = p_root[:3, 0]
        up_w = np.array([0.0, 1.0, 0.0], dtype=np.float32)

        # Attack crack timing (u_crack = exact frame the traveling loop hits the tip and snaps taut!)
        if st == "WHIP_CRACK":
            u_start, u_crack, u_retract = 0.24, 0.42, 0.78
            max_len = 3.85
        elif st == "IVY_SHATTER_SWEEP":
            u_start, u_crack, u_retract = 0.28, 0.50, 0.84
            max_len = 4.05
        else:  # BELMONT_SLAM
            u_start, u_crack, u_retract = 0.34, 0.52, 0.84
            max_len = 4.25

        # Traveling wave progress (0 = coiled/lagging behind hand, 1 = snapped 100% taut!)
        if u_st < u_start:
            # Back-loop windup: whip trails gracefully behind his drawing-back hand
            w_prog = 0.0
            cur_len = 1.65 + 0.65 * (u_st / max(0.01, u_start))
        elif u_st <= u_crack:
            # Accelerating traveling wave racing from handle -> tip!
            w_prog = ((u_st - u_start) / max(0.01, u_crack - u_start)) ** 1.45
            cur_len = 2.30 + (max_len - 2.30) * w_prog
        elif u_st <= u_retract:
            # Snapped taut + damped elastic recoil ripple!
            w_prog = 1.0 + (u_st - u_crack) / max(0.01, u_retract - u_crack)
            cur_len = max_len * (1.0 - 0.14 * (w_prog - 1.0))
        else:
            # Coiling smoothly back into his hand
            ret_u = (u_st - u_retract) / max(0.01, 1.0 - u_retract)
            w_prog = 2.0 + ret_u
            cur_len = max_len * 0.86 * (1.0 - ret_u) + 0.35 * ret_u

        pts = [base_w]
        for si in range(1, n_segs + 1):
            f = si / float(n_segs)
            if u_st < u_start:
                # Trailing curved S-loop behind his hand during draw-back
                back_d = -f * cur_len * 0.78
                side_d = float(np.sin(f * np.pi)) * 0.55 + f * 0.35
                up_d = (0.85 * f if st == "BELMONT_SLAM" else -0.35 * f) + float(np.sin(f * np.pi)) * 0.25
                pt = base_w + fwd_w * back_d + right_w * side_d + up_w * up_d
            elif w_prog <= 1.0:
                # Traveling crack loop racing along the cord: taut behind w_prog, curling loop ahead of w_prog!
                dist_from_wave = f - w_prog
                loop_env = float(np.exp(-((dist_from_wave / 0.22) ** 2))) * (1.0 - 0.82 * w_prog)
                if st == "IVY_SHATTER_SWEEP":
                    ang_s = heval(u_st, [(u_start, -1.15, 0.0), (u_crack, 0.85, 0.0)]) - max(0.0, dist_from_wave) * 1.45
                    d_vec = fwd_w * float(np.cos(ang_s)) + right_w * float(np.sin(ang_s))
                    y_off = float(np.sin(f * np.pi)) * 0.38 * (1.0 - 0.65 * w_prog) - 0.12 * f
                    pt = base_w + d_vec * (f * cur_len) + right_w * (loop_env * 0.48) + up_w * y_off
                elif st == "BELMONT_SLAM":
                    # Overhead arch slamming down to the ground!
                    pitch_s = heval(w_prog, [(0.0, 1.15, 0.0), (0.75, 0.35, -2.2), (1.0, -0.32, 0.0)])
                    lag_y = max(0.0, dist_from_wave) * 1.65
                    pt = base_w + fwd_w * (f * cur_len * float(np.cos(pitch_s))) + up_w * (f * cur_len * float(np.sin(pitch_s)) + lag_y + loop_env * 0.55)
                else:
                    # WHIP_CRACK: tight horizontal traveling S-loop -> snaps dead-straight!
                    s_curl = float(np.sin(dist_from_wave * 6.5)) * loop_env * 0.62
                    back_curl = -max(0.0, dist_from_wave) * (1.0 - w_prog) * 1.15
                    pt = base_w + fwd_w * (f * cur_len + back_curl) + right_w * s_curl + up_w * (loop_env * 0.28 - 0.08 * f)
            else:
                # Post-crack damped elastic whip ripple!
                post_t = w_prog - 1.0
                ripple = float(np.exp(-3.8 * post_t)) * float(np.sin(f * 8.5 - post_t * 22.0)) * 0.18 * f
                if st == "IVY_SHATTER_SWEEP":
                    ang_e = 0.85 - post_t * 0.45
                    d_vec = fwd_w * float(np.cos(ang_e)) + right_w * float(np.sin(ang_e))
                    pt = base_w + d_vec * (f * cur_len) + up_w * (ripple - 0.18 * f)
                elif st == "BELMONT_SLAM":
                    pt = base_w + fwd_w * (f * cur_len * 0.95) + up_w * (-0.30 * f + ripple)
                else:
                    pt = base_w + fwd_w * (f * cur_len) + right_w * ripple + up_w * (-0.12 * f + ripple * 0.5)
            pt = np.array([float(pt[0]), max(0.08, float(pt[1])), float(pt[2])], dtype=np.float32)
            pts.append(pt)

        # Render seamlessly joined tapered whip segments along the exact 3D curve!
        crack_flash = 0.85 if (u_crack - 0.03 <= u_st <= u_crack + 0.06) else 0.0
        for si in range(n_segs):
            seg_m = make_limb_mat(pts[si], pts[si + 1], 1.0)
            if si < 4:
                mesh_k, seg_em = "whip_cord_thick", emissive + (0.18 if frenzied else 0.04)
            elif si < 10:
                mesh_k, seg_em = "whip_cord_mid", emissive + (0.28 if frenzied else 0.10) + crack_flash * 0.35
            else:
                mesh_k, seg_em = "whip_cord_thin", emissive + (0.45 if frenzied else 0.18) + crack_flash
            draw_fn(meshes[mesh_k], seg_m, emissive=seg_em)

        # Pewter shards breaking off from the whip tip right at the sonic crack!
        if u_crack <= u_st <= u_crack + 0.18:
            sh_u = (u_st - u_crack) / 0.18
            tip_w = pts[-1]
            sh_sc = max(0.15, 1.0 - sh_u * 0.85)
            for shi, (svx, svy, svz) in enumerate((
                (0.75, 0.55, 0.45), (-0.65, 0.42, 0.60), (0.35, -0.25, 0.85),
                (-0.45, 0.72, -0.35), (0.55, 0.18, -0.55),
            )):
                sp = tip_w + np.array([svx * sh_u * 0.95, svy * sh_u * 0.85 - 0.65 * sh_u * sh_u, svz * sh_u * 0.95], dtype=np.float32)
                sm = mat4_translate(float(sp[0]), max(0.08, float(sp[1])), float(sp[2])) @ mat4_rot_x(t * 14.0 + shi) @ mat4_rot_z(t * 11.0) @ mat4_scale(sh_sc, sh_sc, sh_sc)
                draw_fn(meshes["whip_shard"], sm, emissive=emissive + 0.85 * (1.0 - sh_u))
    else:
        # Coiled pewter rope/wreath loop hanging cleanly from his right hand (matches reference photo!)
        for ci in range(8):
            ca = (ci / 8.0) * 2.0 * np.pi
            cm = hr @ mat4_translate(0.02, -0.22 + float(np.cos(ca)) * 0.18, float(np.sin(ca)) * 0.12) @ mat4_rot_x(ca)
            draw_fn(meshes["whip_seg_link"], cm, emissive=emissive)

    # Spindly Silver Reindeer Familiar wearing a little golden bell beside his left hip!
    # Trots gently beside him; darts forward eagerly when Frenzied or during BELMONT_SLAM!
    deer_dart = (heval(u_st, [(0.0, 0.0, 0.0), (0.45, 0.85, 0.0), (0.75, 0.45, 0.0), (1.0, 0.0, 0.0)]) if st == "BELMONT_SLAM" else (0.32 * abs(float(np.sin(t * 4.5))) if frenzied else 0.0))
    d_bob = abs(float(np.sin(t * (9.0 if frenzied else 4.8)))) * 0.045
    d_m = p_root @ mat4_translate(-0.28, -0.32 + d_bob, 0.10 + deer_dart)
    draw_fn(meshes["deer_body"], d_m @ mat4_rot_x(float(np.pi * 0.5)), emissive=emissive + (0.12 if frenzied else 0.0))
    dn_m = d_m @ mat4_translate(0.0, 0.06, 0.16) @ mat4_rot_x(0.28)
    draw_fn(meshes["deer_neck"], dn_m, emissive=emissive)
    dh_m = dn_m @ mat4_translate(0.0, 0.27, 0.02) @ mat4_rot_x(float(np.pi * 0.42))
    draw_fn(meshes["deer_head"], dh_m, emissive=emissive)
    for sa in (-1.0, 1.0):
        draw_fn(meshes["deer_antler"], dn_m @ mat4_translate(sa * 0.03, 0.30, -0.02) @ mat4_rot_z(-sa * 0.45) @ mat4_rot_x(-0.25), emissive=emissive)
    # Little golden bell swaying under the reindeer's chin!
    bell_sw = float(np.sin(t * (18.0 if frenzied else 7.0))) * 0.35
    draw_fn(meshes["deer_bell"], dn_m @ mat4_translate(0.0, 0.16, 0.06) @ mat4_rot_z(bell_sw), emissive=emissive + (0.55 if frenzied else 0.25))
    # 4 spindly reindeer legs trotting
    for lx_d, lz_d, lph in ((-0.042, 0.12, 0.0), (0.042, 0.12, 3.14), (-0.042, -0.12, 3.14), (0.042, -0.12, 0.0)):
        l_ang_d = float(np.sin(t * (11.0 if frenzied else 5.5) + lph)) * 0.32
        draw_fn(meshes["deer_leg"], d_m @ mat4_translate(lx_d, 0.0, lz_d) @ mat4_rot_x(l_ang_d), emissive=emissive)


def draw_candle_sack(draw_fn, joints: dict, meshes: dict, pose: Pose, emissive: float = 0.0, t: float = 0.0, actor: dict = None) -> None:
    """Draws the Basketball-Cupped Stick & Heavy Teddy-Bear Present-Sack Candle-Wraith."""
    frenzied = _update_frenzy(actor)
    _draw_candle_body(draw_fn, joints, meshes, emissive, t, frenzied)

    st = actor.get("state", "CREEP_WALK") if actor is not None else "CREEP_WALK"
    u_st = float(actor.get("u", 0.0)) if actor is not None else 0.0

    # 1. FAST HAND: Tall vertical stick cupped weirdly from the VERY BOTTOM on his open right palm!
    # During PALM_FLICK, snaps dead-horizontal forward (+pi/2) pushed purely from the bottom palm!
    hr = joints["hand_r"]
    _stick_pop = 1.24 if (st == "PALM_FLICK" and 0.24 <= u_st <= 0.44) else 1.0
    if st == "PALM_FLICK":
        _p_ang = heval(u_st, [(0.00, 0.0, 0.0), (0.20, 0.35, 0.0), (0.28, 1.52, 0.0), (0.46, 1.52, 0.0), (1.00, 0.0, 0.0)])
        # Build stick starting right at his cupped palm base (0, -0.04, 0.02)
        st_m = hr @ mat4_translate(0.0, -0.04, 0.03) @ mat4_rot_x(_p_ang) @ mat4_scale(_stick_pop, 1.0, _stick_pop)
    else:
        # Surreal vertical balance straight UP from his cupped open bottom palm!
        _p_rot = joints["pelvis"][:3, :3]
        _h_pos = hr[:3, 3]
        st_m = np.eye(4, dtype=np.float32)
        st_m[:3, :3] = _p_rot
        st_m[:3, 3] = _h_pos + np.array([0.0, -0.02, 0.0], dtype=np.float32)
    draw_fn(meshes["stick_knob"], st_m, emissive=emissive + 0.06)
    draw_fn(meshes["palm_stick"], st_m, emissive=emissive + (0.28 if _stick_pop > 1.0 else 0.04))

    # 2. SLOW HAND: Heavy bulging sack of presents with creepy pewter teddy bear peeking out!
    hl = joints["hand_l"]
    _bag_pop = 1.28 if (st in ("SACK_SLAM", "SACK_SWEEP") and 0.44 <= u_st <= 0.66) else 1.0
    bag_m = hl @ mat4_translate(0.0, -0.02, 0.04) @ mat4_scale(_bag_pop, _bag_pop, _bag_pop)
    draw_fn(meshes["present_sack"], bag_m, emissive=emissive + (0.18 if _bag_pop > 1.0 else 0.0))
    draw_fn(meshes["gift_box"], bag_m @ mat4_translate(-0.12, -0.22, 0.14) @ mat4_rot_z(0.28), emissive=emissive + 0.05)
    # Creepy pewter teddy bear peeking & bouncing out of the top of the present sack!
    _td_bounce = 0.08 * abs(float(np.sin(t * 14.0))) if st in ("SACK_SLAM", "SACK_SWEEP") else 0.02 * float(np.sin(t * 3.5))
    td_m = bag_m @ mat4_translate(0.10, -0.06 + _td_bounce, 0.14) @ mat4_rot_z(-0.24) @ mat4_rot_x(0.18)
    draw_fn(meshes["teddy_head"], td_m, emissive=emissive + 0.06)
    draw_fn(meshes["teddy_snout"], td_m @ mat4_translate(0.0, 0.01, 0.082), emissive=emissive + 0.06)
    for se in (-0.062, 0.062):
        draw_fn(meshes["teddy_ear"], td_m @ mat4_translate(se, 0.088, 0.0), emissive=emissive + 0.04)


# ---------------------------------------------------------------------------
# AI Move Selectors (Calm Creeping -> Frenzied Ignition Escalation!)
# ---------------------------------------------------------------------------

def pick_candle_whip_move(actor: dict, dist: float, rng) -> str:
    frenzied = _update_frenzy(actor, 0.0)
    r = float(rng.random())
    if frenzied:
        # Frenzied candle-lit AI: favors wide Ivy shatter sweeps and heavy Belmont slams!
        if dist < 3.60:
            return "IVY_SHATTER_SWEEP" if r < 0.55 else "BELMONT_SLAM"
        return "BELMONT_SLAM" if r < 0.52 else ("IVY_SHATTER_SWEEP" if r < 0.84 else "WHIP_CRACK")
    # Calm unlit creeping phase: measured Belmont cracks and occasional Ivy sweeps
    if dist < 3.40:
        return "WHIP_CRACK" if r < 0.65 else "IVY_SHATTER_SWEEP"
    if dist < 4.50:
        return "WHIP_CRACK" if r < 0.50 else ("IVY_SHATTER_SWEEP" if r < 0.80 else "BELMONT_SLAM")
    return "BELMONT_SLAM" if r < 0.60 else "WHIP_CRACK"


def pick_candle_sack_move(actor: dict, dist: float, rng) -> str:
    frenzied = _update_frenzy(actor, 0.0)
    r = float(rng.random())
    if frenzied:
        # Frenzied Sister Friede / Pontiff Sulyvahn mixup: relentless fast flick -> heavy sack slam!
        if dist < 2.80:
            return "PALM_FLICK" if r < 0.52 else "SACK_SLAM"
        return "SACK_SLAM" if r < 0.48 else ("SACK_SWEEP" if r < 0.80 else "PALM_FLICK")
    # Calm unlit creeping phase: fast palmed-stick pokes setting up slow crushing bag slams
    if dist < 2.75:
        return "PALM_FLICK" if r < 0.62 else "SACK_SWEEP"
    if dist < 3.65:
        return "PALM_FLICK" if r < 0.45 else ("SACK_SLAM" if r < 0.78 else "SACK_SWEEP")
    return "SACK_SLAM" if r < 0.55 else "SACK_SWEEP"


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
        # Sweeping extended whip capsule projecting forward from right hand!
        "whip": ("hand_r", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.65, 3.85), 0.32),
    },
    body_capsule_radius=0.26,
    shadow_radius=0.95,
    max_hp=135,
    max_poise=48.0,
    is_boss=False,
    display_name="CANDLE-WRAITH (WHIP)",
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
        "stick": ("hand_r", (0.0, 0.0, 0.0), "pelvis", (0.0, 0.65, 2.55), 0.24),
        "sack":  ("elbow_l", (0.0, 0.0, 0.0), "hand_l", (0.0, -0.58, 0.10), 0.36),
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
