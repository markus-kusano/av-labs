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
    shoulder_x=0.36,
    shoulder_y=0.77,
    upper_arm_len=0.34,
    forearm_len=0.33,
    ik_l1=0.35,
    ik_l2=0.34,
    hip_x=0.185,
    hip_y=0.04,
    thigh_len=0.33,
    shin_len=0.34,
    waist_y=0.44,
    neck_y=0.96,
    height_scale=1.22,
    hand_offset_y=-0.31,
    hand_offset_z=0.04,
    grip_offset_y=-0.30,
    grip_offset_z=0.04,
    weapon_base_pitch=0.0,
    belly_pos=(0.0, 0.36, 0.36),
    back_pos=(0.0, 0.72, -0.26),
)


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
# Procedural Low-Poly N64 Meshes (Fatter Eggplant Pastel Gray & Rosy Pink Bear)
# ---------------------------------------------------------------------------

def build_ham_bear_meshes(upload_mesh, make_lathe, make_box, make_octa_puff) -> dict:
    """Builds all GPU meshes for Ham-Bear using shadow_forest's mesh primitives."""
    fur_light = (0.78, 0.76, 0.82)    # Pastel light gray with subtle lilac-pink warmth
    fur_mid   = (0.66, 0.63, 0.70)    # Muscular shadow gray
    fur_dark  = (0.50, 0.47, 0.55)    # Deep cool gray paws/joints
    pink_soft = (0.96, 0.68, 0.78)    # Cute rosy-pink eggplant belly / inner ears / snout blush
    pink_snout = (0.90, 0.76, 0.80)   # Pastel gray-pink Banjo-Kazooie muzzle
    nose_blk  = (0.07, 0.06, 0.09)    # Shiny N64 black nose
    eye_wht   = (0.98, 0.96, 0.98)    # Big googly white sclera
    eye_iris  = (0.96, 0.30, 0.56)    # Slightly demented spooky pink-red iris ring
    eye_pupil = (0.05, 0.03, 0.07)    # Dilated dark pupil
    tongue_c  = (0.94, 0.36, 0.52)    # Cheeky pink tongue

    # Fatter EGGPLANT-SHAPED body: narrower rounded muscular upper chest flaring into a BIG heavy bulbous bottom!
    torso_upper = upload_mesh(make_lathe([
        (0.39, 0.40), (0.37, 0.58), (0.31, 0.76), (0.24, 0.90), (0.13, 0.98)
    ], segs=10, color=fur_light, rx_scale=1.08, rz_scale=1.02))
    torso_lower = upload_mesh(make_lathe([
        (0.24, 0.00), (0.38, 0.14), (0.43, 0.28), (0.40, 0.45)
    ], segs=10, color=fur_mid, rx_scale=1.08, rz_scale=1.08))
    belly_patch = upload_mesh(make_octa_puff(0.30, pink_soft))
    chest_trap_l = upload_mesh(make_octa_puff(0.15, fur_light))
    chest_trap_r = upload_mesh(make_octa_puff(0.15, fur_light))
    tail_puff = upload_mesh(make_octa_puff(0.115, fur_light))

    # Muscular gorilla shoulders (deltoids), thick biceps, strong forearms, chunky boxer fists!
    shoulder_delt = upload_mesh(make_octa_puff(0.125, fur_light))
    upper_arm = upload_mesh(make_lathe([
        (0.102, 0.0), (0.115, -0.15), (0.085, -0.34)
    ], segs=7, color=fur_light))
    elbow = upload_mesh(make_octa_puff(0.080, fur_mid))
    forearm = upload_mesh(make_lathe([
        (0.095, 0.0), (0.112, -0.16), (0.086, -0.33)
    ], segs=7, color=fur_mid))
    fist = upload_mesh(make_octa_puff(0.132, fur_dark))
    fist_pad = upload_mesh(make_octa_puff(0.078, pink_soft))

    # Short, springy, athletic legs + chunky bear feet supporting the eggplant frame
    thigh = upload_mesh(make_lathe([
        (0.120, 0.0), (0.112, -0.16), (0.086, -0.34)
    ], segs=7, color=fur_mid))
    knee = upload_mesh(make_octa_puff(0.082, fur_light))
    shin = upload_mesh(make_lathe([
        (0.092, 0.0), (0.096, -0.22), (0.084, -0.35)
    ], segs=7, color=fur_dark))
    foot_paw = upload_mesh(make_box(0.17, 0.09, 0.26, fur_dark))

    # Banjo-Kazooie polar bear inspired head: tapered snout, big googly eyes, tiny triangular ears, spooky grin!
    head_cranium = upload_mesh(make_lathe([
        (0.15, -0.04), (0.21, 0.08), (0.20, 0.22), (0.13, 0.31), (0.01, 0.34)
    ], segs=9, color=fur_light, rx_scale=1.08, rz_scale=1.02))
    snout = upload_mesh(make_lathe([
        (0.13, 0.0), (0.115, 0.12), (0.080, 0.24), (0.035, 0.30)
    ], segs=7, color=pink_snout, rx_scale=1.15, rz_scale=0.92))
    nose = upload_mesh(make_octa_puff(0.068, nose_blk))
    mouth_dark = upload_mesh(make_box(0.15, 0.062, 0.08, (0.12, 0.05, 0.09)))
    tongue = upload_mesh(make_octa_puff(0.052, tongue_c))
    tooth = upload_mesh(make_box(0.026, 0.036, 0.02, (0.98, 0.96, 0.95)))
    eye_white = upload_mesh(make_octa_puff(0.068, eye_wht))
    eye_ring = upload_mesh(make_octa_puff(0.040, eye_iris))
    eye_dot = upload_mesh(make_octa_puff(0.025, eye_pupil))
    brow = upload_mesh(make_box(0.115, 0.034, 0.05, fur_dark))
    ear_outer = upload_mesh(make_lathe([(0.085, 0.0), (0.055, 0.09), (0.01, 0.14)], segs=5, color=fur_light, rz_scale=0.55))
    ear_inner = upload_mesh(make_lathe([(0.055, 0.01), (0.035, 0.07), (0.008, 0.11)], segs=5, color=pink_soft, rz_scale=0.45))

    return {
        "torso_upper": torso_upper, "torso_lower": torso_lower, "belly_patch": belly_patch,
        "chest_trap_l": chest_trap_l, "chest_trap_r": chest_trap_r, "tail_puff": tail_puff,
        "shoulder_delt": shoulder_delt,
        "upper_arm": upper_arm, "elbow": elbow, "forearm": forearm,
        "hand": fist, "fist_pad": fist_pad,
        "thigh": thigh, "knee": knee, "shin": shin, "foot_paw": foot_paw,
        "head_cranium": head_cranium, "snout": snout, "nose": nose,
        "mouth_dark": mouth_dark, "tongue": tongue, "tooth": tooth,
        "eye_white": eye_white, "eye_ring": eye_ring, "eye_dot": eye_dot, "brow": brow,
        "ear_outer": ear_outer, "ear_inner": ear_inner,
    }


