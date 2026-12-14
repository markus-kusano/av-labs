#!/usr/bin/env python3
"""
Stage 7D (720p):
- 10 Frutiger Metro Humanoid Ragdolls of all different sizes (0.42x to 1.45x)
  flying violently via 3D vortex + ricochet physics
- ~460 Mr. Teehee face-flakes of varied sizes flying everywhere
- Exploding Gas Bursts that coalesce into Mr. Teehee's head and vanish
- Toned-down, rich volumetric light & god rays (no blown-out highlights)
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image
import moderngl

WAV_PATH = "/home/antigravity/labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/labs/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/labs/out/stage7d_frutiger_chaos.mp4"

WIDTH, HEIGHT = 1280, 720
FPS = 30
BPM = 128.0


def analyze_audio(wav_path: str, fps: int):
    sr, data = wavfile.read(wav_path)
    mono = data.mean(axis=1) if data.ndim > 1 else data.astype(np.float64)
    mono = mono / (np.max(np.abs(mono)) + 1e-9)

    duration = len(mono) / sr
    num_frames = int(np.floor(duration * fps))
    win_size = 2048
    freqs = np.fft.rfftfreq(win_size, 1.0 / sr)
    window = np.hanning(win_size)

    low_raw = np.zeros(num_frames)
    mid_raw = np.zeros(num_frames)
    high_raw = np.zeros(num_frames)

    low_mask = (freqs >= 25) & (freqs <= 125)
    mid_mask = (freqs >= 220) & (freqs <= 1200)
    high_mask = (freqs >= 1400) & (freqs <= 5500)

    for i in range(num_frames):
        center = int((i / fps) * sr)
        start = max(0, center - win_size // 2)
        chunk = mono[start : start + win_size]
        if len(chunk) < win_size:
            chunk = np.pad(chunk, (0, win_size - len(chunk)))
        spec = np.abs(np.fft.rfft(chunk * window))
        low_raw[i] = np.sqrt(np.mean(spec[low_mask] ** 2))
        mid_raw[i] = np.sqrt(np.mean(spec[mid_mask] ** 2))
        high_raw[i] = np.sqrt(np.mean(spec[high_mask] ** 2))

    def smooth_norm(arr, attack=0.65, release=0.22):
        arr = arr / (np.percentile(arr, 98) + 1e-9)
        arr = np.clip(arr, 0.0, 1.2)
        out = np.zeros_like(arr)
        val = 0.0
        for idx, x in enumerate(arr):
            coeff = attack if x > val else release
            val = val + coeff * (x - val)
            out[idx] = val
        return np.clip(out, 0.0, 1.0)

    return (
        num_frames,
        smooth_norm(low_raw, 0.80, 0.28),
        smooth_norm(mid_raw, 0.45, 0.18),
        smooth_norm(high_raw, 0.88, 0.32),
    )


def perspective_matrix(fov_deg: float, aspect: float, near: float, far: float) -> np.ndarray:
    f = 1.0 / np.tan(np.radians(fov_deg) / 2.0)
    m = np.zeros((4, 4), dtype="f4")
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = (2.0 * far * near) / (near - far)
    m[3, 2] = -1.0
    return m


BONES = [
    (0, 1, 0.26), (1, 2, 0.56),
    (1, 3, 0.24), (1, 4, 0.24),
    (3, 5, 0.31), (4, 6, 0.31),
    (5, 7, 0.28), (6, 8, 0.28),
    (2, 9, 0.40), (2, 10, 0.40),
    (9, 11, 0.39), (10, 12, 0.39),
    (3, 4, 0.42), (9, 10, 0.28),
    (3, 2, 0.60), (4, 2, 0.60),
]

LIMB_CAPSULES = [
    (0, 1, 0.065, 0.075),
    (3, 5, 0.085, 0.065),
    (4, 6, 0.085, 0.065),
    (5, 7, 0.062, 0.042),
    (6, 8, 0.062, 0.042),
    (2, 9, 0.105, 0.078),
    (2, 10, 0.105, 0.078),
    (9, 11, 0.075, 0.048),
    (10, 12, 0.075, 0.048),
]


class RagdollSim:
    def __init__(self, count: int = 10, seed: int = 23):
        self.rng = np.random.default_rng(seed)
        self.count = count
        self.n_joints = 13
        # Varied sizes from tiny (0.42x) to giant (1.45x)
        self.scales = np.array([0.42, 0.55, 0.65, 0.75, 0.85, 0.95, 1.05, 1.15, 1.30, 1.45], dtype="f4")
        self.rng.shuffle(self.scales)

        self.pos = np.zeros((count, self.n_joints, 3), dtype="f4")
        self.prev = np.zeros((count, self.n_joints, 3), dtype="f4")

        base_offsets = np.array([
            [0.0,  0.82, 0.0],
            [0.0,  0.56, 0.0],
            [0.0,  0.00, 0.0],
            [-0.24, 0.52, 0.0],
            [ 0.24, 0.52, 0.0],
            [-0.46, 0.28, 0.06],
            [ 0.46, 0.28,-0.06],
            [-0.62, 0.02, 0.12],
            [ 0.62, 0.02,-0.12],
            [-0.17,-0.38, 0.06],
            [ 0.17,-0.38,-0.06],
            [-0.19,-0.76, 0.0],
            [ 0.19,-0.76, 0.0],
        ], dtype="f4")

        for i in range(count):
            center = np.array([
                self.rng.uniform(-2.6, 2.6),
                self.rng.uniform(-1.1, 1.1),
                self.rng.uniform(-1.1, 0.8),
            ], dtype="f4")
            self.pos[i] = base_offsets * self.scales[i] + center
            self.prev[i] = self.pos[i] - self.rng.normal(0, 0.04, size=(self.n_joints, 3)).astype("f4")

    def step(self, dt: float, t: float, low: float, high: float):
        vel = (self.pos - self.prev) * 0.992
        self.prev = self.pos.copy()

        vortex = np.array([
            np.sin(t * 2.3) * 2.2,
            np.cos(t * 3.1) * 1.15,
            np.sin(t * 1.7) * 0.85,
        ], dtype="f4")

        to_vortex = vortex[None, None, :] - self.pos
        dist_v = np.linalg.norm(to_vortex, axis=2, keepdims=True) + 0.25
        dir_v = to_vortex / dist_v

        up_axis = np.array([0.2, 1.0, 0.3], dtype="f4")
        up_axis /= np.linalg.norm(up_axis)
        swirl = np.cross(dir_v, up_axis[None, None, :])

        radial_strength = 18.0 - 54.0 * low - 30.0 * high
        swirl_strength = 28.0 + 50.0 * high + 22.0 * low
        acc = dir_v * radial_strength + swirl * swirl_strength

        limb_mult = np.array([1.0, 0.8, 0.8, 1.0, 1.0, 1.4, 1.4, 2.2, 2.2, 1.4, 1.4, 2.2, 2.2], dtype="f4")
        turb = np.stack([
            np.sin(self.pos[:, :, 1] * 3.7 + t * 9.5),
            np.cos(self.pos[:, :, 0] * 3.3 - t * 8.2),
            np.sin(self.pos[:, :, 2] * 4.1 + t * 7.4),
        ], axis=2).astype("f4") * (16.0 + 40.0 * high) * limb_mult[None, :, None]

        if high > 0.56:
            burst = self.rng.normal(0.0, 58.0 * high, size=(self.count, 1, 3)).astype("f4")
            acc += burst * limb_mult[None, :, None]

        self.pos += vel + (acc + turb) * (dt * dt)

        step_delta = self.pos - self.prev
        speed = np.linalg.norm(step_delta, axis=2, keepdims=True)
        max_spd = 0.34
        too_fast = speed > max_spd
        if np.any(too_fast):
            step_delta = np.where(too_fast, step_delta * (max_spd / (speed + 1e-6)), step_delta)
            self.pos = self.prev + step_delta

        bounds_min = np.array([-3.1, -1.60, -1.6], dtype="f4")
        bounds_max = np.array([ 3.1,  1.65,  1.1], dtype="f4")

        for _ in range(7):
            for a, b, rest in BONES:
                scaled_rest = rest * self.scales[:, None]
                d = self.pos[:, b] - self.pos[:, a]
                dist = np.linalg.norm(d, axis=1, keepdims=True) + 1e-6
                diff = (dist - scaled_rest) / dist * 0.5
                self.pos[:, a] += d * diff
                self.pos[:, b] -= d * diff

        for axis in range(3):
            hit_min = self.pos[:, :, axis] < bounds_min[axis]
            if np.any(hit_min):
                overshoot = bounds_min[axis] - self.pos[:, :, axis]
                self.pos[:, :, axis] = np.where(hit_min, bounds_min[axis] + overshoot * 0.85, self.pos[:, :, axis])
                self.prev[:, :, axis] = np.where(hit_min, self.pos[:, :, axis] + (self.pos[:, :, axis] - self.prev[:, :, axis]) * 0.85, self.prev[:, :, axis])

            hit_max = self.pos[:, :, axis] > bounds_max[axis]
            if np.any(hit_max):
                overshoot = self.pos[:, :, axis] - bounds_max[axis]
                self.pos[:, :, axis] = np.where(hit_max, bounds_max[axis] - overshoot * 0.85, self.pos[:, :, axis])
                self.prev[:, :, axis] = np.where(hit_max, self.pos[:, :, axis] + (self.pos[:, :, axis] - self.prev[:, :, axis]) * 0.85, self.prev[:, :, axis])


class HairSim:
    def __init__(self, n_strands: int = 140, n_segs: int = 14, seg_len: float = 0.115):
        self.rng = np.random.default_rng(99)
        self.n_strands = n_strands
        self.n_segs = n_segs
        self.seg_len = seg_len

        angles = np.linspace(-0.35 * np.pi, 1.35 * np.pi, n_strands) + self.rng.uniform(-0.04, 0.04, n_strands)
        radii = self.rng.uniform(0.36, 0.58, size=n_strands)
        self.anchors = np.stack([
            np.cos(angles) * radii,
            np.sin(angles) * radii + 0.14,
            self.rng.uniform(-0.22, 0.12, size=n_strands),
        ], axis=1).astype("f4")

        self.pos = np.zeros((n_strands, n_segs, 3), dtype="f4")
        for s in range(n_segs):
            out_dir = np.stack([np.cos(angles) * 0.04, np.full(n_strands, -0.09), np.zeros(n_strands)], axis=1).astype("f4")
            self.pos[:, s] = self.anchors + out_dir * s
        self.prev = self.pos.copy()

    def step(self, dt: float, t: float, head_offset: np.ndarray, low: float, high: float):
        vel = (self.pos - self.prev) * 0.955
        self.prev = self.pos.copy()

        wind_x = np.sin(self.pos[:, :, 1] * 2.8 + t * 2.9) * (2.6 + 9.5 * high)
        wind_z = np.cos(self.pos[:, :, 0] * 2.4 - t * 2.3) * (1.8 + 6.5 * high)
        grav_y = -2.2 + 3.5 * low

        acc = np.stack([wind_x, np.full_like(wind_x, grav_y), wind_z], axis=2).astype("f4")
        self.pos += vel + acc * (dt * dt)

        target_anchors = self.anchors + head_offset
        for _ in range(5):
            self.pos[:, 0] = target_anchors
            for s in range(self.n_segs - 1):
                d = self.pos[:, s + 1] - self.pos[:, s]
                dist = np.linalg.norm(d, axis=1, keepdims=True) + 1e-6
                diff = (dist - self.seg_len) / dist
                if s == 0:
                    self.pos[:, s + 1] -= d * diff
                else:
                    self.pos[:, s] += d * (diff * 0.5)
                    self.pos[:, s + 1] -= d * (diff * 0.5)


class SnowSim:
    def __init__(self, count: int = 1100):
        self.rng = np.random.default_rng(2026)
        self.count = count
        self.pos = np.column_stack([
            self.rng.uniform(-4.5, 4.5, count),
            self.rng.uniform(-2.4, 2.6, count),
            self.rng.uniform(-3.5, 1.6, count),
        ]).astype("f4")
        self.speed = self.rng.uniform(0.55, 1.55, count).astype("f4")
        self.phase = self.rng.uniform(0, 2 * np.pi, count).astype("f4")
        # 42% Mr. Teehee pictures flying around everywhere!
        self.is_face = (self.rng.random(count) < 0.42)
        self.face_sizes = self.rng.uniform(0.11, 0.34, count).astype("f4")

    def step(self, dt: float, t: float, low: float, high: float):
        self.pos[:, 1] -= (self.speed - 1.8 * low) * dt
        self.pos[:, 0] += np.sin(t * 2.1 + self.phase) * (0.65 + 2.2 * high) * dt
        self.pos[:, 2] += np.cos(t * 1.6 + self.phase) * (0.45 + 1.4 * high) * dt

        self.pos[self.pos[:, 1] < -2.4, 1] = 2.6
        self.pos[self.pos[:, 1] > 2.7, 1] = -2.3


# --- EXPLODING GAS BURSTS THAT COALESCE INTO MR. TEEHEE'S HEAD & VANISH ---
class GasBurstSim:
    def __init__(self, png_path: str, n_per_burst: int = 180):
        self.rng = np.random.default_rng(777)
        self.n_per_burst = n_per_burst

        # Extract valid pixels from bern-smalllest.png to sample face target coordinates
        im = Image.open(png_path).convert("RGBA")
        arr = np.asarray(im, dtype="f4") / 255.0
        h, w, _ = arr.shape
        ys, xs = np.where(arr[:, :, 3] > 0.25)
        self.valid_xy = np.stack([
            (xs / w - 0.5) * (w / h),
            -(ys / h - 0.5),
        ], axis=1).astype("f4")
        self.valid_rgb = arr[ys, xs, :3]
        self.bursts = [] # list of dicts
        self.last_spawn = -2.0

    def spawn_burst(self, t: float):
        idx = self.rng.integers(0, len(self.valid_xy), size=self.n_per_burst)
        center = np.array([
            self.rng.uniform(-2.2, 2.2),
            self.rng.uniform(-0.9, 1.0),
            self.rng.uniform(-0.8, 0.5),
        ], dtype="f4")
        scale = self.rng.uniform(0.9, 1.55)
        targets = center[None, :] + np.column_stack([
            self.valid_xy[idx, 0] * scale,
            self.valid_xy[idx, 1] * scale,
            self.rng.uniform(-0.04, 0.04, size=self.n_per_burst),
        ]).astype("f4")

        # Initial explosion velocities outward from center
        dirs = self.rng.normal(0.0, 1.0, size=(self.n_per_burst, 3)).astype("f4")
        dirs /= (np.linalg.norm(dirs, axis=1, keepdims=True) + 1e-6)
        speeds = self.rng.uniform(1.6, 3.6, size=(self.n_per_burst, 1)).astype("f4")

        # Tint gas puffs in Frutiger orange & blue mixed with face color
        tint = np.where(
            self.rng.random((self.n_per_burst, 1)) < 0.5,
            np.array([[1.0, 0.45, 0.05]], dtype="f4"),
            np.array([[0.05, 0.72, 1.0]], dtype="f4"),
        )
        cols = np.clip(self.valid_rgb[idx] * 0.65 + tint * 0.45, 0.0, 1.0)

        self.bursts.append({
            "t0": t,
            "dur": 2.4,
            "pos": np.tile(center, (self.n_per_burst, 1)),
            "vel": dirs * speeds,
            "targets": targets,
            "cols": cols,
        })
        self.last_spawn = t

    def step(self, dt: float, t: float, low: float):
        if (t - self.last_spawn > 1.55) or (low > 0.72 and t - self.last_spawn > 0.9):
            if len(self.bursts) < 4:
                self.spawn_burst(t)

        alive = []
        for b in self.bursts:
            age = (t - b["t0"]) / b["dur"]
            if age >= 1.0:
                continue
            if age < 0.32:
                # Phase 1: Explosive outward gas burst
                b["pos"] += b["vel"] * dt
                b["vel"] *= 0.94
            elif age < 0.76:
                # Phase 2: Swirling pull coalescing into Mr. Teehee's head
                pull = (b["targets"] - b["pos"]) * (6.5 * dt)
                b["pos"] += pull + b["vel"] * (dt * 0.25)
                b["vel"] *= 0.85
            else:
                # Phase 3: Hold briefly & drift apart as it vanishes
                b["pos"] += (b["targets"] - b["pos"]) * (3.0 * dt)
            alive.append(b)
        self.bursts = alive

    def get_quad_data(self, t: float):
        if not self.bursts:
            return None, None, None
        pts, szs, cols = [], [], []
        for b in self.bursts:
            age = (t - b["t0"]) / b["dur"]
            # Fade in quickly, hold during coalescence, vanish cleanly in [0.76, 1.0]
            alpha = np.clip(age / 0.10, 0.0, 1.0) * (1.0 - np.clip((age - 0.72) / 0.28, 0.0, 1.0))
            # Gas puffs are big & cloudy during explosion, tighter & sharper when coalesced into face
            size = 0.26 * (1.0 - 0.58 * np.clip((age - 0.25) / 0.45, 0.0, 1.0))
            n = len(b["pos"])
            pts.append(b["pos"])
            szs.append(np.full(n, size, dtype="f4"))
            c = np.column_stack([b["cols"], np.full(n, 0.65 * alpha, dtype="f4")])
            cols.append(c)
        return np.vstack(pts), np.concatenate(szs), np.vstack(cols)


# --- TONED-DOWN FRUTIGER METRO SHADERS ---
GAS_FRAG = """
#version 330
uniform vec2 u_resolution;
uniform float u_time;
uniform float u_low;
uniform float u_mid;
uniform float u_high;
out vec4 fragColor;

