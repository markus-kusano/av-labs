#!/usr/bin/env python3
"""
Stage 7B (720p): Fuller 3D Ribbon Hair + Humanoid Tapered-Limb Verlet Ragdolls
+ Snow/Face-Flakes + Gaseous FBM Nebulae + Volumetric God Rays.
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image
import moderngl

WAV_PATH = "/home/antigravity/labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/labs/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/labs/out/stage7b_3d_verlet_volumetric.mp4"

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


# --- 3D VERLET HUMANOID RAGDOLL SYSTEM ---
# 13 joints:
# 0:head, 1:neck, 2:pelvis, 3:l_sh, 4:r_sh, 5:l_el, 6:r_el,
# 7:l_wr, 8:r_wr, 9:l_kn, 10:r_kn, 11:l_an, 12:r_an
BONES = [
    (0, 1, 0.26), (1, 2, 0.56),
    (1, 3, 0.24), (1, 4, 0.24),
    (3, 5, 0.31), (4, 6, 0.31),
    (5, 7, 0.28), (6, 8, 0.28),
    (2, 9, 0.40), (2, 10, 0.40),
    (9, 11, 0.39), (10, 12, 0.39),
    (3, 4, 0.42), (9, 10, 0.28),
    (3, 2, 0.60), (4, 2, 0.60), # torso stiffness
]

# Tapered limb definitions: (joint_a, joint_b, radius_a, radius_b)
LIMB_CAPSULES = [
    (0, 1, 0.065, 0.075),   # neck
    (3, 5, 0.085, 0.065),   # L upper arm
    (4, 6, 0.085, 0.065),   # R upper arm
    (5, 7, 0.062, 0.042),   # L forearm
    (6, 8, 0.062, 0.042),   # R forearm
    (2, 9, 0.105, 0.078),   # L thigh
    (2, 10, 0.105, 0.078),  # R thigh
    (9, 11, 0.075, 0.048),  # L calf
    (10, 12, 0.075, 0.048), # R calf
]


class RagdollSim:
    def __init__(self, count: int = 4, seed: int = 11):
        self.rng = np.random.default_rng(seed)
        self.count = count
        self.n_joints = 13
        self.pos = np.zeros((count, self.n_joints, 3), dtype="f4")
        self.prev = np.zeros((count, self.n_joints, 3), dtype="f4")

        base_offsets = np.array([
            [0.0,  0.82, 0.0],   # 0 head
            [0.0,  0.56, 0.0],   # 1 neck
            [0.0,  0.00, 0.0],   # 2 pelvis
            [-0.24, 0.52, 0.0],  # 3 l_sh
            [ 0.24, 0.52, 0.0],  # 4 r_sh
            [-0.46, 0.28, 0.06], # 5 l_el
            [ 0.46, 0.28,-0.06], # 6 r_el
            [-0.62, 0.02, 0.12], # 7 l_wr
            [ 0.62, 0.02,-0.12], # 8 r_wr
            [-0.17,-0.38, 0.06], # 9 l_kn
            [ 0.17,-0.38,-0.06], # 10 r_kn
            [-0.19,-0.76, 0.0],  # 11 l_an
            [ 0.19,-0.76, 0.0],  # 12 r_an
        ], dtype="f4")

        xs = np.array([-2.3, -1.25, 1.25, 2.3], dtype="f4")
        for i in range(count):
            center = np.array([xs[i], self.rng.uniform(0.1, 1.0), self.rng.uniform(-0.6, 0.5)], dtype="f4")
            self.pos[i] = base_offsets + center
            self.prev[i] = self.pos[i] - self.rng.normal(0, 0.015, size=(self.n_joints, 3)).astype("f4")

    def step(self, dt: float, low: float, high: float):
        vel = (self.pos - self.prev) * 0.985
        self.prev = self.pos.copy()

        grav = np.array([0.0, -3.5 + 6.4 * low, 0.0], dtype="f4")
        self.pos += vel + grav * (dt * dt)

        if low > 0.52:
            self.pos[:, :, 1] += self.rng.uniform(0.012, 0.048, size=(self.count, self.n_joints)).astype("f4") * low
        if high > 0.50:
            self.pos += self.rng.normal(0.0, 0.032 * high, size=self.pos.shape).astype("f4")

        for _ in range(7):
            for a, b, rest in BONES:
                d = self.pos[:, b] - self.pos[:, a]
                dist = np.linalg.norm(d, axis=1, keepdims=True) + 1e-6
                diff = (dist - rest) / dist * 0.5
                self.pos[:, a] += d * diff
                self.pos[:, b] -= d * diff

            self.pos[:, :, 0] = np.clip(self.pos[:, :, 0], -3.0, 3.0)
            self.pos[:, :, 1] = np.clip(self.pos[:, :, 1], -1.4, 1.95)
            self.pos[:, :, 2] = np.clip(self.pos[:, :, 2], -1.4, 1.1)


# --- FULLER 3D VERLET HAIR SYSTEM ---
class HairSim:
    def __init__(self, n_strands: int = 140, n_segs: int = 14, seg_len: float = 0.115):
        self.rng = np.random.default_rng(99)
        self.n_strands = n_strands
        self.n_segs = n_segs
        self.seg_len = seg_len

        # Full crown/mane anchor points around top & sides of Mr. Teehee's head
        angles = np.linspace(-0.35 * np.pi, 1.35 * np.pi, n_strands) + self.rng.uniform(-0.04, 0.04, n_strands)
        radii = self.rng.uniform(0.36, 0.58, size=n_strands)
        self.anchors = np.stack([
            np.cos(angles) * radii,
            np.sin(angles) * radii + 0.14,
            self.rng.uniform(-0.22, 0.12, size=n_strands),
        ], axis=1).astype("f4")

        self.pos = np.zeros((n_strands, n_segs, 3), dtype="f4")
        for s in range(n_segs):
            # Fan outward slightly at start
            out_dir = np.stack([np.cos(angles) * 0.04, np.full(n_strands, -0.09), np.zeros(n_strands)], axis=1).astype("f4")
            self.pos[:, s] = self.anchors + out_dir * s
        self.prev = self.pos.copy()

    def step(self, dt: float, t: float, head_offset: np.ndarray, low: float, high: float):
        vel = (self.pos - self.prev) * 0.955
        self.prev = self.pos.copy()

        wind_x = np.sin(self.pos[:, :, 1] * 2.8 + t * 2.6) * (2.2 + 8.5 * high)
        wind_z = np.cos(self.pos[:, :, 0] * 2.4 - t * 2.1) * (1.6 + 6.0 * high)
        grav_y = -2.0 + 3.4 * low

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


# --- 3D SNOW + MR. TEEHEE FACE-FLAKES ---
class SnowSim:
    def __init__(self, count: int = 900):
        self.rng = np.random.default_rng(2026)
        self.count = count
        self.pos = np.column_stack([
            self.rng.uniform(-4.5, 4.5, count),
            self.rng.uniform(-2.5, 2.8, count),
            self.rng.uniform(-3.5, 1.8, count),
        ]).astype("f4")
        self.speed = self.rng.uniform(0.45, 1.25, count).astype("f4")
        self.phase = self.rng.uniform(0, 2 * np.pi, count).astype("f4")
        self.is_face = (self.rng.random(count) < 0.16)

    def step(self, dt: float, t: float, low: float, high: float):
        self.pos[:, 1] -= (self.speed - 1.6 * low) * dt
        self.pos[:, 0] += np.sin(t * 1.8 + self.phase) * (0.4 + 1.5 * high) * dt
        self.pos[:, 2] += np.cos(t * 1.4 + self.phase) * (0.3 + 1.0 * high) * dt

        self.pos[self.pos[:, 1] < -2.5, 1] = 2.8
        self.pos[self.pos[:, 1] > 2.9, 1] = -2.4


# --- SHADERS ---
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
    vec2 q = vec2(fbm(uv * 2.2 + u_time * 0.08), fbm(uv * 2.2 + vec2(5.2, 1.3) - u_time * 0.06));
    float f = fbm(uv * 2.6 + q * (1.2 + 0.8 * u_high) + vec2(u_time * 0.04));

    vec3 colDeep   = vec3(0.01, 0.016, 0.05);
    vec3 colGas1   = vec3(0.04, 0.32, 0.54);
    vec3 colGas2   = vec3(0.42, 0.08, 0.48);

    vec3 col = mix(colDeep, colGas1, smoothstep(0.25, 0.75, f) * (0.60 + 0.65 * u_mid));
    col = mix(col, colGas2, smoothstep(0.45, 0.90, q.x) * (0.42 + 0.60 * u_high));

    float lightDist = length(uv - vec2(0.0, 0.12));
    float sun = exp(-lightDist * (3.3 - 1.0 * u_low));
    col += mix(vec3(0.15, 0.85, 1.0), vec3(1.0, 0.45, 0.75), u_high) * sun * (0.75 + 0.85 * u_low);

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
uniform int u_mode; // 0: circle/joint glow, 1: texture, 2: shaded ribbon/limb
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
        float a = smoothstep(1.0, 0.15, d) * v_col.a;
        if (a < 0.02) discard;
        fragColor = vec4(v_col.rgb, a);
    } else {
        // Cylindrical edge shading across ribbon/limb width (v_uv.x in 0..1)
        float profile = sin(v_uv.x * 3.14159265);
        vec3 shaded = v_col.rgb * (0.45 + 0.75 * profile);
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

    vec2 delta = (uv - lightPos) * (1.0 / 24.0) * 0.85;
    vec2 sampleUV = uv;
    float illumDecay = 1.0;
    vec3 rays = vec3(0.0);

    for (int i = 0; i < 24; i++) {
        sampleUV -= delta;
        vec3 s = texture(u_scene, clamp(sampleUV, 0.0, 1.0)).rgb;
        rays += s * illumDecay * 0.042;
        illumDecay *= 0.94;
    }

    vec3 base = texture(u_scene, uv).rgb;
    vec3 col = base + rays * (0.40 + 0.50 * u_low + 0.30 * u_high);

    vec2 c = uv - 0.5;
    col *= 1.0 - 0.35 * dot(c, c);
    col = col / (1.0 + col);
    col = pow(col, vec3(0.4545));

    fragColor = vec4(col, 1.0);
}
"""


