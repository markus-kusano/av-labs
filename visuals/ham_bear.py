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
    shoulder_x=0.35,
    shoulder_y=0.78,
    upper_arm_len=0.33,
    forearm_len=0.32,
    ik_l1=0.34,
    ik_l2=0.33,
    hip_x=0.145,
    hip_y=0.04,
    thigh_len=0.33,
    shin_len=0.34,
    waist_y=0.42,
    neck_y=0.96,
    height_scale=1.22,
    hand_offset_y=-0.30,
    hand_offset_z=0.04,
    grip_offset_y=-0.29,
    grip_offset_z=0.04,
    weapon_base_pitch=0.0,
    belly_pos=(0.0, 0.44, 0.25),
    back_pos=(0.0, 0.72, -0.22),
)


# ---------------------------------------------------------------------------
# Procedural Low-Poly N64 Meshes (Pastel Light Gray & Rosy Pink Gorilla Bear)
# ---------------------------------------------------------------------------

def build_ham_bear_meshes(upload_mesh, make_lathe, make_box, make_octa_puff) -> dict:
    """Builds all GPU meshes for Ham-Bear using shadow_forest's mesh primitives."""
    fur_light = (0.78, 0.76, 0.82)    # Pastel light gray with subtle lilac-pink warmth
    fur_mid   = (0.66, 0.63, 0.70)    # Muscular shadow gray
    fur_dark  = (0.50, 0.47, 0.55)    # Deep cool gray paws/joints
    pink_soft = (0.95, 0.70, 0.79)    # Cute rosy-pink belly / inner ears / snout blush
    pink_snout = (0.90, 0.76, 0.80)   # Pastel gray-pink Banjo-Kazooie muzzle
    nose_blk  = (0.07, 0.06, 0.09)    # Shiny N64 black nose
    eye_wht   = (0.98, 0.96, 0.98)    # Big googly white sclera
    eye_iris  = (0.95, 0.34, 0.58)    # Slightly demented spooky pink-red iris ring
    eye_pupil = (0.06, 0.04, 0.08)    # Dilated dark pupil
    tongue_c  = (0.94, 0.36, 0.52)    # Cheeky pink tongue

    # Broad V-tapered muscular gorilla torso + cute rounded pastel-pink belly
    torso_upper = upload_mesh(make_lathe([
        (0.20, 0.40), (0.28, 0.58), (0.33, 0.78), (0.26, 0.92), (0.14, 0.98)
    ], segs=9, color=fur_light, rx_scale=1.16, rz_scale=0.90))
    torso_lower = upload_mesh(make_lathe([
        (0.18, 0.04), (0.23, 0.22), (0.22, 0.44)
    ], segs=9, color=fur_mid, rx_scale=1.12, rz_scale=0.92))
    belly_patch = upload_mesh(make_octa_puff(0.20, pink_soft))
    chest_trap_l = upload_mesh(make_octa_puff(0.15, fur_light))
    chest_trap_r = upload_mesh(make_octa_puff(0.15, fur_light))
    tail_puff = upload_mesh(make_octa_puff(0.095, fur_light))

    # Muscular gorilla shoulders (deltoids), thick biceps, strong forearms, chunky boxer fists!
    shoulder_delt = upload_mesh(make_octa_puff(0.115, fur_light))
    upper_arm = upload_mesh(make_lathe([
        (0.098, 0.0), (0.110, -0.14), (0.082, -0.33)
    ], segs=7, color=fur_light))
    elbow = upload_mesh(make_octa_puff(0.078, fur_mid))
    forearm = upload_mesh(make_lathe([
        (0.092, 0.0), (0.108, -0.15), (0.084, -0.32)
    ], segs=7, color=fur_mid))
    fist = upload_mesh(make_octa_puff(0.125, fur_dark))
    fist_pad = upload_mesh(make_octa_puff(0.072, pink_soft))

    # Short, springy, athletic legs + chunky bear feet
    thigh = upload_mesh(make_lathe([
        (0.112, 0.0), (0.105, -0.16), (0.082, -0.34)
    ], segs=7, color=fur_mid))
    knee = upload_mesh(make_octa_puff(0.078, fur_light))
    shin = upload_mesh(make_lathe([
        (0.088, 0.0), (0.092, -0.22), (0.080, -0.35)
    ], segs=7, color=fur_dark))
    foot_paw = upload_mesh(make_box(0.16, 0.09, 0.25, fur_dark))

    # Banjo-Kazooie polar bear inspired head: tapered snout, big googly eyes, tiny triangular ears, spooky grin!
    head_cranium = upload_mesh(make_lathe([
        (0.15, -0.04), (0.21, 0.08), (0.20, 0.22), (0.13, 0.31), (0.01, 0.34)
    ], segs=9, color=fur_light, rx_scale=1.08, rz_scale=1.02))
    snout = upload_mesh(make_lathe([
        (0.13, 0.0), (0.115, 0.12), (0.080, 0.24), (0.035, 0.30)
    ], segs=7, color=pink_snout, rx_scale=1.15, rz_scale=0.92))
    nose = upload_mesh(make_octa_puff(0.068, nose_blk))
    mouth_dark = upload_mesh(make_box(0.14, 0.055, 0.08, (0.12, 0.05, 0.09)))
    tongue = upload_mesh(make_octa_puff(0.048, tongue_c))
    tooth = upload_mesh(make_box(0.024, 0.032, 0.02, (0.98, 0.96, 0.95)))
    eye_white = upload_mesh(make_octa_puff(0.064, eye_wht))
    eye_ring = upload_mesh(make_octa_puff(0.038, eye_iris))
    eye_dot = upload_mesh(make_octa_puff(0.024, eye_pupil))
    brow = upload_mesh(make_box(0.11, 0.032, 0.05, fur_dark))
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
# Ham-Bear Animation Curves (Wavy Gorilla Walk + Boxing & Expressive Moves!)
# ---------------------------------------------------------------------------