float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(
        mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
        mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
        u.y
    );
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    mat2 rot = mat2(0.8, 0.6, -0.6, 0.8);
    for (int i = 0; i < 5; i++) {
        v += a * noise(p);
        p = rot * p * 2.05;
        a *= 0.5;
    }
    return v;
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / u_resolution.y;
    vec2 q = vec2(fbm(uv * 2.2 + u_time * 0.09), fbm(uv * 2.2 + vec2(5.2, 1.3) - u_time * 0.07));
    float f = fbm(uv * 2.6 + q * (1.2 + 0.8 * u_high) + vec2(u_time * 0.05));

    vec3 colNavy   = vec3(0.008, 0.028, 0.085);
    vec3 colBlue   = vec3(0.00, 0.42, 0.78);
    vec3 colOrange = vec3(0.82, 0.30, 0.02);

    vec3 col = mix(colNavy, colBlue, smoothstep(0.24, 0.75, f) * (0.55 + 0.50 * u_mid));
    col = mix(col, colOrange, smoothstep(0.46, 0.90, q.x) * (0.42 + 0.55 * u_high));

    // Toned-down central light core (no blown-out white)
    float lightDist = length(uv - vec2(0.0, 0.12));
    float sun = exp(-lightDist * (4.2 - 0.8 * u_low));
    col += mix(vec3(0.10, 0.62, 0.85), vec3(0.95, 0.45, 0.05), 0.45 + 0.4 * u_high) * sun * (0.30 + 0.32 * u_low);

    fragColor = vec4(col, 1.0);
}
"""

MESH_3D_VERT = """
#version 330
in vec3 in_pos;
in vec2 in_uv;
in vec4 in_col;
uniform mat4 u_mvp;
out vec2 v_uv;
out vec4 v_col;
void main() {
    gl_Position = u_mvp * vec4(in_pos, 1.0);
    v_uv = in_uv;
    v_col = in_col;
}
"""

MESH_3D_FRAG = """
#version 330
uniform sampler2D u_tex;
uniform int u_mode;
in vec2 v_uv;
in vec4 v_col;
out vec4 fragColor;
void main() {
    if (u_mode == 1) {
        vec4 t = texture(u_tex, v_uv);
        if (t.a < 0.08) discard;
        fragColor = vec4(t.rgb * v_col.rgb, t.a * v_col.a);
    } else if (u_mode == 0) {
        float d = length(v_uv - 0.5) * 2.0;
        float a = smoothstep(1.0, 0.10, d) * v_col.a;
        if (a < 0.015) discard;
        fragColor = vec4(v_col.rgb, a);
    } else {
        float profile = sin(v_uv.x * 3.14159265);
        vec3 shaded = v_col.rgb * (0.45 + 0.70 * profile);
        fragColor = vec4(shaded, v_col.a * smoothstep(0.0, 0.18, profile));
    }
}
"""

GODRAY_FRAG = """
#version 330
uniform sampler2D u_scene;
uniform vec2 u_resolution;
uniform float u_low;
uniform float u_high;
out vec4 fragColor;