def build_tapered_ribbons(p0: np.ndarray, p1: np.ndarray, r0: np.ndarray, r1: np.ndarray, col0: np.ndarray, col1: np.ndarray) -> np.ndarray:
    """
    Vectorized 3D tapered ribbon builder for N segments [N, 3].
    Returns float32 [N*6, 9] -> (x, y, z, u, v, r, g, b, a).
    """
    n = len(p0)
    d = p1 - p0
    # Perpendicular vector in XY plane (camera faces -Z)
    perp = np.stack([-d[:, 1], d[:, 0], np.zeros(n, dtype="f4")], axis=1)
    norm = np.linalg.norm(perp, axis=1, keepdims=True) + 1e-6
    perp /= norm

    off0 = perp * r0[:, None]
    off1 = perp * r1[:, None]

    v00 = p0 - off0
    v01 = p0 + off0
    v10 = p1 - off1
    v11 = p1 + off1

    verts = np.empty((n, 6, 9), dtype="f4")
    # Triangle 1: v00, v01, v11
    verts[:, 0, 0:3] = v00; verts[:, 0, 3:5] = [0.0, 0.0]; verts[:, 0, 5:9] = col0
    verts[:, 1, 0:3] = v01; verts[:, 1, 3:5] = [1.0, 0.0]; verts[:, 1, 5:9] = col0
    verts[:, 2, 0:3] = v11; verts[:, 2, 3:5] = [1.0, 1.0]; verts[:, 2, 5:9] = col1
    # Triangle 2: v00, v11, v10
    verts[:, 3, 0:3] = v00; verts[:, 3, 3:5] = [0.0, 0.0]; verts[:, 3, 5:9] = col0
    verts[:, 4, 0:3] = v11; verts[:, 4, 3:5] = [1.0, 1.0]; verts[:, 4, 5:9] = col1
    verts[:, 5, 0:3] = v10; verts[:, 5, 3:5] = [0.0, 1.0]; verts[:, 5, 5:9] = col1
    return verts.reshape(-1, 9)


