"""Generic articulated enemy / boss runner for av-labs.

Any character built on `visuals/rig.py` (Ham-Bear and all future enemies/bosses)
plugs into `shadow_forest.py` by defining an `ActorSpec` and move registry —
with zero character-specific FSM, hitbox, or combat-intent code in `shadow_forest.py`.
"""

from dataclasses import dataclass, field
from typing import Callable, Dict, Optional, Tuple
import numpy as np

from rig import (
    ArmPose,
    Pose,
    RigSpec,
    eval_skeleton,
    mat4_scale,
    mat4_translate,
    socket_world_pos,
    swept_capsule_hit,
)


@dataclass
class ActorSpec:
    """Declarative combat & animation blueprint for any articulated enemy/boss."""
    name: str
    rig: RigSpec
    moves: Dict[str, dict]
    eval_pose: Callable
    draw_actor: Callable
    pick_move: Callable
    walk_state: str = "WALK"
    flinch_state: str = "FLINCH"
    hit_capsules: Dict[str, Tuple[str, str, float]] = field(default_factory=lambda: {
        "head":   ("torso",   "head",   0.26),
        "foot_l": ("knee_l",  "foot_l", 0.22),
        "foot_r": ("knee_r",  "foot_r", 0.22),
        "hand_l": ("elbow_l", "hand_l", 0.22),
        "hand_r": ("elbow_r", "hand_r", 0.18),
    })
    body_capsule_radius: float = 0.38
    shadow_radius: float = 1.45
    max_hp: int = 260
    max_poise: float = 75.0
    is_boss: bool = False
    display_name: str = ""
    walk_speed_far: float = 3.15
    walk_speed_mid: float = 2.55
    walk_phase_rate: float = 7.6
    turn_rate: float = 5.2
    preferred_min: float = 1.50
    preferred_max: float = 2.10
    strafe_speed: float = 1.25
    initial_py_off: float = 0.47
    initial_atk_cd: float = 0.75


def spawn_actor(
    spec: ActorSpec,
    x: float,
    z: float,
    yaw: float,
    terrain_h_fn: Callable[[float, float], float],
    meshes: dict,
) -> dict:
    """Creates a live runtime state dict for any `ActorSpec`."""
    return {
        "spec": spec,
        "meshes": meshes,
        "x": float(x),
        "z": float(z),
        "y": float(terrain_h_fn(x, z)),
        "start_x": float(x),
        "start_z": float(z),
        "yaw": float(yaw),
        "state": spec.walk_state,
        "timer": 0.0,
        "dur": 1.0,
        "wph": 0.0,
        "atk_cd": spec.initial_atk_cd,
        "hit_done": False,
        "hitstop": 0.0,
        "hp": spec.max_hp,
        "max_hp": spec.max_hp,
        "hp_trail": float(spec.max_hp),
        "poise": spec.max_poise,
        "max_poise": spec.max_poise,
        "emissive": 0.0,
        "strafe_dir": 1.0,
        "pose": None,
        "py_off": spec.initial_py_off,
        "hit_bone": None,
        "u": 0.0,
        # Generic Combat Intent contract (consumed by Mr. Teehee's AI!)
        "phase": "NEUTRAL",
        "threat_range": 0.0,
        "time_to_hit": 9.9,
        "is_heavy": False,
        "is_unblockable": False,
        "prev_limb_a": None,
        "prev_limb_b": None,
        "prev_target_pos": None,
        "target_ctx": {"closing_vel": 0.0, "target_attacking": False},
        "launch_vel": None,
        "bounces": 0,
        "grab_active": False,
        "grab_socket_pos": None,
    }