def eval_ham_bear_pose(state: str, u: float, walk_phase: float, t: float) -> tuple:
    """Returns (Pose, py_off, fwd_step_delta, active_hitbox_socket_or_None)."""
    if state == "HAM_WALK":
        # Signature wavy opposite-circle walk from ham walk.mov!
        # Shoulders & hips roll in OPPOSITE circles; elbows bowed wide out with bouncy short steps!
        ph = walk_phase
        s1 = float(np.sin(ph))
        c1 = float(np.cos(ph))
        bounce = abs(s1)

        # Right shoulder (+X) circles UP when s1>0, FORWARD when c1>0; Left (-X) is 180 deg opposite!
        sh_r_y = 0.095 * s1
        sh_l_y = -0.095 * s1
        sh_r_z = 0.095 * c1
        sh_l_z = -0.095 * c1

        # Muscular arms flared wide out (gorilla elbows bowed out!) tracing opposite vertical+forward circles
        arm_r = ArmPose(
            mode="fk",
            swing=0.68 - 0.52 * s1 + 0.34 * c1,
            yaw=0.18 + 0.24 * c1,
            roll=0.62 + 0.38 * s1,
            elbow=0.72 + 0.42 * max(0.0, s1) - 0.18 * max(0.0, -s1),
        )
        arm_l = ArmPose(
            mode="fk",
            swing=0.68 + 0.52 * s1 - 0.34 * c1,
            yaw=-0.18 - 0.24 * c1,
            roll=-0.62 + 0.38 * s1,
            elbow=0.72 + 0.42 * max(0.0, -s1) - 0.18 * max(0.0, s1),
        )

        # Short, cute, bouncy wide-stance steps with bent springy knees!
        l_lift = max(0.0, s1)
        r_lift = max(0.0, -s1)
        pose = Pose(
            py_off=0.48 + 0.065 * bounce,
            torso_lean=0.28 + 0.04 * bounce,
            torso_twist=0.22 * c1,
            pelvis_pitch=0.04,
            pelvis_roll=-0.22 * s1,        # Hips tilt OPPOSITE to shoulders for true S-wave!
            rag_roll=0.26 * s1,            # Upper torso rolls WITH rising shoulder!
            waist_x_off=0.055 * s1,
            head_pitch=-0.20 + 0.05 * bounce,
            head_yaw=-0.14 * c1 + 0.06 * float(np.sin(t * 2.7)),
            sh_r_y=sh_r_y, sh_l_y=sh_l_y, sh_r_z=sh_r_z, sh_l_z=sh_l_z,
            foot_lunge=True,
            leg_l_ang=-0.42 - 0.48 * l_lift + 0.18 * r_lift,
            leg_r_ang=-0.42 - 0.48 * r_lift + 0.18 * l_lift,
            leg_l_roll=-0.14,
            leg_r_roll=0.14,
            knee_l_ang=0.68 + 0.65 * l_lift,
            knee_r_ang=0.68 + 0.65 * r_lift,
            arm_r=arm_r,
            arm_l=arm_l,
        )
        return pose, pose.py_off, 0.0, None

    elif state == "BELLY_PAT":
        # Cute & slightly unhinged belly-patting taunt! Both hands alternate patting his pink belly!
        pat_r = max(0.0, float(np.sin(u * 4.0 * np.pi)))
        pat_l = max(0.0, float(np.sin(u * 4.0 * np.pi + np.pi)))
        sway = float(np.sin(u * 2.0 * np.pi))
        arm_r = ArmPose(
            mode="ik",
            ik_target=(0.08, 0.44 + 0.05 * pat_r, 0.25 + 0.10 * (1.0 - pat_r)),
            ik_pole=(0.85, -0.15, 0.45),
        )
        arm_l = ArmPose(
            mode="ik",
            ik_target=(-0.08, 0.44 + 0.05 * pat_l, 0.25 + 0.10 * (1.0 - pat_l)),
            ik_pole=(-0.85, -0.15, 0.45),
        )
        pose = Pose(
            py_off=0.50 + 0.03 * abs(sway),
            torso_lean=-0.12 - 0.05 * (pat_r + pat_l),
            torso_twist=0.16 * sway,
            pelvis_pitch=-0.08,
            rag_roll=0.12 * sway,
            head_pitch=0.10 - 0.08 * abs(sway),
            head_yaw=0.22 * sway,
            sh_r_y=0.05 * pat_r, sh_l_y=0.05 * pat_l,
            foot_lunge=True,
            leg_l_ang=-0.28, leg_r_ang=-0.28,
            leg_l_roll=-0.16, leg_r_roll=0.16,
            knee_l_ang=0.55, knee_r_ang=0.55,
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
        arm_l = ArmPose(mode="fk", swing=l_sw, yaw=l_yaw, roll=-0.25, elbow=l_elb)
        arm_r = ArmPose(mode="fk", swing=r_sw, yaw=r_yaw, roll=0.25, elbow=r_elb)
        pose = Pose(
            py_off=py_off, torso_lean=t_lean, torso_twist=t_twist,
            rag_roll=heval(u, [(0.00, 0.0, 0.0), (0.24,-0.16, 0.0), (0.42, 0.20, 0.0), (0.58,-0.24, 0.0), (1.00, 0.0, 0.0)]),
            sh_l_z=heval(u, [(0.00, 0.0, 0.0), (0.24, 0.12, 0.0), (0.58,-0.06, 0.0), (1.00, 0.0, 0.0)]),
            sh_r_z=heval(u, [(0.00, 0.0, 0.0), (0.42,-0.08, 0.0), (0.58, 0.14, 0.0), (1.00, 0.0, 0.0)]),
            head_pitch=-0.22,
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
            head_pitch=-0.22,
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
    """Draws Ham-Bear's body, expressive Banjo-Kazooie bear head, muscular limbs, and paws."""
    p_root = joints["pelvis"]
    u_torso = joints["torso"]
    h_root = joints["head"]

    # Torso, muscular traps, cute pink belly patch, & fluffy bear tail
    draw_fn(meshes["torso_lower"], p_root, emissive=emissive)
    draw_fn(meshes["torso_upper"], u_torso, emissive=emissive)
    draw_fn(meshes["belly_patch"], u_torso @ mat4_translate(0.0, 0.45, 0.16) @ mat4_scale(1.05, 1.18, 0.72), emissive=emissive)
    draw_fn(meshes["tail_puff"], p_root @ mat4_translate(0.0, 0.14, -0.22), emissive=emissive)

    # Articulated gorilla deltoids / shoulders
    for s_col, sy, sz in ((-1.0, pose.sh_l_y, pose.sh_l_z), (1.0, pose.sh_r_y, pose.sh_r_z)):
        draw_fn(meshes["shoulder_delt"], u_torso @ mat4_translate(s_col * 0.33, 0.78 + sy, sz), emissive=emissive)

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