def build_humanoid_torsos(pos: np.ndarray, col_top: np.ndarray, col_bot: np.ndarray) -> np.ndarray:
    """
    Builds solid tapered humanoid torso quads (l_sh, r_sh -> pelvis hips) for each ragdoll.
    """
    n = len(pos)
    l_sh = pos[:, 3]
    r_sh = pos[:, 4]
    pelvis = pos[:, 2]
    hip_dir = r_sh - l_sh
    hip_dir /= (np.linalg.norm(hip_dir, axis=1, keepdims=True) + 1e-6)
    l_hip = pelvis - hip_dir * 0.15
    r_hip = pelvis + hip_dir * 0.15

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

    ragdolls = RagdollSim(count=4)
    hair = HairSim(n_strands=140, n_segs=14, seg_len=0.115)
    snow = SnowSim(count=900)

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

    ffmpeg_log = open("/tmp/ffmpeg_stage7b.log", "wb")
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

    print(f"Rendering {num_frames} frames (Stage 7B: Fuller Hair + Humanoid Ragdolls)...", flush=True)
    dt = 1.0 / FPS

    # Precompute hair taper & color arrays
    n_seg_pairs = hair.n_segs - 1
    seg_fracs = np.linspace(0.0, 1.0, hair.n_segs, dtype="f4")
    r_hair = 0.044 * (1.0 - 0.80 * seg_fracs) # thick roots -> fine tips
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
        view[2, 3] = -4.3 + 0.25 * low
        mvp = (proj @ view).T.astype("f4")

        head_offset = np.array([np.sin(t * 0.9) * 0.15, np.cos(t * 1.2) * 0.12 + 0.25, 0.0], dtype="f4")

        ragdolls.step(dt, low, high)
        hair.step(dt, t, head_offset, low, high)
        snow.step(dt, t, low, high)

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

        # --- 1. Shaded 3D Hair Ribbons + Humanoid Tapered Limbs & Torsos ---
        # Hair segments
        hp0 = hair.pos[:, :-1, :].reshape(-1, 3)
        hp1 = hair.pos[:, 1:, :].reshape(-1, 3)
        # High-contrast hair: deep indigo/crimson roots -> bright cyan/gold tips
        c_root = np.array([0.35 + 0.55 * high, 0.10, 0.65, 0.96], dtype="f4")
        c_tip  = np.array([0.10 + 0.85 * high, 0.95, 1.00, 0.92], dtype="f4")
        f0 = np.tile(seg_fracs[:-1], hair.n_strands)[:, None]
        f1 = np.tile(seg_fracs[1:], hair.n_strands)[:, None]
        hc0 = c_root * (1.0 - f0) + c_tip * f0
        hc1 = c_root * (1.0 - f1) + c_tip * f1
        hair_verts = build_tapered_ribbons(hp0, hp1, r0_hair, r1_hair, hc0, hc1)

        # Humanoid limbs
        limb_p0, limb_p1, limb_r0, limb_r1 = [], [], [], []
        for a, b, ra, rb in LIMB_CAPSULES:
            limb_p0.append(ragdolls.pos[:, a])
            limb_p1.append(ragdolls.pos[:, b])
            limb_r0.append(np.full(ragdolls.count, ra, dtype="f4"))
            limb_r1.append(np.full(ragdolls.count, rb, dtype="f4"))
        lp0 = np.concatenate(limb_p0, axis=0)
        lp1 = np.concatenate(limb_p1, axis=0)
        lr0 = np.concatenate(limb_r0, axis=0)
        lr1 = np.concatenate(limb_r1, axis=0)
        lc0 = np.tile(np.array([0.15 + 0.8 * high, 0.85, 1.0, 0.98], dtype="f4"), (len(lp0), 1))
        lc1 = np.tile(np.array([0.85, 0.25 + 0.6 * low, 0.95, 0.98], dtype="f4"), (len(lp0), 1))
        limb_verts = build_tapered_ribbons(lp0, lp1, lr0, lr1, lc0, lc1)

        # Humanoid torsos
        tc_top = np.tile(np.array([0.20 + 0.7 * high, 0.90, 1.0, 0.98], dtype="f4"), (ragdolls.count, 1))
        tc_bot = np.tile(np.array([0.65, 0.18, 0.85, 0.98], dtype="f4"), (ragdolls.count, 1))
        torso_verts = build_humanoid_torsos(ragdolls.pos, tc_top, tc_bot)

        mesh_verts = np.vstack([hair_verts, torso_verts, limb_verts])
        mv_vbo = ctx.buffer(mesh_verts.tobytes())
        mv_vao = ctx.vertex_array(prog_mesh3d, [(mv_vbo, "3f 2f 4f", "in_pos", "in_uv", "in_col")])
        prog_mesh3d["u_mode"].value = 2
        mv_vao.render(moderngl.TRIANGLES)
        mv_vbo.release()
        mv_vao.release()

        # --- 2. Textured Quads: Central Head + 4 Ragdoll Heads + Face-Flakes ---
        face_centers = [head_offset]
        face_sizes = [1.10 + 0.16 * low]
        face_cols = [np.array([1.0, 1.0, 1.0, 0.99], dtype="f4")]

        for r_idx in range(ragdolls.count):
            face_centers.append(ragdolls.pos[r_idx, 0])
            face_sizes.append(0.46)
            face_cols.append(np.array([0.95, 0.98, 1.0, 0.98], dtype="f4"))

        for p in snow.pos[snow.is_face]:
            face_centers.append(p)
            face_sizes.append(0.14)
            face_cols.append(np.array([0.85, 0.95, 1.0, 0.85], dtype="f4"))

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

        # --- 3. Snow Particles + Glowing Humanoid Joint Spheres ---
        sn_pos = snow.pos[~snow.is_face]
        sn_sizes = np.full(len(sn_pos), 0.055, dtype="f4")
        sn_cols = np.tile(np.array([0.78, 0.94, 1.0, 0.72], dtype="f4"), (len(sn_pos), 1))

        # Add joint spheres (shoulders, elbows, wrists, knees, ankles)
        joint_pts = ragdolls.pos[:, 3:13, :].reshape(-1, 3)
        joint_sizes = np.full(len(joint_pts), 0.11, dtype="f4")
        joint_cols = np.tile(np.array([1.0, 0.85, 0.98, 0.92], dtype="f4"), (len(joint_pts), 1))

        all_pts = np.vstack([sn_pos, joint_pts])
        all_sz = np.concatenate([sn_sizes, joint_sizes])
        all_cl = np.vstack([sn_cols, joint_cols])

        sn_quads = build_billboard_quads(all_pts, all_sz, all_cl, aspect=1.0)
        sn_vbo = ctx.buffer(sn_quads.tobytes())
        sn_vao = ctx.vertex_array(prog_mesh3d, [(sn_vbo, "3f 2f 4f", "in_pos", "in_uv", "in_col")])
        prog_mesh3d["u_mode"].value = 0
        sn_vao.render(moderngl.TRIANGLES)
        sn_vbo.release()
        sn_vao.release()

        ctx.disable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)

        # --- 4. Volumetric God Rays Post-Pass ---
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
        err = open("/tmp/ffmpeg_stage7b.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