def _start_move(actor: dict, move_name: str, des_yaw: float, rng) -> None:
    spec: ActorSpec = actor["spec"]
    meta = spec.moves[move_name]
    actor["state"] = move_name
    actor["timer"] = 0.0
    actor["u"] = 0.0
    actor["dur"] = float(meta["dur"])
    actor["start_x"], actor["start_z"] = actor["x"], actor["z"]
    if not meta.get("no_entry_yaw_snap", False):
        actor["yaw"] = des_yaw
    actor["hit_done"] = False
    actor["strafe_dir"] = -actor["strafe_dir"] if rng.random() < 0.5 else actor["strafe_dir"]


def step_actor_fsm(
    actor: dict,
    target_x: float,
    target_z: float,
    dt: float,
    t: float,
    terrain_h_fn: Callable[[float, float], float],
    rng,
    target_attacking: bool = False,
) -> None:
    """Advances one generic articulated enemy/boss by `dt` seconds."""
    spec: ActorSpec = actor["spec"]
    sc = spec.rig.root_scale

    actor["emissive"] = max(0.0, actor["emissive"] - dt * 2.8)
    _hp_f = float(actor["hp"])
    if actor.get("hp_trail", _hp_f) > _hp_f:
        actor["hp_trail"] = max(_hp_f, actor["hp_trail"] - 52.0 * dt)
    else:
        actor["hp_trail"] = _hp_f
    dx = target_x - actor["x"]
    dz = target_z - actor["z"]
    dist = float(np.hypot(dx, dz)) + 1e-6
    des_yaw = float(np.arctan2(dx, dz))

    # Compute target's radial closing velocity (+ = approaching, - = retreating away!)
    prev_tp = actor.get("prev_target_pos")
    if prev_tp is not None and dt > 1e-5:
        tvx = (target_x - prev_tp[0]) / dt
        tvz = (target_z - prev_tp[1]) / dt
        closing_vel = -(tvx * (dx / dist) + tvz * (dz / dist))
    else:
        closing_vel = 0.0
    actor["prev_target_pos"] = (float(target_x), float(target_z))
    actor["target_ctx"] = {
        "closing_vel": float(closing_vel),
        "target_attacking": bool(target_attacking),
    }

    # Hitstop freeze: pause animation timer while hitstop > 0
    if actor["hitstop"] > 0.0:
        actor["hitstop"] = max(0.0, actor["hitstop"] - dt)
        adt = 0.0
    else:
        adt = dt

    actor["timer"] += adt
    # Dark Souls retreat-punish: if target runs away during recovery, shorten wait so boss lunges right after them!
    cd_rate = 1.8 if (closing_vel < -0.75 and dist > 2.2) else 1.0
    actor["atk_cd"] = max(0.0, actor["atk_cd"] - adt * cd_rate)

    if actor["state"] == spec.walk_state:
        dy = (des_yaw - actor["yaw"] + np.pi) % (2.0 * np.pi) - np.pi
        actor["yaw"] += float(np.clip(dy, -spec.turn_rate * adt, spec.turn_rate * adt))
        actor["wph"] += adt * spec.walk_phase_rate
        fx, fz = dx / dist, dz / dist
        rx, rz = -fz, fx
        if dist > spec.preferred_max:
            spd = spec.walk_speed_far if dist > 3.0 else spec.walk_speed_mid
            actor["x"] += (fx * spd + rx * 0.30 * actor["strafe_dir"]) * adt
            actor["z"] += (fz * spd + rz * 0.30 * actor["strafe_dir"]) * adt
        elif dist < spec.preferred_min:
            actor["x"] -= fx * 0.85 * adt
            actor["z"] -= fz * 0.85 * adt
        else:
            actor["x"] += rx * spec.strafe_speed * actor["strafe_dir"] * adt
            actor["z"] += rz * spec.strafe_speed * actor["strafe_dir"] * adt
        actor["start_x"], actor["start_z"] = actor["x"], actor["z"]
        actor["u"] = actor["timer"] % 1.0

        # Allow reactive counter-read when target swings in close range!
        can_counter = (target_attacking and dist < 2.55 and actor["atk_cd"] <= 0.16)
        if actor["atk_cd"] <= 0.0 or can_counter:
            nxt = spec.pick_move(actor, dist, rng)
            if nxt is not None and nxt in spec.moves:
                _start_move(actor, nxt, des_yaw, rng)
    else:
        actor["u"] = float(np.clip(actor["timer"] / max(0.01, actor["dur"]), 0.0, 1.0))
        meta = spec.moves.get(actor["state"], {})
        # Grab whiff-recovery cancel: if snatch window passes empty-handed, skip hoist/chomp straight to recovery!
        if meta.get("is_grab", False) and not actor["grab_active"]:
            whiff_u = float(meta.get("grab_whiff_u", 0.38))
            recov_u = float(meta.get("grab_recov_u", 0.84))
            if whiff_u <= actor["u"] < recov_u:
                actor["timer"] = recov_u * actor["dur"]
                actor["u"] = recov_u
        trk_wins = meta.get("track_windows")
        if trk_wins is not None:
            can_trk = any(w0 <= actor["u"] < w1 for w0, w1 in trk_wins)
        else:
            can_trk = actor["u"] < float(meta.get("track_end", 0.0))
        if can_trk:
            dy = (des_yaw - actor["yaw"] + np.pi) % (2.0 * np.pi) - np.pi
            trk_spd = float(meta.get("track_speed", 3.8))
            actor["yaw"] += float(np.clip(dy, -trk_spd * adt, trk_spd * adt))

    if actor["state"] == "LAUNCHED":
        # Melee-style 3D ballistic launch + ground bounce + quick recovery!
        vx, vy, vz = actor["launch_vel"] if actor["launch_vel"] is not None else (0.0, 0.0, 0.0)
        vy -= 14.5 * adt
        actor["x"] += vx * adt
        actor["z"] += vz * adt
        actor["y"] += vy * adt
        gy = float(terrain_h_fn(actor["x"], actor["z"])) + 0.36 * spec.rig.height_scale
        if actor["y"] <= gy:
            actor["y"] = gy
            if actor["bounces"] == 0 and abs(vy) > 2.2:
                vy = 3.5
                vx *= 0.60
                vz *= 0.60
                actor["bounces"] = 1
            else:
                actor["state"] = spec.walk_state
                actor["timer"] = 0.0
                actor["launch_vel"] = None
                actor["bounces"] = 0
                actor["atk_cd"] = 0.30
                actor["poise"] = actor["max_poise"]
                actor["start_x"], actor["start_z"] = actor["x"], actor["z"]
        if actor["state"] == "LAUNCHED":
            actor["launch_vel"] = (vx, vy, vz)
            actor["u"] = min(1.0, actor["timer"] / 1.1)
            pose, py_off, _, _ = spec.eval_pose(spec.flinch_state, 0.35, 0.0, t)
            pose.rag_pitch = float(np.clip(-0.85 - actor["timer"] * 2.4, -2.2, 0.0))
            pose.rag_flail = 1.0
            actor["pose"] = pose
            actor["py_off"] = py_off
            actor["hit_bone"] = None
            actor["phase"], actor["threat_range"], actor["time_to_hit"], actor["is_heavy"] = "RECOVER", 0.0, 9.9, False
            return

    prev_hit_bone = actor["hit_bone"]
    pose, py_off, step_d, hit_bone = spec.eval_pose(actor["state"], actor["u"], actor["wph"], t)
    actor["pose"] = pose
    actor["py_off"] = py_off
    actor["hit_bone"] = hit_bone
    if prev_hit_bone is not None and hit_bone is None:
        actor["hit_done"] = False  # Enables clean multi-hit moves (e.g. SLINKY_KICK kick -> flying bite/maul!)
    if actor["state"] != spec.walk_state:
        actor["x"] = actor["start_x"] + float(np.sin(actor["yaw"])) * (step_d * sc)
        actor["z"] = actor["start_z"] + float(np.cos(actor["yaw"])) * (step_d * sc)
    actor["y"] = float(terrain_h_fn(actor["x"], actor["z"])) + py_off * spec.rig.height_scale

    # Publish generic 4-field Combat Intent so player AI needs ZERO enemy move names
    st = actor["state"]
    u = actor["u"]
    meta = spec.moves.get(st, {})
    act_win = meta.get("active")
    if st == spec.walk_state or meta.get("category") == "gap_close":
        actor["phase"], actor["threat_range"], actor["time_to_hit"], actor["is_heavy"], actor["is_unblockable"] = "NEUTRAL", 0.0, 9.9, False, False
    elif act_win is None:
        actor["phase"], actor["threat_range"], actor["time_to_hit"], actor["is_heavy"], actor["is_unblockable"] = "RECOVER", 0.0, 9.9, False, False
    else:
        a0, a1 = act_win
        actor["threat_range"] = float(meta.get("threat_range", 2.5)) * sc
        actor["is_heavy"] = bool(meta.get("is_heavy", True))
        actor["is_unblockable"] = bool(meta.get("is_grab", False) or meta.get("is_unblockable", False))
        if u < a0:
            actor["phase"] = "WINDUP"
            actor["time_to_hit"] = max(0.0, (a0 - u) * actor["dur"])
        elif u <= a1:
            actor["phase"] = "ACTIVE"
            actor["time_to_hit"] = 0.0
        else:
            actor["phase"] = "RECOVER"
            actor["time_to_hit"] = 9.9
            actor["is_unblockable"] = False

    # Whiffed grab ends early after snatch attempt (u >= 0.44) so player can punish!
    if meta.get("is_grab", False) and not actor["grab_active"] and u >= 0.44 and actor["hitstop"] <= 0.0:
        actor["state"] = spec.walk_state
        actor["timer"] = 0.0
        actor["start_x"], actor["start_z"] = actor["x"], actor["z"]
        actor["atk_cd"] = 0.35
        return

    # Declarative combo / conditional chain handoffs (e.g. HAM_DASH -> HAM_BITE, TURKEY_HOOK -> 2 -> 3)
    if actor["hitstop"] <= 0.0 and st != spec.walk_state:
        chained = False
        for ch in meta.get("chains", ()):
            if u >= ch["at_u"] and dist < ch["max_dist"]:
                if ch.get("prob", 1.0) >= 1.0 or rng.random() < ch["prob"]:
                    nxt_m = ch["next"]
                    if nxt_m in spec.moves and spec.moves[nxt_m].get("enabled", True):
                        actor["state"] = nxt_m
                        actor["timer"] = 0.0
                        actor["u"] = 0.0
                        actor["dur"] = float(spec.moves[nxt_m]["dur"])
                        actor["start_x"], actor["start_z"] = actor["x"], actor["z"]
                        actor["hit_done"] = False
                        chained = True
                        break
        if not chained and actor["timer"] >= actor["dur"]:
            was_flinch = (st == spec.flinch_state)
            end_cd = meta.get("end_cd")
            actor["state"] = spec.walk_state
            actor["u"] = 0.0
            actor["timer"] = 0.0
            actor["grab_active"] = False
            actor["start_x"], actor["start_z"] = actor["x"], actor["z"]
            if end_cd is not None:
                actor["atk_cd"] = float(end_cd)
            elif was_flinch:
                actor["atk_cd"] = 0.36
                actor["poise"] = actor["max_poise"]
            else:
                actor["atk_cd"] = float(rng.uniform(0.32, 0.58))