void main() {
    vec2 uv = gl_FragCoord.xy / u_resolution;
    vec2 lightPos = vec2(0.5, 0.56);

    vec2 delta = (uv - lightPos) * (1.0 / 24.0) * 0.80;
    vec2 sampleUV = uv;
    float illumDecay = 1.0;
    vec3 rays = vec3(0.0);

    for (int i = 0; i < 24; i++) {
        sampleUV -= delta;
        vec3 s = texture(u_scene, clamp(sampleUV, 0.0, 1.0)).rgb;
        rays += s * illumDecay * 0.022;
        illumDecay *= 0.93;
    }

    vec3 base = texture(u_scene, uv).rgb * 0.88;
    vec3 col = base + rays * (0.28 + 0.30 * u_low + 0.20 * u_high);

    vec2 c = uv - 0.5;
    col *= 1.0 - 0.32 * dot(c, c);
    col = col / (1.0 + col);
    col = pow(col, vec3(0.4545));

    fragColor = vec4(col, 1.0);
}
"""


def build_tapered_ribbons(p0: np.ndarray, p1: np.ndarray, r0: np.ndarray, r1: np.ndarray, col0: np.ndarray, col1: np.ndarray) -> np.ndarray:
    n = len(p0)
    d = p1 - p0
    perp = np.stack([-d[:, 1], d[:, 0], np.zeros(n, dtype="f4")], axis=1)
    perp /= (np.linalg.norm(perp, axis=1, keepdims=True) + 1e-6)

    off0 = perp * r0[:, None]
    off1 = perp * r1[:, None]
    v00, v01 = p0 - off0, p0 + off0
    v10, v11 = p1 - off1, p1 + off1

    verts = np.empty((n, 6, 9), dtype="f4")
    verts[:, 0, 0:3] = v00; verts[:, 0, 3:5] = [0.0, 0.0]; verts[:, 0, 5:9] = col0
    verts[:, 1, 0:3] = v01; verts[:, 1, 3:5] = [1.0, 0.0]; verts[:, 1, 5:9] = col0
    verts[:, 2, 0:3] = v11; verts[:, 2, 3:5] = [1.0, 1.0]; verts[:, 2, 5:9] = col1
    verts[:, 3, 0:3] = v00; verts[:, 3, 3:5] = [0.0, 0.0]; verts[:, 3, 5:9] = col0
    verts[:, 4, 0:3] = v11; verts[:, 4, 3:5] = [1.0, 1.0]; verts[:, 4, 5:9] = col1
    verts[:, 5, 0:3] = v10; verts[:, 5, 3:5] = [0.0, 1.0]; verts[:, 5, 5:9] = col1
    return verts.reshape(-1, 9)


def build_humanoid_torsos(pos: np.ndarray, scales: np.ndarray, col_top: np.ndarray, col_bot: np.ndarray) -> np.ndarray:
    n = len(pos)
    l_sh, r_sh, pelvis = pos[:, 3], pos[:, 4], pos[:, 2]
    hip_dir = r_sh - l_sh
    hip_dir /= (np.linalg.norm(hip_dir, axis=1, keepdims=True) + 1e-6)
    hip_half = (0.15 * scales)[:, None]
    l_hip = pelvis - hip_dir * hip_half
    r_hip = pelvis + hip_dir * hip_half

    verts = np.empty((n, 6, 9), dtype="f4")
    verts[:, 0, 0:3] = l_hip; verts[:, 0, 3:5] = [0.1, 1.0]; verts[:, 0, 5:9] = col_bot
    verts[:, 1, 0:3] = r_hip; verts[:, 1, 3:5] = [0.9, 1.0]; verts[:, 1, 5:9] = col_bot
    verts[:, 2, 0:3] = r_sh;  verts[:, 2, 3:5] = [0.9, 0.0]; verts[:, 2, 5:9] = col_top
    verts[:, 3, 0:3] = l_hip; verts[:, 3, 3:5] = [0.1, 1.0]; verts[:, 3, 5:9] = col_bot
    verts[:, 4, 0:3] = r_sh;  verts[:, 4, 3:5] = [0.9, 0.0]; verts[:, 4, 5:9] = col_top
    verts[:, 5, 0:3] = l_sh;  verts[:, 5, 3:5] = [0.1, 0.0]; verts[:, 5, 5:9] = col_top
    return verts.reshape(-1, 9)


def build_billboard_quads(centers: np.ndarray, sizes: np.ndarray, colors: np.ndarray, aspect: float = 1.0) -> np.ndarray:
    n = len(centers)
    hw = (sizes * 0.5 * aspect)[:, None]
    hh = (sizes * 0.5)[:, None]
    cx, cy, cz = centers[:, 0:1], centers[:, 1:2], centers[:, 2:3]

    verts = np.empty((n, 6, 9), dtype="f4")
    verts[:, 0, 0:3] = np.hstack([cx - hw, cy - hh, cz])
    verts[:, 1, 0:3] = np.hstack([cx + hw, cy - hh, cz])
    verts[:, 2, 0:3] = np.hstack([cx + hw, cy + hh, cz])
    verts[:, 3, 0:3] = np.hstack([cx - hw, cy - hh, cz])
    verts[:, 4, 0:3] = np.hstack([cx + hw, cy + hh, cz])
    verts[:, 5, 0:3] = np.hstack([cx - hw, cy + hh, cz])
    uvs = np.array([[0, 1], [1, 1], [1, 0], [0, 1], [1, 0], [0, 0]], dtype="f4")
    verts[:, :, 3:5] = uvs[None, :, :]
    verts[:, :, 5:9] = colors[:, None, :]
    return verts.reshape(-1, 9)


def main():
    t0 = time.time()
    num_frames, env_low, env_mid, env_high = analyze_audio(WAV_PATH, FPS)

    ragdolls = RagdollSim(count=10)
    hair = HairSim(n_strands=140, n_segs=14, seg_len=0.115)
    snow = SnowSim(count=1100)
    gas_bursts = GasBurstSim(PNG_PATH, n_per_burst=180)

    ctx = moderngl.create_standalone_context(backend="egl")
    quad_vert = """
    #version 330
    in vec2 in_pos;
    void main() { gl_Position = vec4(in_pos, 0.0, 1.0); }
    """
    fs_quad = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0], dtype="f4")
    fs_vbo = ctx.buffer(fs_quad.tobytes())

    prog_gas = ctx.program(vertex_shader=quad_vert, fragment_shader=GAS_FRAG)
    gas_vao = ctx.simple_vertex_array(prog_gas, fs_vbo, "in_pos")

    prog_mesh3d = ctx.program(vertex_shader=MESH_3D_VERT, fragment_shader=MESH_3D_FRAG)

    prog_godray = ctx.program(vertex_shader=quad_vert, fragment_shader=GODRAY_FRAG)
    godray_vao = ctx.simple_vertex_array(prog_godray, fs_vbo, "in_pos")

    im = Image.open(PNG_PATH).convert("RGBA")
    tex_face = ctx.texture(im.size, 4, im.tobytes())
    tex_face.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_aspect = float(im.size[0] / im.size[1])

    tex_scene = ctx.texture((WIDTH, HEIGHT), 4, dtype="f4")
    tex_scene.filter = (moderngl.LINEAR, moderngl.LINEAR)
    depth_rbo = ctx.depth_renderbuffer((WIDTH, HEIGHT))
    fbo_scene = ctx.framebuffer(color_attachments=[tex_scene], depth_attachment=depth_rbo)
    fbo_out = ctx.simple_framebuffer((WIDTH, HEIGHT))

    proj = perspective_matrix(52.0, WIDTH / HEIGHT, 0.1, 30.0)
    prog_gas["u_resolution"].value = (float(WIDTH), float(HEIGHT))
    prog_godray["u_resolution"].value = (float(WIDTH), float(HEIGHT))
    prog_godray["u_scene"].value = 0
    prog_mesh3d["u_tex"].value = 0

    ffmpeg_log = open("/tmp/ffmpeg_stage7d.log", "wb")
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "-", "-i", WAV_PATH,
        "-vf", "vflip",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", OUT_MP4,
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=ffmpeg_log)

    print(f"Rendering {num_frames} frames (Stage 7D: 10 Multi-Size Ragdolls + Gas Bursts)...", flush=True)
    dt = 1.0 / FPS

    seg_fracs = np.linspace(0.0, 1.0, hair.n_segs, dtype="f4")
    r_hair = 0.044 * (1.0 - 0.80 * seg_fracs)
    r0_hair = np.tile(r_hair[:-1], hair.n_strands)
    r1_hair = np.tile(r_hair[1:], hair.n_strands)

    for i in range(num_frames):
        t = i / FPS
        low, mid, high = float(env_low[i]), float(env_mid[i]), float(env_high[i])

        cam_x = np.sin(t * 0.35) * 0.60
        cam_y = np.cos(t * 0.25) * 0.16 + 0.1
        view = np.eye(4, dtype="f4")
        view[0, 3] = -cam_x
        view[1, 3] = -cam_y
        view[2, 3] = -4.4 + 0.22 * low
        mvp = (proj @ view).T.astype("f4")

        head_offset = np.array([np.sin(t * 0.9) * 0.15, np.cos(t * 1.2) * 0.12 + 0.25, 0.0], dtype="f4")

        ragdolls.step(dt, t, low, high)
        hair.step(dt, t, head_offset, low, high)
        snow.step(dt, t, low, high)
        gas_bursts.step(dt, t, low)

        fbo_scene.use()
        ctx.clear(0.0, 0.0, 0.0, 1.0, depth=1.0)
        ctx.disable(moderngl.DEPTH_TEST)

        prog_gas["u_time"].value = float(t)
        prog_gas["u_low"].value = low
        prog_gas["u_mid"].value = mid
        prog_gas["u_high"].value = high
        gas_vao.render(moderngl.TRIANGLE_STRIP)

        ctx.enable(moderngl.DEPTH_TEST)
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        prog_mesh3d["u_mvp"].write(mvp.tobytes())

        # --- 1. Hair Ribbons + 10 Multi-Size Humanoid Limbs & Torsos ---
        hp0 = hair.pos[:, :-1, :].reshape(-1, 3)
        hp1 = hair.pos[:, 1:, :].reshape(-1, 3)
        c_root = np.array([0.04, 0.42, 0.98, 0.96], dtype="f4")
        c_tip  = np.array([1.00, 0.48, 0.04, 0.94], dtype="f4")
        f0 = np.tile(seg_fracs[:-1], hair.n_strands)[:, None]
        f1 = np.tile(seg_fracs[1:], hair.n_strands)[:, None]
        hc0 = c_root * (1.0 - f0) + c_tip * f0
        hc1 = c_root * (1.0 - f1) + c_tip * f1
        hair_verts = build_tapered_ribbons(hp0, hp1, r0_hair, r1_hair, hc0, hc1)

        limb_p0, limb_p1, limb_r0, limb_r1 = [], [], [], []
        for a, b, ra, rb in LIMB_CAPSULES:
            limb_p0.append(ragdolls.pos[:, a])
            limb_p1.append(ragdolls.pos[:, b])
            limb_r0.append(ra * ragdolls.scales)
            limb_r1.append(rb * ragdolls.scales)
        lp0 = np.concatenate(limb_p0, axis=0)
        lp1 = np.concatenate(limb_p1, axis=0)
        lr0 = np.concatenate(limb_r0, axis=0)
        lr1 = np.concatenate(limb_r1, axis=0)
        lc0 = np.tile(np.array([0.02, 0.72, 0.98, 0.98], dtype="f4"), (len(lp0), 1))
        lc1 = np.tile(np.array([0.98, 0.42, 0.02, 0.98], dtype="f4"), (len(lp0), 1))
        limb_verts = build_tapered_ribbons(lp0, lp1, lr0, lr1, lc0, lc1)

        tc_top = np.tile(np.array([0.05, 0.78, 0.98, 0.98], dtype="f4"), (ragdolls.count, 1))
        tc_bot = np.tile(np.array([0.98, 0.40, 0.04, 0.98], dtype="f4"), (ragdolls.count, 1))
        torso_verts = build_humanoid_torsos(ragdolls.pos, ragdolls.scales, tc_top, tc_bot)

        mesh_verts = np.vstack([hair_verts, torso_verts, limb_verts])
        mv_vbo = ctx.buffer(mesh_verts.tobytes())
        mv_vao = ctx.vertex_array(prog_mesh3d, [(mv_vbo, "3f 2f 4f", "in_pos", "in_uv", "in_col")])
        prog_mesh3d["u_mode"].value = 2
        mv_vao.render(moderngl.TRIANGLES)
        mv_vbo.release()
        mv_vao.release()

        # --- 2. Textured Quads: Central Head + 10 Ragdoll Heads + ~460 Face-Flakes ---
        face_centers = [head_offset]
        face_sizes = [1.05 + 0.14 * low]
        face_cols = [np.array([0.96, 0.96, 0.98, 0.99], dtype="f4")]

        for r_idx in range(ragdolls.count):
            face_centers.append(ragdolls.pos[r_idx, 0])
            face_sizes.append(float(0.46 * ragdolls.scales[r_idx]))
            face_cols.append(np.array([0.96, 0.96, 0.96, 0.98], dtype="f4"))

        ff_mask = snow.is_face
        for idx_f in np.where(ff_mask)[0]:
            face_centers.append(snow.pos[idx_f])
            face_sizes.append(float(snow.face_sizes[idx_f]))
            face_cols.append(np.array([0.90, 0.94, 0.98, 0.88], dtype="f4"))

        face_quads = build_billboard_quads(
            np.asarray(face_centers, dtype="f4"),
            np.asarray(face_sizes, dtype="f4"),
            np.asarray(face_cols, dtype="f4"),
            aspect=tex_aspect,
        )
        fq_vbo = ctx.buffer(face_quads.tobytes())
        fq_vao = ctx.vertex_array(prog_mesh3d, [(fq_vbo, "3f 2f 4f", "in_pos", "in_uv", "in_col")])
        tex_face.use(location=0)
        prog_mesh3d["u_mode"].value = 1
        fq_vao.render(moderngl.TRIANGLES)
        fq_vbo.release()
        fq_vao.release()

        # --- 3. Snow + Joint Spheres + Exploding/Coalescing Gas Bursts ---
        sn_pos = snow.pos[~snow.is_face]
        sn_sizes = np.full(len(sn_pos), 0.05, dtype="f4")
        sn_cols = np.tile(np.array([0.60, 0.88, 0.98, 0.65], dtype="f4"), (len(sn_pos), 1))

        joint_pts = ragdolls.pos[:, 3:13, :].reshape(-1, 3)
        joint_sizes = np.repeat(0.115 * ragdolls.scales, 10).astype("f4")
        joint_cols = np.tile(np.array([0.98, 0.60, 0.16, 0.92], dtype="f4"), (len(joint_pts), 1))

        all_pts_list = [sn_pos, joint_pts]
        all_sz_list = [sn_sizes, joint_sizes]
        all_cl_list = [sn_cols, joint_cols]

        gb_pts, gb_sz, gb_cl = gas_bursts.get_quad_data(t)
        if gb_pts is not None:
            all_pts_list.append(gb_pts)
            all_sz_list.append(gb_sz)
            all_cl_list.append(gb_cl)

        sn_quads = build_billboard_quads(
            np.vstack(all_pts_list),
            np.concatenate(all_sz_list),
            np.vstack(all_cl_list),
            aspect=1.0,
        )
        sn_vbo = ctx.buffer(sn_quads.tobytes())
        sn_vao = ctx.vertex_array(prog_mesh3d, [(sn_vbo, "3f 2f 4f", "in_pos", "in_uv", "in_col")])
        prog_mesh3d["u_mode"].value = 0
        sn_vao.render(moderngl.TRIANGLES)
        sn_vbo.release()
        sn_vao.release()

        ctx.disable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)

        # --- 4. Toned-Down Volumetric God Rays ---
        fbo_out.use()
        ctx.clear(0.0, 0.0, 0.0)
        tex_scene.use(location=0)
        prog_godray["u_low"].value = low
        prog_godray["u_high"].value = high
        godray_vao.render(moderngl.TRIANGLE_STRIP)

        proc.stdin.write(fbo_out.read(components=3))

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage7d.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