# ---------------------------------------------------------------------------
# Ham-Bear Animation Curves (Irregular Springy-Jerky Silent Hill Gorilla Walk + Boxing!)
# ---------------------------------------------------------------------------

def eval_ham_bear_pose(state: str, u: float, walk_phase: float, t: float) -> tuple:
    """Returns (Pose, py_off, fwd_step_delta, active_hitbox_socket_or_None)."""
    # Shared Silent Hill violent head & limb micro-twitches (active across all states, strongest in HAM_WALK)
    h_snap_r, h_shud_r = _sh_twitch(t, slot_dur=0.22, prob=0.58, seed=17)
    h_snap_y, h_shud_y = _sh_twitch(t, slot_dur=0.19, prob=0.50, seed=43)
    h_snap_p, h_shud_p = _sh_twitch(t, slot_dur=0.27, prob=0.44, seed=71)

    if state == "HAM_WALK":
        # Irregular, violently springy-and-jerky wavy opposite-circle walk (ham walk.mov + Silent Hill!)
        # Warped polyrhythmic phase + tanh wave-shaping -> fast elastic snaps with unsettling off-kilter hangs!
        ph = walk_phase
        ph_w = ph + 0.42 * float(np.sin(ph * 1.63)) + 0.24 * float(np.cos(ph * 2.71))
        s1 = float(np.tanh(1.85 * np.sin(ph_w)))
        c1 = float(np.tanh(1.65 * np.cos(ph_w + 0.28 * np.sin(ph * 2.13))))
        # Extra elastic spring-overshoot bounce + erratic limb/body jerks!
        bounce = abs(float(np.sin(ph))) ** 0.72
        arm_r_jerk, arm_r_shud = _sh_twitch(t, slot_dur=0.18, prob=0.46, seed=101)
        arm_l_jerk, arm_l_shud = _sh_twitch(t, slot_dur=0.21, prob=0.46, seed=137)
        body_jerk, body_shud   = _sh_twitch(t, slot_dur=0.26, prob=0.38, seed=173)

        # Shoulders roll in exaggerated, irregular opposite circles with sudden violent shrugs
        sh_r_y = 0.115 * s1 + 0.055 * arm_r_jerk
        sh_l_y = -0.115 * s1 + 0.055 * arm_l_jerk
        sh_r_z = 0.110 * c1 + 0.045 * arm_r_shud
        sh_l_z = -0.110 * c1 + 0.045 * arm_l_shud

        # Muscular gorilla arms flared wide out: springy opposite circles + violent erratic elbow/wrist snaps!
        arm_r = ArmPose(
            mode="fk",
            swing=0.70 - 0.58 * s1 + 0.38 * c1 + 0.36 * arm_r_jerk + 0.10 * arm_r_shud,
            yaw=0.20 + 0.28 * c1 + 0.26 * arm_r_jerk,
            roll=0.68 + 0.42 * s1 + 0.28 * arm_r_jerk,
            elbow=float(np.clip(0.75 + 0.48 * max(0.0, s1) - 0.20 * max(0.0, -s1) + 0.48 * arm_r_jerk + 0.14 * arm_r_shud, 0.12, 1.85)),
        )
        arm_l = ArmPose(
            mode="fk",
            swing=0.70 + 0.58 * s1 - 0.38 * c1 + 0.36 * arm_l_jerk + 0.10 * arm_l_shud,
            yaw=-0.20 - 0.28 * c1 - 0.26 * arm_l_jerk,
            roll=-0.68 + 0.42 * s1 - 0.28 * arm_l_jerk,
            elbow=float(np.clip(0.75 + 0.48 * max(0.0, -s1) - 0.20 * max(0.0, s1) + 0.48 * arm_l_jerk + 0.14 * arm_l_shud, 0.12, 1.85)),
        )

        # Short, springy, bouncy wide-stance steps with violent Silent Hill head bob + ear-to-shoulder glitch tilts!
        l_lift = max(0.0, float(np.sin(ph_w)))
        r_lift = max(0.0, -float(np.sin(ph_w)))
        pose = Pose(
            py_off=0.45 + 0.095 * bounce + 0.025 * abs(body_jerk),
            torso_lean=0.30 + 0.06 * bounce + 0.12 * body_jerk,
            torso_twist=0.28 * c1 + 0.18 * body_jerk + 0.05 * body_shud,
            pelvis_pitch=0.06 + 0.05 * bounce,
            pelvis_roll=-0.26 * s1 - 0.10 * body_jerk,    # Hips whip OPPOSITE to shoulders!
            rag_roll=0.32 * s1 + 0.14 * body_jerk,        # Upper eggplant torso whips in irregular S-wave!
            waist_x_off=0.075 * s1 + 0.025 * body_jerk,
            # Rhythmic bouncy head bob + VIOLENT Silent Hill glitchy ear-to-shoulder head snaps & micro-shudders!
            head_pitch=-0.18 + 0.12 * bounce + 0.26 * h_snap_p + 0.10 * h_shud_p,
            head_yaw=-0.16 * c1 + 0.38 * h_snap_y + 0.14 * h_shud_y,
            head_roll=0.22 * s1 + 0.46 * h_snap_r + 0.16 * h_shud_r,
            sh_r_y=sh_r_y, sh_l_y=sh_l_y, sh_r_z=sh_r_z, sh_l_z=sh_l_z,
            foot_lunge=True,
            leg_l_ang=-0.46 - 0.56 * l_lift + 0.22 * r_lift,
            leg_r_ang=-0.46 - 0.56 * r_lift + 0.22 * l_lift,
            leg_l_roll=-0.16,
            leg_r_roll=0.16,
            knee_l_ang=0.74 + 0.72 * l_lift,
            knee_r_ang=0.74 + 0.72 * r_lift,
            arm_r=arm_r,
            arm_l=arm_l,
        )
        return pose, pose.py_off, 0.0, None

    elif state == "BELLY_PAT":
        # Cute & unhinged belly-patting taunt on his big pink eggplant belly + creepy head twitches!
        pat_r = max(0.0, float(np.sin(u * 4.0 * np.pi)))
        pat_l = max(0.0, float(np.sin(u * 4.0 * np.pi + np.pi)))
        sway = float(np.sin(u * 2.0 * np.pi))
        arm_r = ArmPose(
            mode="ik",
            ik_target=(0.11, 0.38 + 0.06 * pat_r, 0.36 + 0.11 * (1.0 - pat_r)),
            ik_pole=(0.88, -0.12, 0.50),
        )
        arm_l = ArmPose(
            mode="ik",
            ik_target=(-0.11, 0.38 + 0.06 * pat_l, 0.36 + 0.11 * (1.0 - pat_l)),
            ik_pole=(-0.88, -0.12, 0.50),
        )
        pose = Pose(
            py_off=0.49 + 0.04 * abs(sway),
            torso_lean=-0.14 - 0.05 * (pat_r + pat_l),
            torso_twist=0.18 * sway,
            pelvis_pitch=-0.08,
            rag_roll=0.14 * sway,
            head_pitch=0.08 - 0.08 * abs(sway) + 0.16 * h_snap_p,
            head_yaw=0.22 * sway + 0.24 * h_snap_y + 0.08 * h_shud_y,
            head_roll=0.18 * sway + 0.34 * h_snap_r + 0.10 * h_shud_r,
            sh_r_y=0.06 * pat_r, sh_l_y=0.06 * pat_l,
            foot_lunge=True,
            leg_l_ang=-0.30, leg_r_ang=-0.30,
            leg_l_roll=-0.18, leg_r_roll=0.18,
            knee_l_ang=0.58, knee_r_ang=0.58,
            arm_r=arm_r, arm_l=arm_l,
        )
        return pose, pose.py_off, 0.0, None

    elif state == "JAB_CROSS":
        # Nimble boxing 1-2: snappy Left Jab (u=0.22) -> loaded Right Power Cross (u=0.58) -> guard recovery!
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.22, 0.35, 0.5), (0.42, 0.32, 0.0), (0.58, 0.95, 0.3), (0.76, 0.98, 0.0), (1.00, 0.80, 0.0)])
        t_twist = heval(u, [(0.00, 0.15, 0.0), (0.14,-0.22, 0.0), (0.24, 0.55, 0.0), (0.42,-0.58, 0.0), (0.58, 0.72, 0.0), (0.76, 0.58, 0.0), (1.00, 0.0, 0.0)])
        t_lean = heval(u, [(0.00, 0.25, 0.0), (0.24, 0.36, 0.0), (0.42, 0.18, 0.0), (0.58, 0.44, 0.0), (0.76, 0.36, 0.0), (1.00, 0.26, 0.0)])
        py_off = heval(u, [(0.00, 0.49, 0.0), (0.24, 0.46, 0.0), (0.42, 0.47, 0.0), (0.58, 0.44, 0.0), (1.00, 0.49, 0.0)])
        # Left Jab arm (-X)
        l_sw = heval(u, [(0.00, 0.15, 0.0), (0.14, 0.45, 0.0), (0.24,-0.78, 0.0), (0.38, 0.22, 0.0), (0.58, 0.35, 0.0), (1.00, 0.18, 0.0)])
        l_elb = heval(u, [(0.00, 1.35, 0.0), (0.14, 1.50, 0.0), (0.24, 0.08, 0.0), (0.40, 1.40, 0.0), (1.00, 1.30, 0.0)])
        l_yaw = heval(u, [(0.00, 0.25, 0.0), (0.24, 0.08, 0.0), (0.58, 0.32, 0.0), (1.00, 0.22, 0.0)])
        # Right Cross arm (+X)
        r_sw = heval(u, [(0.00, 0.22, 0.0), (0.24, 0.42, 0.0), (0.42, 0.72, 0.0), (0.58,-0.88, 0.0), (0.74,-0.72, 0.0), (1.00, 0.22, 0.0)])
        r_elb = heval(u, [(0.00, 1.35, 0.0), (0.42, 1.55, 0.0), (0.58, 0.06, 0.0), (0.74, 0.18, 0.0), (1.00, 1.30, 0.0)])
        r_yaw = heval(u, [(0.00,-0.22, 0.0), (0.42,-0.45, 0.0), (0.58,-0.10, 0.0), (1.00,-0.20, 0.0)])
        arm_l = ArmPose(mode="fk", swing=l_sw, yaw=l_yaw, roll=-0.28, elbow=l_elb)
        arm_r = ArmPose(mode="fk", swing=r_sw, yaw=r_yaw, roll=0.28, elbow=r_elb)
        pose = Pose(
            py_off=py_off, torso_lean=t_lean, torso_twist=t_twist,
            rag_roll=heval(u, [(0.00, 0.0, 0.0), (0.24,-0.16, 0.0), (0.42, 0.20, 0.0), (0.58,-0.24, 0.0), (1.00, 0.0, 0.0)]),
            sh_l_z=heval(u, [(0.00, 0.0, 0.0), (0.24, 0.12, 0.0), (0.58,-0.06, 0.0), (1.00, 0.0, 0.0)]),
            sh_r_z=heval(u, [(0.00, 0.0, 0.0), (0.42,-0.08, 0.0), (0.58, 0.14, 0.0), (1.00, 0.0, 0.0)]),
            head_pitch=-0.22 + 0.10 * h_snap_p,
            head_roll=0.22 * h_snap_r + 0.08 * h_shud_r,
            foot_lunge=True,
            leg_l_ang=heval(u, [(0.00,-0.35, 0.0), (0.24,-0.62, 0.0), (0.58,-0.75, 0.0), (1.00,-0.35, 0.0)]),
            leg_r_ang=heval(u, [(0.00,-0.25, 0.0), (0.24, 0.10, 0.0), (0.58, 0.25, 0.0), (1.00,-0.25, 0.0)]),
            leg_l_roll=-0.16, leg_r_roll=0.16,
            knee_l_ang=heval(u, [(0.00, 0.62, 0.0), (0.24, 0.92, 0.0), (0.58, 1.05, 0.0), (1.00, 0.62, 0.0)]),
            knee_r_ang=heval(u, [(0.00, 0.55, 0.0), (0.24, 0.35, 0.0), (0.58, 0.30, 0.0), (1.00, 0.55, 0.0)]),
            arm_r=arm_r, arm_l=arm_l,
        )
        hit = "hand_l" if (0.18 < u < 0.29) else ("hand_r" if (0.50 < u < 0.65) else None)
        return pose, py_off, step_d, hit

    elif state == "GORILLA_HOOK":
        # Heavy coiled gorilla haymaker: huge wind-up twist -> explosive wide looping right hook!
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.36,-0.18, 0.0), (0.55, 1.05, 0.4), (0.72, 1.12, 0.0), (1.00, 0.90, 0.0)])
        t_twist = heval(u, [(0.00, 0.0, 0.0), (0.36,-0.88, 0.0), (0.55, 0.98, 0.0), (0.74, 0.85, 0.0), (1.00, 0.0, 0.0)])
        py_off = heval(u, [(0.00, 0.49, 0.0), (0.36, 0.43, 0.0), (0.55, 0.45, 0.0), (1.00, 0.49, 0.0)])
        arm_r = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, 0.20, 0.0), (0.36, 0.55, 0.0), (0.55,-0.55, 0.0), (0.72,-0.35, 0.0), (1.00, 0.20, 0.0)]),
            yaw=heval(u, [(0.00, 0.0, 0.0), (0.36,-1.15, 0.0), (0.55, 0.95, 0.0), (0.74, 0.82, 0.0), (1.00, 0.0, 0.0)]),
            roll=heval(u, [(0.00, 0.35, 0.0), (0.36, 1.10, 0.0), (0.55, 0.95, 0.0), (1.00, 0.35, 0.0)]),
            elbow=heval(u, [(0.00, 1.10, 0.0), (0.36, 0.72, 0.0), (0.55, 0.48, 0.0), (1.00, 1.10, 0.0)]),
        )
        arm_l = ArmPose(
            mode="fk",
            swing=heval(u, [(0.00, 0.20, 0.0), (0.36,-0.35, 0.0), (0.55, 0.55, 0.0), (1.00, 0.20, 0.0)]),
            yaw=heval(u, [(0.00, 0.20, 0.0), (0.36, 0.45, 0.0), (0.55,-0.35, 0.0), (1.00, 0.20, 0.0)]),
            roll=-0.45,
            elbow=1.25,
        )
        pose = Pose(
            py_off=py_off,
            torso_lean=heval(u, [(0.00, 0.26, 0.0), (0.36, 0.32, 0.0), (0.55, 0.42, 0.0), (1.00, 0.26, 0.0)]),
            torso_twist=t_twist,
            rag_roll=heval(u, [(0.00, 0.0, 0.0), (0.36, 0.26, 0.0), (0.55,-0.28, 0.0), (0.74,-0.20, 0.0), (1.00, 0.0, 0.0)]),
            head_pitch=-0.22 + 0.12 * h_snap_p,
            head_roll=0.25 * h_snap_r + 0.09 * h_shud_r,
            sh_r_z=heval(u, [(0.00, 0.0, 0.0), (0.36,-0.10, 0.0), (0.55, 0.14, 0.0), (1.00, 0.0, 0.0)]),
            foot_lunge=True,
            leg_l_ang=heval(u, [(0.00,-0.35, 0.0), (0.36,-0.55, 0.0), (0.55,-0.80, 0.0), (1.00,-0.35, 0.0)]),
            leg_r_ang=heval(u, [(0.00,-0.30, 0.0), (0.36,-0.62, 0.0), (0.55, 0.28, 0.0), (1.00,-0.30, 0.0)]),
            leg_l_roll=-0.20, leg_r_roll=0.20,
            knee_l_ang=heval(u, [(0.00, 0.62, 0.0), (0.36, 0.85, 0.0), (0.55, 1.15, 0.0), (1.00, 0.62, 0.0)]),
            knee_r_ang=heval(u, [(0.00, 0.58, 0.0), (0.36, 0.98, 0.0), (0.55, 0.32, 0.0), (1.00, 0.58, 0.0)]),
            arm_r=arm_r, arm_l=arm_l,
        )
        hit = "hand_r" if (0.46 < u < 0.62) else None
        return pose, py_off, step_d, hit

    else:
        # DOUBLE_SLAM: Rises up with gorilla roar + fists high -> slams BOTH fists straight into the dirt!
        step_d = heval(u, [(0.00, 0.0, 0.0), (0.38,-0.10, 0.0), (0.56, 0.68, 0.2), (0.76, 0.72, 0.0), (1.00, 0.62, 0.0)])
        py_off = heval(u, [(0.00, 0.49, 0.0), (0.38, 0.64, 0.0), (0.56, 0.34, 0.0), (0.74, 0.36, 0.0), (1.00, 0.49, 0.0)])
        a_sw = heval(u, [(0.00, 0.20, 0.0), (0.38,-2.05, 0.0), (0.56, 0.08, 0.0), (0.74, 0.12, 0.0), (1.00, 0.20, 0.0)])
        a_elb = heval(u, [(0.00, 1.00, 0.0), (0.38, 0.55, 0.0), (0.56, 0.18, 0.0), (0.74, 0.22, 0.0), (1.00, 1.00, 0.0)])
        arm_r = ArmPose(mode="fk", swing=a_sw, yaw=0.14, roll=0.45, elbow=a_elb)
        arm_l = ArmPose(mode="fk", swing=a_sw, yaw=-0.14, roll=-0.45, elbow=a_elb)
        pose = Pose(
            py_off=py_off,
            torso_lean=heval(u, [(0.00, 0.25, 0.0), (0.38,-0.32, 0.0), (0.56, 0.78, 0.0), (0.74, 0.68, 0.0), (1.00, 0.26, 0.0)]),
            pelvis_pitch=heval(u, [(0.00, 0.0, 0.0), (0.38,-0.14, 0.0), (0.56, 0.18, 0.0), (1.00, 0.0, 0.0)]),
            head_pitch=heval(u, [(0.00,-0.18, 0.0), (0.38,-0.35, 0.0), (0.56,-0.10, 0.0), (1.00,-0.18, 0.0)]),
            head_roll=0.20 * h_snap_r + 0.10 * h_shud_r,
            sh_r_y=heval(u, [(0.00, 0.0, 0.0), (0.38, 0.12, 0.0), (0.56,-0.08, 0.0), (1.00, 0.0, 0.0)]),
            sh_l_y=heval(u, [(0.00, 0.0, 0.0), (0.38, 0.12, 0.0), (0.56,-0.08, 0.0), (1.00, 0.0, 0.0)]),
            foot_lunge=True,
            leg_l_ang=heval(u, [(0.00,-0.35, 0.0), (0.38,-0.15, 0.0), (0.56,-0.95, 0.0), (0.74,-0.88, 0.0), (1.00,-0.35, 0.0)]),
            leg_r_ang=heval(u, [(0.00,-0.35, 0.0), (0.38,-0.15, 0.0), (0.56,-0.95, 0.0), (0.74,-0.88, 0.0), (1.00,-0.35, 0.0)]),
            leg_l_roll=-0.22, leg_r_roll=0.22,
            knee_l_ang=heval(u, [(0.00, 0.62, 0.0), (0.38, 0.30, 0.0), (0.56, 1.48, 0.0), (0.74, 1.38, 0.0), (1.00, 0.62, 0.0)]),
            knee_r_ang=heval(u, [(0.00, 0.62, 0.0), (0.38, 0.30, 0.0), (0.56, 1.48, 0.0), (0.74, 1.38, 0.0), (1.00, 0.62, 0.0)]),
            arm_r=arm_r, arm_l=arm_l,
        )
        hit = "hand_r" if (0.50 < u < 0.62) else None
        return pose, py_off, step_d, hit


