"""Reusable articulated humanoid skeleton & pose evaluator for av-labs.

Supports:
- Symmetrical independent FK or 2-bone IK on BOTH arms (fists, 2H greatswords,
  dual-wielding, shields, spellcasting, gestures like belly-patting or knee-bracing).
- Parameterized proportions via `RigSpec` (heroic knights, chunky bears, bosses, NPCs).
- Named world-space sockets (`pelvis`, `torso`, `head`, `hand_r`, `hand_l`,
  `foot_r`, `foot_l`, `belly`, `back`, `weapon_r`, `weapon_l`) for attaching
  weapons, shields, spell/projectile spawns, and limb hitboxes (punches, kicks,
  butt slams).
- Optional `extra_chains` on `RigSpec` for capes, tails, or extra limbs.
"""

from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence, Tuple
import numpy as np


# ---------------------------------------------------------------------------
# Matrix & Curve Primitives
# ---------------------------------------------------------------------------

def mat4_identity() -> np.ndarray:
    return np.eye(4, dtype=np.float32)


def mat4_translate(x: float, y: float, z: float) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def mat4_scale(sx: float, sy: float, sz: float) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[1, 1], m[2, 2] = sx, sy, sz
    return m


def mat4_rot_x(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4, dtype=np.float32)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def mat4_rot_y(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def mat4_rot_z(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def heval(u: float, keys: Sequence[Tuple[float, float, float]]) -> float:
    """C1 cubic-Hermite keyframe evaluator: keys = [(t, val, slope), ...] with monotonic t."""
    if u <= keys[0][0]:
        return float(keys[0][1])
    if u >= keys[-1][0]:
        return float(keys[-1][1])
    for ki in range(len(keys) - 1):
        t0, v0, m0 = keys[ki]
        t1, v1, m1 = keys[ki + 1]
        if u <= t1:
            h = t1 - t0
            s = (u - t0) / h
            s2 = s * s
            s3 = s2 * s
            return float(
                (2.0 * s3 - 3.0 * s2 + 1.0) * v0
                + (s3 - 2.0 * s2 + s) * h * m0
                + (-2.0 * s3 + 3.0 * s2) * v1
                + (s3 - s2) * h * m1
            )
    return float(keys[-1][1])


def make_limb_mat(p0, p1, seg_len: float) -> np.ndarray:
    """Builds a local transform orienting a -Y limb mesh from p0 to p1."""
    dv = np.asarray(p1, dtype=np.float32) - np.asarray(p0, dtype=np.float32)
    dlen = float(np.linalg.norm(dv)) + 1e-6
    neg_y = dv / dlen
    up_ref = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    if abs(float(np.dot(neg_y, up_ref))) > 0.92:
        up_ref = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    ax_x = np.cross(-neg_y, up_ref)
    ax_x /= float(np.linalg.norm(ax_x)) + 1e-6
    ax_z = np.cross(ax_x, -neg_y)
    m = np.eye(4, dtype=np.float32)
    m[:3, 0] = ax_x
    m[:3, 1] = -neg_y
    m[:3, 2] = ax_z
    m[:3, 3] = p0
    return m @ mat4_scale(1.0, min(1.35, dlen / seg_len), 1.0)


def solve_2bone_ik(p_root_pt, p_target, L1: float, L2: float, pole_dir) -> np.ndarray:
    """Returns the elbow/knee joint position in local space for a 2-bone limb."""
    p0 = np.asarray(p_root_pt, dtype=np.float32)
    p2 = np.asarray(p_target, dtype=np.float32)
    d_vec = p2 - p0
    d = float(np.linalg.norm(d_vec))
    max_d = L1 + L2 - 1e-4
    min_d = abs(L1 - L2) + 1e-4
    d_clamped = float(np.clip(d, min_d, max_d))
    dir_v = d_vec / (d + 1e-6)
    cos_a = float(np.clip((L1 * L1 + d_clamped * d_clamped - L2 * L2) / (2.0 * L1 * d_clamped), -1.0, 1.0))
    sin_a = float(np.sqrt(max(0.0, 1.0 - cos_a * cos_a)))
    pole = np.asarray(pole_dir, dtype=np.float32)
    perp = pole - dir_v * float(np.dot(pole, dir_v))
    pn = float(np.linalg.norm(perp))
    if pn < 1e-5:
        perp = np.array([-1.0, 0.0, 0.0], dtype=np.float32)
    else:
        perp = perp / pn
    return p0 + dir_v * (L1 * cos_a) + perp * (L1 * sin_a)


def clamp_weapon_to_ground(
    sw_mat: np.ndarray,
    terrain_h_fn: Callable[[float, float], float],
    blade_len: float = 1.96,
    base_clear: float = 0.24,
    tip_clear: float = 0.26,
) -> np.ndarray:
    """Clamps a weapon matrix above rolling terrain (base, midpoint, & tip)."""
    _sb = (sw_mat @ np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float32))[:3]
    _sm = (sw_mat @ np.array([0.0, blade_len * 0.5, 0.0, 1.0], dtype=np.float32))[:3]
    _st = (sw_mat @ np.array([0.0, blade_len, 0.0, 1.0], dtype=np.float32))[:3]
    _gb = max(terrain_h_fn(float(_sb[0]), float(_sb[2])), terrain_h_fn(float(_sm[0]), float(_sm[2]))) + base_clear
    _gy = max(terrain_h_fn(float(_st[0]), float(_st[2])), terrain_h_fn(float(_sm[0]), float(_sm[2]))) + tip_clear
    if _sb[1] < _gb:
        _sb[1] = _gb
    if _st[1] < _gy:
        _d = _st - _sb
        _d[1] = max(0.0, _gy - _sb[1])
        _dn = float(np.linalg.norm(_d))
        if _dn > 1e-4:
            _y = _d / _dn
            _x = np.cross(_y, np.array([0.0, 1.0, 0.0], dtype=np.float32))
            if float(np.linalg.norm(_x)) < 1e-4:
                _x = np.array([1.0, 0.0, 0.0], dtype=np.float32)
            _x = _x / float(np.linalg.norm(_x))
            _z = np.cross(_x, _y)
            _m = np.eye(4, dtype=np.float32)
            _m[:3, 0], _m[:3, 1], _m[:3, 2], _m[:3, 3] = _x, _y, _z, _sb
            return _m
    return sw_mat


# ---------------------------------------------------------------------------
# Skeleton Specification & Pose Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class ExtraChainSpec:
    """Optional multi-segment chain anchored to a named socket (capes, tails, extra limbs)."""
    name: str
    parent_socket: str = "back"
    offset: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    seg_lengths: Tuple[float, ...] = (0.30, 0.30)


@dataclass
class RigSpec:
    """Proportion & attachment specification for any articulated humanoid character."""
    shoulder_x: float = 0.24
    shoulder_y: float = 0.72
    upper_arm_len: float = 0.27
    forearm_len: float = 0.28
    ik_l1: float = 0.29
    ik_l2: float = 0.30
    hip_x: float = 0.105
    hip_y: float = 0.04
    thigh_len: float = 0.42
    shin_len: float = 0.45
    waist_y: float = 0.44
    neck_y: float = 0.96
    height_scale: float = 1.38
    root_scale: float = 1.0
    hand_offset_y: float = -0.26
    hand_offset_z: float = 0.08
    grip_offset_y: float = -0.27
    grip_offset_z: float = 0.06
    weapon_base_pitch: float = 1.35
    belly_pos: Tuple[float, float, float] = (0.0, 0.48, 0.18)
    back_pos: Tuple[float, float, float] = (0.0, 0.72, -0.18)
    extra_chains: Tuple[ExtraChainSpec, ...] = ()


# Canonical Mr. Teehee (Dark Souls Black Knight heroic proportions)
TEEHEE_RIG = RigSpec()


@dataclass
class ArmPose:
    """Independent arm control: 'fk' (angles), 'ik' (2-bone IK target), or 'swing' (walk/idle)."""
    mode: str = "swing"              # "fk", "ik", or "swing"
    swing: float = 0.0               # FK X pitch offset (base -0.85)
    yaw: float = 0.0                 # FK Y yaw
    roll: float = 0.0                # FK Z roll offset (base -0.25 * side)
    elbow: float = 0.35              # FK elbow bend
    wrist_pitch: float = 0.0
    wrist_roll: float = 0.0
    thrust_z: float = 0.0            # Keep <= 0.12 to avoid detaching shoulder
    swing_rot_x: float = 0.0         # Used when mode == "swing"
    # IK mode fields (torso-local space)
    ik_target: Optional[Tuple[float, float, float]] = None
    ik_follow_other_hand: bool = False
    ik_blend: float = 0.0            # Blend toward ik_blend_target (e.g. knee brace / roll release)
    ik_blend_target: Optional[Tuple[float, float, float]] = None
    ik_pole: Optional[Tuple[float, float, float]] = None  # None -> auto dynamic pole


@dataclass
class Pose:
    """Complete articulated pose for any humanoid character."""
    py_off: float = 0.62
    spin_yaw: float = 0.0
    rag_pitch: float = 0.0
    rag_roll: float = 0.0
    is_rolling: bool = False
    pelvis_pitch: float = 0.0
    pelvis_roll: float = 0.0
    waist_x_off: float = 0.0
    waist_y_off: float = 0.0
    waist_z_off: float = 0.0
    stretch_vec: Tuple[float, float, float] = (1.0, 1.0, 1.0)  # Optional N64/Mario64 squash-and-stretch (sx, sy, sz)
    torso_lean: float = 0.0
    torso_twist: float = 0.0
    head_yaw: float = 0.0
    head_pitch: float = 0.0
    head_roll: float = 0.0
    sh_l_y: float = 0.0
    sh_l_z: float = 0.0
    sh_r_y: float = 0.0
    sh_r_z: float = 0.0
    walk_phase: float = 0.0
    rag_flail: float = 0.0
    foot_lunge: bool = False
    leg_l_ang: float = 0.0
    leg_r_ang: float = 0.0
    leg_l_roll: float = 0.0
    leg_r_roll: float = 0.0
    knee_l_ang: float = 0.22
    knee_r_ang: float = 0.22
    arm_r: ArmPose = field(default_factory=ArmPose)
    arm_l: ArmPose = field(default_factory=ArmPose)
    clamp_weapon_r_ground: bool = False
    weapon_blade_len: float = 1.96
    extra_chain_angles: dict = field(default_factory=dict)  # chain_name -> list[(rx, rz)]


# ---------------------------------------------------------------------------
# Skeleton Evaluator
# ---------------------------------------------------------------------------

def _eval_fk_arm_local(side: int, arm: ArmPose, sh_y: float, sh_z: float, spec: RigSpec):
    """Returns (ua_local, elbow_local, grip_local) in u_torso_mat space."""
    ua_local = (
        mat4_translate(side * spec.shoulder_x, spec.shoulder_y + sh_y, arm.thrust_z + sh_z)
        @ mat4_rot_y(arm.yaw)
        @ mat4_rot_x(-0.85 + arm.swing)
        @ mat4_rot_z(-0.25 * side + arm.roll)
    )
    elbow_local = ua_local @ mat4_translate(0.0, -spec.upper_arm_len, 0.0) @ mat4_rot_x(-arm.elbow)
    grip_local = (elbow_local @ np.array([0.0, spec.grip_offset_y, spec.grip_offset_z, 1.0], dtype=np.float32))[:3]
    return ua_local, elbow_local, grip_local


def _eval_swing_arm_local(side: int, arm: ArmPose, sh_y: float, sh_z: float, spec: RigSpec):
    ua_local = mat4_translate(side * spec.shoulder_x, spec.shoulder_y + sh_y, sh_z) @ mat4_rot_x(arm.swing_rot_x)
    elbow_local = ua_local @ mat4_translate(0.0, -spec.upper_arm_len, 0.0) @ mat4_rot_x(-0.35)
    grip_local = (elbow_local @ np.array([0.0, spec.grip_offset_y, spec.grip_offset_z, 1.0], dtype=np.float32))[:3]
    return ua_local, elbow_local, grip_local


def _eval_ik_arm_local(side: int, arm: ArmPose, sh_y: float, sh_z: float, other_grip: np.ndarray, spec: RigSpec):
    sh = np.array([side * spec.shoulder_x, spec.shoulder_y + sh_y, sh_z], dtype=np.float32)
    base_tgt = other_grip if arm.ik_follow_other_hand else np.asarray(
        arm.ik_target if arm.ik_target is not None else (side * spec.shoulder_x, 0.30, 0.25),
        dtype=np.float32,
    )
    if arm.ik_blend > 0.0 and arm.ik_blend_target is not None:
        bt = np.asarray(arm.ik_blend_target, dtype=np.float32)
        tgt = base_tgt * (1.0 - arm.ik_blend) + bt * arm.ik_blend
    else:
        tgt = base_tgt
    if arm.ik_pole is not None:
        pole = arm.ik_pole
    else:
        pole_z = -0.55 + 1.35 * float(np.clip(tgt[2] / 0.26, 0.0, 1.0))
        pole = (0.75 * side, -0.35, pole_z)
    elb = solve_2bone_ik(sh, tgt, spec.ik_l1, spec.ik_l2, pole)
    ua_local = make_limb_mat(sh, elb, spec.upper_arm_len)
    fa_local = make_limb_mat(elb, tgt, spec.forearm_len)
    elb_pt_mat = mat4_translate(float(elb[0]), float(elb[1]), float(elb[2]))
    return ua_local, elb_pt_mat, fa_local, tgt


def eval_skeleton(
    pose: Pose,
    spec: RigSpec,
    px: float,
    py: float,
    pz: float,
    yaw: float,
    terrain_h_fn: Optional[Callable[[float, float], float]] = None,
) -> dict:
    """Evaluates all bone and socket world matrices for a humanoid character."""
    bob = abs(np.sin(pose.walk_phase)) * 0.06 if pose.walk_phase > 0 else 0.0
    is_rag = (pose.rag_pitch != 0.0 and not pose.is_rolling)
    w_walk_roll = np.sin(pose.walk_phase) * 0.045 if pose.walk_phase > 0 else 0.0

    p_root = (
        mat4_translate(px, py + bob, pz)
        @ mat4_rot_y(yaw + pose.spin_yaw + (0.0 if is_rag else pose.torso_twist * 0.28))
        @ mat4_rot_x(pose.rag_pitch + (0.0 if is_rag else pose.torso_lean * 0.22 + pose.pelvis_pitch))
        @ mat4_rot_z(pose.rag_roll if is_rag else pose.rag_roll * 0.25 + pose.pelvis_roll + w_walk_roll)
    )
    if spec.root_scale != 1.0:
        _rs = spec.root_scale
        p_root = p_root @ mat4_scale(_rs, _rs, _rs)

    w_walk_twist = np.sin(pose.walk_phase) * 0.10 if pose.walk_phase > 0 else 0.0
    u_torso = (
        p_root
        @ mat4_translate(pose.waist_x_off, spec.waist_y + pose.waist_y_off, pose.waist_z_off)
        @ mat4_rot_y((0.0 if is_rag else pose.torso_twist * 0.72) + w_walk_twist)
        @ mat4_rot_x(0.0 if is_rag else pose.torso_lean * 0.78)
        @ mat4_rot_z(0.0 if is_rag else pose.rag_roll * 0.75 - w_walk_roll * 0.85)
        @ mat4_translate(0.0, -spec.waist_y, 0.0)
    )

    auto_hp = 0.0 if (is_rag or pose.is_rolling) else float(np.clip(-(pose.torso_lean + pose.pelvis_pitch) * 0.52, -0.45, 0.45))
    auto_hy = 0.0 if (is_rag or pose.is_rolling) else float(np.clip(-pose.torso_twist * 0.55, -0.48, 0.48))
    head = (
        u_torso
        @ mat4_translate(0.0, spec.neck_y, 0.0)
        @ mat4_rot_y(auto_hy + pose.head_yaw)
        @ mat4_rot_x(auto_hp + pose.head_pitch)
        @ mat4_rot_z(pose.head_roll)
    )

    joints = {
        "pelvis": p_root,
        "torso": u_torso,
        "head": head,
        "belly": u_torso @ mat4_translate(*spec.belly_pos),
        "back": u_torso @ mat4_translate(*spec.back_pos),
    }

    # --- Arms (evaluate FK/swing arms first so an IK arm can follow the other hand) ---
    arm_cfgs = [
        ("r", 1, pose.arm_r, pose.sh_r_y, pose.sh_r_z),
        ("l", -1, pose.arm_l, pose.sh_l_y, pose.sh_l_z),
    ]
    grips_local = {}
    for key, side, arm, sh_y, sh_z in arm_cfgs:
        if arm.mode == "fk":
            ua_l, elb_l, grip_l = _eval_fk_arm_local(side, arm, sh_y, sh_z, spec)
            joints[f"upper_arm_{key}"] = u_torso @ ua_l
            joints[f"elbow_{key}"] = u_torso @ elb_l
            joints[f"forearm_{key}"] = u_torso @ elb_l
            hand_m = joints[f"forearm_{key}"] @ mat4_translate(0.0, spec.hand_offset_y, spec.hand_offset_z)
            weap_m = hand_m @ mat4_rot_x(spec.weapon_base_pitch + arm.wrist_pitch) @ mat4_rot_z(arm.wrist_roll)
            joints[f"hand_{key}"] = hand_m
            joints[f"weapon_{key}"] = weap_m
            joints[f"weapon_{key}_raw"] = weap_m
            grips_local[key] = grip_l
        elif arm.mode == "swing":
            ua_l, elb_l, grip_l = _eval_swing_arm_local(side, arm, sh_y, sh_z, spec)
            joints[f"upper_arm_{key}"] = u_torso @ ua_l
            joints[f"elbow_{key}"] = u_torso @ elb_l
            joints[f"forearm_{key}"] = u_torso @ elb_l
            hand_m = joints[f"forearm_{key}"] @ mat4_translate(0.0, spec.hand_offset_y, spec.hand_offset_z)
            joints[f"hand_{key}"] = hand_m
            joints[f"weapon_{key}"] = hand_m @ mat4_rot_x(spec.weapon_base_pitch)
            joints[f"weapon_{key}_raw"] = joints[f"weapon_{key}"]
            grips_local[key] = grip_l

    for key, side, arm, sh_y, sh_z in arm_cfgs:
        if arm.mode == "ik":
            other_key = "l" if key == "r" else "r"
            other_grip = grips_local.get(other_key, np.array([0.0, 0.35, 0.25], dtype=np.float32))
            ua_l, elb_pt_l, fa_l, tgt_l = _eval_ik_arm_local(side, arm, sh_y, sh_z, other_grip, spec)
            joints[f"upper_arm_{key}"] = u_torso @ ua_l
            joints[f"elbow_{key}"] = u_torso @ elb_pt_l
            joints[f"forearm_{key}"] = u_torso @ fa_l
            hand_m = u_torso @ mat4_translate(float(tgt_l[0]), float(tgt_l[1]), float(tgt_l[2]))
            joints[f"hand_{key}"] = hand_m
            joints[f"weapon_{key}"] = hand_m @ mat4_rot_x(spec.weapon_base_pitch + arm.wrist_pitch) @ mat4_rot_z(arm.wrist_roll)
            joints[f"weapon_{key}_raw"] = joints[f"weapon_{key}"]

    if pose.clamp_weapon_r_ground and terrain_h_fn is not None and "weapon_r" in joints:
        joints["weapon_r"] = clamp_weapon_to_ground(
            joints["weapon_r"], terrain_h_fn, blade_len=pose.weapon_blade_len
        )

    # --- Articulated 2-Bone Legs ---
    swing = pose.rag_flail if pose.rag_flail != 0.0 else (np.sin(pose.walk_phase) * 0.55 if pose.walk_phase > 0 else 0.0)
    for key, side, sw in [("l", -1, swing), ("r", 1, -swing)]:
        l_ang = (pose.leg_l_ang if side == -1 else pose.leg_r_ang) if pose.foot_lunge else (-sw)
        l_roll = (pose.leg_l_roll if side == -1 else pose.leg_r_roll) if pose.foot_lunge else 0.0
        if pose.foot_lunge:
            k_ang = pose.knee_l_ang if side == -1 else pose.knee_r_ang
        elif pose.walk_phase > 0:
            k_ang = 0.20 + max(0.0, sw) * 0.78
        else:
            k_ang = 0.22
        th_m = p_root @ mat4_translate(side * spec.hip_x, spec.hip_y, 0.0) @ mat4_rot_z(l_roll) @ mat4_rot_x(l_ang)
        sh_m = th_m @ mat4_translate(0.0, -spec.thigh_len, 0.0) @ mat4_rot_x(k_ang)
        ft_m = sh_m @ mat4_translate(0.0, -spec.shin_len, 0.0)
        # 2-Bone Foot-IK Terrain Ground-Pinning: prevents planted feet from clipping through rolling hills!
        if terrain_h_fn is not None and not pose.is_rolling and abs(pose.rag_pitch) < 0.25 and abs(pose.pelvis_pitch) < 1.1:
            _ft_w = ft_m[:3, 3]
            _gy = float(terrain_h_fn(float(_ft_w[0]), float(_ft_w[2]))) + 0.03 * spec.root_scale
            if _ft_w[1] < _gy:
                _hip_w = th_m[:3, 3]
                _tgt_w = np.array([_ft_w[0], _gy, _ft_w[2]], dtype=np.float32)
                _rs = spec.root_scale
                _fwd_pole = p_root[:3, 2]
                _pn = float(np.linalg.norm(_fwd_pole)) + 1e-6
                _knee_w = solve_2bone_ik(_hip_w, _tgt_w, spec.thigh_len * _rs, spec.shin_len * _rs, _fwd_pole / _pn)
                _th_ik = make_limb_mat(_hip_w, _knee_w, spec.thigh_len)
                _sh_ik = make_limb_mat(_knee_w, _tgt_w, spec.shin_len)
                if _rs != 1.0:
                    _th_ik = _th_ik @ mat4_scale(_rs, 1.0, _rs)
                    _sh_ik = _sh_ik @ mat4_scale(_rs, 1.0, _rs)
                th_m = _th_ik
                sh_m = _sh_ik
                _fy = float(np.arctan2(_fwd_pole[0], _fwd_pole[2]))
                ft_m = mat4_translate(float(_tgt_w[0]), float(_tgt_w[1]), float(_tgt_w[2])) @ mat4_rot_y(_fy)
                if _rs != 1.0:
                    ft_m = ft_m @ mat4_scale(_rs, _rs, _rs)
        joints[f"thigh_{key}"] = th_m
        joints[f"knee_{key}"] = sh_m
        joints[f"shin_{key}"] = sh_m
        joints[f"foot_{key}"] = ft_m

    # --- Optional Extra Chains (capes, tails, extra limbs) ---
    if spec.extra_chains:
        chains_out = {}
        for ch in spec.extra_chains:
            parent_m = joints.get(ch.parent_socket, u_torso)
            cur = parent_m @ mat4_translate(*ch.offset)
            angs = pose.extra_chain_angles.get(ch.name, ())
            seg_mats = []
            for idx, slen in enumerate(ch.seg_lengths):
                rx, rz = angs[idx] if idx < len(angs) else (0.0, 0.0)
                cur = cur @ mat4_rot_x(rx) @ mat4_rot_z(rz)
                seg_mats.append(cur)
                cur = cur @ mat4_translate(0.0, -slen, 0.0)
            chains_out[ch.name] = seg_mats
        joints["extra_chains"] = chains_out

    return joints


def socket_world_pos(joints: dict, name: str, local_offset: Tuple[float, float, float] = (0.0, 0.0, 0.0)) -> np.ndarray:
    """Returns world-space XYZ of a named socket (for hitboxes, dust puffs, spell/projectile spawns)."""
    m = joints[name]
    pt = np.array([local_offset[0], local_offset[1], local_offset[2], 1.0], dtype=np.float32)
    return (m @ pt)[:3]


def draw_limbs(draw_fn, joints: dict, meshes: dict, emissive: float = 0.0) -> None:
    """Draws articulated arms and legs for any humanoid sharing the standard limb mesh keys."""
    for key in ("r", "l"):
        draw_fn(meshes["upper_arm"], joints[f"upper_arm_{key}"], emissive=emissive)
        if "elbow" in meshes:
            draw_fn(meshes["elbow"], joints[f"elbow_{key}"], emissive=emissive)
        draw_fn(meshes["forearm"], joints[f"forearm_{key}"], emissive=emissive)
        if "hand" in meshes:
            draw_fn(meshes["hand"], joints[f"hand_{key}"], emissive=emissive)
        draw_fn(meshes["thigh"], joints[f"thigh_{key}"], emissive=emissive)
        if "knee" in meshes:
            draw_fn(meshes["knee"], joints[f"knee_{key}"], emissive=emissive)
        draw_fn(meshes["shin"], joints[f"shin_{key}"], emissive=emissive)


def dist_seg_seg_3d(p1: np.ndarray, q1: np.ndarray, p2: np.ndarray, q2: np.ndarray):
    """Exact 3D distance + closest points between segments (p1->q1) and (p2->q2) for 3D capsule hitboxes."""
    d1 = q1 - p1
    d2 = q2 - p2
    r = p1 - p2
    a = float(np.dot(d1, d1))
    e = float(np.dot(d2, d2))
    f = float(np.dot(d2, r))
    EPS = 1e-8
    if a <= EPS and e <= EPS:
        c1, c2 = p1, p2
    elif a <= EPS:
        s = 0.0
        t = float(np.clip(f / e, 0.0, 1.0))
        c1, c2 = p1, p2 + d2 * t
    else:
        c = float(np.dot(d1, r))
        if e <= EPS:
            t = 0.0
            s = float(np.clip(-c / a, 0.0, 1.0))
        else:
            b = float(np.dot(d1, d2))
            denom = a * e - b * b
            s = float(np.clip((b * f - c * e) / denom, 0.0, 1.0)) if denom > EPS else 0.0
            t = (b * s + f) / e
            if t < 0.0:
                t = 0.0
                s = float(np.clip(-c / a, 0.0, 1.0))
            elif t > 1.0:
                t = 1.0
                s = float(np.clip((b - c) / a, 0.0, 1.0))
        c1, c2 = p1 + d1 * s, p2 + d2 * t
    return float(np.linalg.norm(c1 - c2)), c1, c2


def swept_capsule_hit(
    a0: np.ndarray, a1: np.ndarray,
    b0: np.ndarray, b1: np.ndarray,
    radius_sum: float,
    prev_a0: Optional[np.ndarray] = None,
    prev_a1: Optional[np.ndarray] = None,
):
    """Tests 3D weapon capsule (a0->a1) vs body hurtbox capsule (b0->b1), with midpoint anti-tunneling sweep."""
    best_d, c1, c2 = dist_seg_seg_3d(a0, a1, b0, b1)
    best_pt = 0.5 * (c1 + c2)
    if best_d <= radius_sum:
        return True, best_pt
    if prev_a0 is not None and prev_a1 is not None:
        m0 = 0.5 * (prev_a0 + a0)
        m1 = 0.5 * (prev_a1 + a1)
        md, mc1, mc2 = dist_seg_seg_3d(m0, m1, b0, b1)
        if md <= radius_sum:
            return True, 0.5 * (mc1 + mc2)
    return False, best_pt


class SpringChain:
    """Reusable Verlet/spring secondary-motion chain solver for capes, scarves, tails, or tendrils."""

    def __init__(
        self,
        num_nodes: int = 6,
        seg_len: float = 0.18,
        gravity: float = -9.8,
        drag: float = 0.88,
        constraint_iters: int = 4,
    ):
        self.num_nodes = max(2, int(num_nodes))
        self.seg_len = float(seg_len)
        self.gravity = float(gravity)
        self.drag = float(drag)
        self.constraint_iters = int(constraint_iters)
        self.pos: Optional[np.ndarray] = None
        self.prev: Optional[np.ndarray] = None

    def reset(self, anchor_pos: np.ndarray) -> None:
        a = np.asarray(anchor_pos, dtype=np.float32)
        self.pos = np.array([a + np.array([0.0, -i * self.seg_len, 0.0], dtype=np.float32) for i in range(self.num_nodes)], dtype=np.float32)
        self.prev = self.pos.copy()

    def step(
        self,
        anchor_pos: np.ndarray,
        dt: float,
        terrain_h_fn: Optional[Callable[[float, float], float]] = None,
        wind_vec: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        a = np.asarray(anchor_pos, dtype=np.float32)
        if self.pos is None:
            self.reset(a)
        dt2 = float(dt * dt)
        acc = np.array([0.0, self.gravity, 0.0], dtype=np.float32)
        if wind_vec is not None:
            acc = acc + np.asarray(wind_vec, dtype=np.float32)
        nxt = self.pos.copy()
        nxt[0] = a
        for idx in range(1, self.num_nodes):
            vel = (self.pos[idx] - self.prev[idx]) * self.drag
            nxt[idx] = self.pos[idx] + vel + acc * dt2
        self.prev = self.pos
        self.pos = nxt
        for _ in range(self.constraint_iters):
            self.pos[0] = a
            for idx in range(1, self.num_nodes):
                dv = self.pos[idx] - self.pos[idx - 1]
                d = float(np.linalg.norm(dv)) + 1e-6
                corr = dv * ((d - self.seg_len) / d)
                if idx == 1:
                    self.pos[idx] -= corr
                else:
                    self.pos[idx - 1] += corr * 0.35
                    self.pos[idx] -= corr * 0.65
            if terrain_h_fn is not None:
                for idx in range(1, self.num_nodes):
                    gy = float(terrain_h_fn(float(self.pos[idx, 0]), float(self.pos[idx, 2]))) + 0.06
                    if self.pos[idx, 1] < gy:
                        self.pos[idx, 1] = gy
        return self.pos

    def segment_matrices(self, seg_mesh_len: Optional[float] = None) -> list:
        if self.pos is None:
            return []
        mlen = self.seg_len if seg_mesh_len is None else float(seg_mesh_len)
        return [make_limb_mat(self.pos[i], self.pos[i + 1], mlen) for i in range(self.num_nodes - 1)]