def render_and_collide_actor(
    actor: dict,
    frame_idx: int,
    t: float,
    draw_fn: Callable,
    shadow_mesh,
    terrain_h_fn: Callable[[float, float], float],
    rng,
    show_player: bool,
    tj: Optional[dict],
    player_can_hit: bool,
    player_is_heavy: bool,
    player_dmg: int,
    player_poise_dmg: float,
    prev_blade_base: Optional[np.ndarray],
    prev_blade_tip: Optional[np.ndarray],
    player_vulnerable: bool,
    player_pos: Tuple[float, float],
    blood_puffs: list,
    dust_puffs: list,
    player_is_launcher: bool = False,
    player_guarding: bool = False,
    player_parrying: bool = False,
) -> dict:
    """Evaluates skeleton, draws shadow + actor, runs exact 3D swept capsule combat, guard/parry, launchers & grabs."""
    out = {
        "actor_hit": False, "player_hit": False, "player_hit_heavy": False,
        "player_blocked": False, "player_parried": False, "player_launched": False,
        "player_grabbed": False, "grab_pos": None, "grab_release": False, "grab_tick_dmg": 0.0,
        "player_dmg": 0.0, "player_stam_dmg": 0.0, "hit_pt": None,
        "cam_shake": 0.0, "teehee_hitstop": 0.0,
    }
    if actor["pose"] is None:
        return out

    spec: ActorSpec = actor["spec"]
    sc = spec.rig.root_scale
    meta = spec.moves.get(actor["state"], {})

    # Dramatic Dark Souls / Smash KO Dying Collapse & Dissolution (camera stays focused here!)
    if actor.get("dying", False):
        du = float(np.clip(actor.get("death_t", 0.0) / max(0.01, actor.get("death_dur", 1.40)), 0.0, 1.0))
        fall = min(1.0, du / 0.52) ** 1.35
        dp = Pose()
        dp.pelvis_pitch = -1.48 * fall
        dp.rag_roll = float(np.sin(du * 9.0)) * 0.14 * (1.0 - du)
        dp.arm_r = ArmPose(mode="fk", swing=-0.85 * fall, yaw=0.55, roll=0.75 * fall, elbow=0.35)
        dp.arm_l = ArmPose(mode="fk", swing=-0.85 * fall, yaw=-0.55, roll=-0.75 * fall, elbow=0.35)
        dp.leg_l_ang, dp.leg_r_ang = 0.35 * fall, -0.25 * fall
        dp.knee_l_ang, dp.knee_r_ang = 0.25 * fall, 0.35 * fall
        gnd_y = float(terrain_h_fn(actor["x"], actor["z"]))
        dy_pos = gnd_y + max(0.10, (1.0 - fall) * 0.45 * spec.rig.height_scale + 0.12)
        fade = 1.0 if du < 0.55 else max(0.0, 1.0 - (du - 0.55) / 0.45)
        em_d = 1.35 * (1.0 - du) + (0.65 if du >= 0.55 else 0.0)
        jx_d = float(np.sin(frame_idx * 3.1) * 0.045 * (1.0 - fall))
        jz_d = float(np.cos(frame_idx * 3.7) * 0.045 * (1.0 - fall))
        if fade > 0.02:
            draw_fn(
                shadow_mesh,
                mat4_translate(actor["x"], gnd_y + 0.03, actor["z"])
                @ mat4_scale(spec.shadow_radius * sc * (0.6 + 0.4 * fade), 1.0, spec.shadow_radius * sc * (0.6 + 0.4 * fade)),
                alpha=fade * 0.85,
            )
            aj_d = eval_skeleton(dp, spec.rig, actor["x"] + jx_d, dy_pos, actor["z"] + jz_d, actor["yaw"], terrain_h_fn=terrain_h_fn)
            def _fade_draw(mesh, model, emissive=0.0, alpha=1.0, **kw):
                draw_fn(mesh, model, emissive=emissive, alpha=alpha * fade, **kw)
            try:
                spec.draw_actor(_fade_draw, aj_d, actor["meshes"], dp, emissive=em_d, t=t, actor=actor)
            except TypeError:
                spec.draw_actor(_fade_draw, aj_d, actor["meshes"], dp, emissive=em_d, t=t)
        if du >= 0.35 and (frame_idx % 2 == 0):
            for _ in range(2):
                dust_puffs.append({
                    "pos": np.array([actor["x"] + float(rng.uniform(-0.55, 0.55)), gnd_y + float(rng.uniform(0.15, 0.85)), actor["z"] + float(rng.uniform(-0.55, 0.55))], dtype=np.float32),
                    "vel": np.array([float(rng.uniform(-0.8, 0.8)), float(rng.uniform(1.4, 3.2)), float(rng.uniform(-0.8, 0.8))], dtype=np.float32),
                    "age": 0.0, "life": 0.58,
                })
        return out

    # High-frequency hitstop micro-jitter when actor is the victim
    jx = float(np.sin(frame_idx * 2.4) * 0.035) if (actor["hitstop"] > 0.0 and actor["emissive"] > 0.1) else 0.0
    jz = float(np.cos(frame_idx * 2.9) * 0.035) if (actor["hitstop"] > 0.0 and actor["emissive"] > 0.1) else 0.0

    draw_fn(
        shadow_mesh,
        mat4_translate(actor["x"], terrain_h_fn(actor["x"], actor["z"]) + 0.03, actor["z"])
        @ mat4_scale(spec.shadow_radius * sc, 1.0, spec.shadow_radius * sc),
    )
    aj = eval_skeleton(actor["pose"], spec.rig, actor["x"] + jx, actor["y"], actor["z"] + jz, actor["yaw"], terrain_h_fn=terrain_h_fn)

    # 1. Player weapon 3D swept capsule vs actor body capsule
    if show_player and tj is not None and player_can_hit and not actor["grab_active"]:
        b_base = socket_world_pos(tj, "weapon_r_raw", (0.0, 0.28, 0.0))
        b_tip  = socket_world_pos(tj, "weapon_r_raw", (0.0, 1.96, 0.0))
        ap0    = socket_world_pos(aj, "pelvis")
        ap1    = socket_world_pos(aj, "head").copy()
        # Ensure short action-chibi enemies (Mr. Minion, Mr. Big) can be hit cleanly by horizontal greatsword swings!
        ap1[1] = max(float(ap1[1]), float(ap0[1]) + 0.92)
        hit_ok, hit_pt = swept_capsule_hit(
            b_base, b_tip, ap0, ap1,
            0.16 + max(0.28, spec.body_capsule_radius * sc),
            prev_blade_base, prev_blade_tip,
        )
        if hit_ok:
            actor["hp"] = max(0 if actor.get("allow_death", False) else 20, actor["hp"] - player_dmg)
            _poise_mult = 0.35 if (meta.get("hyper_armor", False) and actor["u"] >= 0.22) else 1.0
            actor["poise"] -= player_poise_dmg * _poise_mult
            actor["emissive"] = 0.95
            actor["hitstop"] = 0.16 if player_is_heavy else 0.10
            out["actor_hit"] = True
            out["cam_shake"] = max(out["cam_shake"], 0.24 if player_is_heavy else 0.14)
            out["teehee_hitstop"] = max(out["teehee_hitstop"], 0.14 if player_is_heavy else 0.09)
            for _ in range(9 if player_is_heavy else 6):
                blood_puffs.append({
                    "pos": hit_pt.copy() + np.array([float(rng.uniform(-0.18, 0.18)), float(rng.uniform(-0.15, 0.15)), float(rng.uniform(-0.18, 0.18))], dtype=np.float32),
                    "vel": np.array([float(rng.uniform(-2.2, 2.2)), float(rng.uniform(0.8, 2.4)), float(rng.uniform(-2.2, 2.2))], dtype=np.float32),
                    "age": 0.0, "life": 0.50,
                })
            if actor["poise"] <= 0.0:
                if player_is_launcher:
                    # Melee-style upward launcher on boss!
                    kx = actor["x"] - player_pos[0]
                    kz = actor["z"] - player_pos[1]
                    kd = float(np.hypot(kx, kz)) + 1e-6
                    actor["state"] = "LAUNCHED"
                    actor["timer"] = 0.0
                    actor["launch_vel"] = ((kx / kd) * 3.4, 5.8, (kz / kd) * 3.4)
                    actor["bounces"] = 0
                    actor["poise"] = actor["max_poise"]
                else:
                    actor["state"] = spec.flinch_state
                    actor["timer"] = 0.0
                    actor["dur"] = float(spec.moves.get(spec.flinch_state, {}).get("dur", 0.58))
                    actor["start_x"], actor["start_z"] = actor["x"], actor["z"]
                    actor["yaw"] = float(np.arctan2(player_pos[0] - actor["x"], player_pos[1] - actor["z"]))
                    actor["poise"] = actor["max_poise"]

    # 2. Active Grab Tracking (synchronized 2-skeleton hold -> chomp ticks -> yeet release!)
    if actor["grab_active"]:
        hr_p = socket_world_pos(aj, "hand_r")
        hd_p = socket_world_pos(aj, "head")
        g_pos = hr_p * 0.65 + hd_p * 0.35
        actor["grab_socket_pos"] = g_pos
        out["grab_pos"] = g_pos
        u_g = actor["u"]
        if (0.44 < u_g < 0.48) or (0.62 < u_g < 0.66):
            out["grab_tick_dmg"] = 9.0
            out["cam_shake"] = max(out["cam_shake"], 0.22)
            for _ in range(4):
                blood_puffs.append({
                    "pos": g_pos.copy() + np.array([float(rng.uniform(-0.15, 0.15)), float(rng.uniform(-0.12, 0.12)), float(rng.uniform(-0.15, 0.15))], dtype=np.float32),
                    "vel": np.array([float(rng.uniform(-2.0, 2.0)), float(rng.uniform(0.8, 2.2)), float(rng.uniform(-2.0, 2.0))], dtype=np.float32),
                    "age": 0.0, "life": 0.45,
                })
        if u_g >= 0.76:
            actor["grab_active"] = False
            out["grab_release"] = True

    # 3. Actor active limb/weapon 3D swept capsule vs player body capsule
    h_bone = actor["hit_bone"]
    if show_player and tj is not None and h_bone is not None and not actor["hit_done"] and actor["hitstop"] <= 0.0 and not actor["grab_active"]:
        _cap = spec.hit_capsules.get(h_bone, ("elbow_r", "hand_r", 0.18))
        if len(_cap) == 5:
            ba, off_a, bb, off_b, rad = _cap
            la = socket_world_pos(aj, ba, off_a)
            lb = socket_world_pos(aj, bb, off_b)
        else:
            ba, bb, rad = _cap
            la = socket_world_pos(aj, ba)
            lb = socket_world_pos(aj, bb)
        tp0 = socket_world_pos(tj, "pelvis")
        tp1 = socket_world_pos(tj, "head")
        hb_ok, hb_pt = swept_capsule_hit(la, lb, tp0, tp1, rad * sc + 0.28, actor["prev_limb_a"], actor["prev_limb_b"])
        actor["prev_limb_a"], actor["prev_limb_b"] = la.copy(), lb.copy()
        if hb_ok:
            is_hvy = bool(actor["is_heavy"])
            base_dmg = float(meta.get("dmg", 16 if is_hvy else 9))
            out["hit_pt"] = hb_pt.copy()
            if meta.get("is_grab", False):
                # Grabs beat GUARD! Only dodges/i-frames avoid them!
                if player_vulnerable or player_guarding:
                    actor["hit_done"] = True
                    actor["grab_active"] = True
                    out["player_grabbed"] = True
                    out["grab_pos"] = socket_world_pos(aj, "hand_r")
                    out["cam_shake"] = max(out["cam_shake"], 0.24)
            elif player_parrying:
                # SEKIRO / DARK SOULS JUST-GUARD GREATSWORD PARRY!
                actor["hit_done"] = True
                actor["hitstop"] = 0.16
                actor["emissive"] = 0.85
                actor["state"] = spec.flinch_state
                actor["timer"] = 0.0
                actor["dur"] = 0.72
                actor["start_x"], actor["start_z"] = actor["x"], actor["z"]
                out["player_parried"] = True
                out["player_stam_dmg"] = 10.0
                out["cam_shake"] = max(out["cam_shake"], 0.28)
                out["teehee_hitstop"] = 0.14
            elif player_guarding:
                # DARK SOULS 2H GREATSWORD BLOCK: 25% chip damage + stamina drain + clank sparks!
                actor["hit_done"] = True
                actor["hitstop"] = 0.10
                out["player_blocked"] = True
                out["player_hit_heavy"] = is_hvy
                out["player_dmg"] = round(base_dmg * 0.25, 1)
                out["player_stam_dmg"] = 36.0 if is_hvy else 22.0
                out["cam_shake"] = max(out["cam_shake"], 0.18 if is_hvy else 0.11)
                out["teehee_hitstop"] = 0.10
            elif player_vulnerable:
                actor["hit_done"] = True
                actor["hitstop"] = 0.14 if is_hvy else 0.09
                out["player_hit"] = True
                out["player_hit_heavy"] = is_hvy
                out["player_launched"] = bool(meta.get("launcher", False))
                out["player_dmg"] = base_dmg
                out["cam_shake"] = max(out["cam_shake"], 0.30 if is_hvy else 0.16)
                out["teehee_hitstop"] = max(out["teehee_hitstop"], 0.16 if is_hvy else 0.10)
                for _ in range(9 if is_hvy else 5):
                    blood_puffs.append({
                        "pos": hb_pt.copy() + np.array([float(rng.uniform(-0.18, 0.18)), float(rng.uniform(-0.15, 0.15)), float(rng.uniform(-0.18, 0.18))], dtype=np.float32),
                        "vel": np.array([float(rng.uniform(-2.2, 2.2)), float(rng.uniform(0.9, 2.5)), float(rng.uniform(-2.2, 2.2))], dtype=np.float32),
                        "age": 0.0, "life": 0.48,
                    })
    else:
        actor["prev_limb_a"], actor["prev_limb_b"] = None, None

    # 4. Draw actor meshes & declarative ground-impact dust VFX
    try:
        spec.draw_actor(draw_fn, aj, actor["meshes"], actor["pose"], emissive=actor["emissive"], t=t, actor=actor)
    except TypeError:
        spec.draw_actor(draw_fn, aj, actor["meshes"], actor["pose"], emissive=actor["emissive"], t=t)
    u = actor["u"]
    for ev in meta.get("dust_events", ()):
        if ev["u0"] < u < ev["u1"]:
            if ev.get("shake", 0.0) > 0.0:
                out["cam_shake"] = max(out["cam_shake"], float(ev["shake"]))
            hp = socket_world_pos(aj, ev["socket"])
            sp = float(ev.get("spread", 0.18))
            vx = float(ev.get("vx", 1.6))
            vy0, vy1 = ev.get("vy", (0.5, 1.3))
            for _ in range(int(ev.get("count", 2))):
                dust_puffs.append({
                    "pos": np.array([hp[0] + float(rng.uniform(-sp, sp)), terrain_h_fn(hp[0], hp[2]) + 0.10, hp[2] + float(rng.uniform(-sp, sp))], dtype=np.float32),
                    "vel": np.array([float(rng.uniform(-vx, vx)), float(rng.uniform(vy0, vy1)), float(rng.uniform(-vx, vx))], dtype=np.float32),
                    "age": 0.0, "life": float(ev.get("life", 0.48)),
                })

    return out