# ---------------------------------------------------------------------------
# Renderer (uses visuals/rig.py eval_skeleton + draw_limbs!)
# ---------------------------------------------------------------------------

def draw_ham_bear(draw_fn, joints: dict, meshes: dict, pose: Pose, emissive: float = 0.0) -> None:
    """Draws Ham-Bear's eggplant body, expressive Banjo-Kazooie bear head, muscular limbs, and paws."""
    p_root = joints["pelvis"]
    u_torso = joints["torso"]
    h_root = joints["head"]

    # Eggplant torso, big bulbous rosy-pink belly patch, & fluffy bear tail
    draw_fn(meshes["torso_lower"], p_root, emissive=emissive)
    draw_fn(meshes["torso_upper"], u_torso, emissive=emissive)
    draw_fn(meshes["belly_patch"], p_root @ mat4_translate(0.0, 0.34, 0.24) @ mat4_scale(1.12, 1.18, 0.88), emissive=emissive + 0.04)
    draw_fn(meshes["tail_puff"], p_root @ mat4_translate(0.0, 0.16, -0.40), emissive=emissive)

    # Articulated gorilla deltoids / shoulders
    for s_col, sy, sz in ((-1.0, pose.sh_l_y, pose.sh_l_z), (1.0, pose.sh_r_y, pose.sh_r_z)):
        draw_fn(meshes["shoulder_delt"], u_torso @ mat4_translate(s_col * 0.34, 0.77 + sy, sz), emissive=emissive)

    # Articulated 2-bone muscular arms, boxer fists, & springy athletic legs via rig.draw_limbs()
    draw_limbs(draw_fn, joints, meshes, emissive=emissive)
    for k in ("r", "l"):
        draw_fn(meshes["fist_pad"], joints[f"hand_{k}"] @ mat4_translate(0.0, -0.02, 0.06), emissive=emissive)
        draw_fn(meshes["foot_paw"], joints[f"foot_{k}"] @ mat4_translate(0.0, 0.03, 0.07), emissive=emissive)

    # Expressive Banjo-Kazooie polar bear head (tapered snout, shiny black nose, slightly demented googly eyes!)
    draw_fn(meshes["head_cranium"], h_root, emissive=emissive)
    # Prominent forward snout (+Z)
    sn_m = h_root @ mat4_translate(0.0, 0.07, 0.12) @ mat4_rot_x(np.pi * 0.48)
    draw_fn(meshes["snout"], sn_m, emissive=emissive)
    draw_fn(meshes["nose"], h_root @ mat4_translate(0.0, 0.08, 0.41) @ mat4_scale(1.15, 0.90, 1.0), emissive=emissive + 0.05)
    # Slightly unhinged grin + cheeky pink tongue + two tiny goofy fangs!
    draw_fn(meshes["mouth_dark"], h_root @ mat4_translate(0.0, -0.005, 0.24), emissive=emissive)
    draw_fn(meshes["tongue"], h_root @ mat4_translate(0.015, -0.032, 0.27) @ mat4_scale(1.1, 0.65, 1.2), emissive=emissive + 0.08)
    draw_fn(meshes["tooth"], h_root @ mat4_translate(-0.042, 0.018, 0.28), emissive=emissive + 0.08)
    draw_fn(meshes["tooth"], h_root @ mat4_translate(0.042, 0.018, 0.28), emissive=emissive + 0.08)

    # Big googly eyes perched on top of snout (tiny asymmetry -> cute + slightly demented!)
    for s_eye, sc_e, px_off in ((-1.0, 1.06, -0.008), (1.0, 0.92, 0.012)):
        ey_m = h_root @ mat4_translate(s_eye * 0.085, 0.185, 0.185) @ mat4_scale(sc_e, sc_e * 1.15, sc_e)
        draw_fn(meshes["eye_white"], ey_m, emissive=emissive + 0.18)
        draw_fn(meshes["eye_ring"], ey_m @ mat4_translate(px_off, -0.005, 0.048), emissive=emissive + 0.28)
        draw_fn(meshes["eye_dot"], ey_m @ mat4_translate(px_off * 1.2, -0.008, 0.068), emissive=emissive)
        draw_fn(meshes["brow"], h_root @ mat4_translate(s_eye * 0.095, 0.255, 0.175) @ mat4_rot_z(s_eye * -0.22), emissive=emissive)

    # Cute Banjo-Kazooie triangular bear ears with rosy-pink inner triangles!
    for s_ear in (-1.0, 1.0):
        er_m = h_root @ mat4_translate(s_ear * 0.155, 0.27, -0.01) @ mat4_rot_z(-s_ear * 0.42)
        draw_fn(meshes["ear_outer"], er_m, emissive=emissive)
        draw_fn(meshes["ear_inner"], er_m @ mat4_translate(0.0, 0.01, 0.025), emissive=emissive + 0.06)
