#!/usr/bin/env python3
"""
Stage 7 (720p): 3D Verlet Ragdolls, 3D Hair, Snow/Face-Flakes,
Gaseous FBM Nebulae & Volumetric God Rays
Incorporates bern-smalllest.png (Mr. Teehee) synced to stage3_b_full_cut.wav.
"""
import subprocess
import time
import numpy as np
from scipy.io import wavfile
from PIL import Image
import moderngl

WAV_PATH = "/home/antigravity/labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/labs/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/labs/out/stage7_3d_verlet_volumetric.mp4"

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


# --- 3D VERLET RAGDOLL SYSTEM ---
# 12 joints: 0:head, 1:neck, 2:pelvis, 3:l_sh, 4:r_sh, 5:l_el, 6:r_el, 7:l_wr, 8:r_wr, 9:l_kn, 10:r_kn, 11:l_an, 12:r_an -> 13 joints
BONES = [
    (0, 1, 0.24), (1, 2, 0.52),
    (1, 3, 0.22), (1, 4, 0.22),
    (3, 5, 0.28), (4, 6, 0.28),
    (5, 7, 0.26), (6, 8, 0.26),
    (2, 9, 0.36), (2, 10, 0.36),
    (9, 11, 0.36), (10, 12, 0.36),
    (3, 4, 0.38), (9, 10, 0.26), # structural cross-braces
]


class RagdollSim:
    def __init__(self, count: int = 4, seed: int = 7):
        self.rng = np.random.default_rng(seed)
        self.count = count
        self.n_joints = 13
        self.pos = np.zeros((count, self.n_joints, 3), dtype="f4")
        self.prev = np.zeros((count, self.n_joints, 3), dtype="f4")

        base_offsets = np.array([
            [0.0, 0.76, 0.0],   # 0 head
            [0.0, 0.52, 0.0],   # 1 neck
            [0.0, 0.00, 0.0],   # 2 pelvis
            [-0.22, 0.48, 0.0], # 3 l_sh
            [ 0.22, 0.48, 0.0], # 4 r_sh
            [-0.42, 0.26, 0.05],# 5 l_el
            [ 0.42, 0.26,-0.05],# 6 r_el
            [-0.56, 0.04, 0.1], # 7 l_wr
            [ 0.56, 0.04,-0.1], # 8 r_wr
            [-0.16,-0.34, 0.05],# 9 l_kn
            [ 0.16,-0.34,-0.05],# 10 r_kn
            [-0.18,-0.70, 0.0], # 11 l_an
            [ 0.18,-0.70, 0.0], # 12 r_an
        ], dtype="f4")

        xs = np.linspace(-2.2, 2.2, count)
        for i in range(count):
            center = np.array([xs[i], self.rng.uniform(0.2, 1.2), self.rng.uniform(-0.8, 0.6)], dtype="f4")
            self.pos[i] = base_offsets + center
            self.prev[i] = self.pos[i] - self.rng.normal(0, 0.015, size=(self.n_joints, 3)).astype("f4")

    def step(self, dt: float, low: float, high: float):
        vel = (self.pos - self.prev) * 0.985
        self.prev = self.pos.copy()

        grav = np.array([0.0, -3.6 + 6.5 * low, 0.0], dtype="f4")
        self.pos += vel + grav * (dt * dt)

        # Kick bounce & FM blurb lateral turbulence
        if low > 0.52:
            self.pos[:, :, 1] += self.rng.uniform(0.01, 0.045, size=(self.count, self.n_joints)).astype("f4") * low
        if high > 0.50:
            self.pos += self.rng.normal(0.0, 0.032 * high, size=self.pos.shape).astype("f4")

        # Solve distance constraints (6 iterations)
        for _ in range(6):
            for a, b, rest in BONES:
                d = self.pos[:, b] - self.pos[:, a]
                dist = np.linalg.norm(d, axis=1, keepdims=True) + 1e-6
                diff = (dist - rest) / dist * 0.5
                self.pos[:, a] += d * diff
                self.pos[:, b] -= d * diff

            # Room bounds: x in [-3.1, 3.1], y in [-1.45, 2.0], z in [-1.8, 1.4]
            self.pos[:, :, 0] = np.clip(self.pos[:, :, 0], -3.1, 3.1)
            self.pos[:, :, 1] = np.clip(self.pos[:, :, 1], -1.45, 2.0)
            self.pos[:, :, 2] = np.clip(self.pos[:, :, 2], -1.8, 1.4)


# --- 3D VERLET HAIR SYSTEM ---
class HairSim:
    def __init__(self, n_strands: int = 56, n_segs: int = 12, seg_len: float = 0.11):
        self.rng = np.random.default_rng(99)
        self.n_strands = n_strands
        self.n_segs = n_segs
        self.seg_len = seg_len

        # Anchor points around top/sides of central head halo
        angles = np.linspace(-0.25 * np.pi, 1.25 * np.pi, n_strands)
        radii = self.rng.uniform(0.42, 0.62, size=n_strands)
        self.anchors = np.stack([
            np.cos(angles) * radii,
            np.sin(angles) * radii + 0.15,
            self.rng.uniform(-0.18, 0.18, size=n_strands)
        ], axis=1).astype("f4")

        self.pos = np.zeros((n_strands, n_segs, 3), dtype="f4")
        for s in range(n_segs):
            self.pos[:, s] = self.anchors + np.array([0.0, -s * seg_len, 0.0], dtype="f4")
        self.prev = self.pos.copy()

    def step(self, dt: float, t: float, head_offset: np.ndarray, low: float, high: float):
        vel = (self.pos - self.prev) * 0.96
        self.prev = self.pos.copy()

        # 3D curl-like wind + gravity
        wind_x = np.sin(self.pos[:, :, 1] * 3.0 + t * 2.6) * (1.8 + 7.5 * high)
        wind_z = np.cos(self.pos[:, :, 0] * 2.5 - t * 2.1) * (1.5 + 5.5 * high)
        grav_y = -2.2 + 3.2 * low

        acc = np.stack([wind_x, np.full_like(wind_x, grav_y), wind_z], axis=2).astype("f4")
        self.pos += vel + acc * (dt * dt)

        # Anchor node 0 to central head + solve chain constraints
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
        # 18% of flakes are tiny spinning Mr. Teehee faces!
        self.is_face = (self.rng.random(count) < 0.18)

    def step(self, dt: float, t: float, low: float, high: float):
        self.pos[:, 1] -= (self.speed - 1.6 * low) * dt
        self.pos[:, 0] += np.sin(t * 1.8 + self.phase) * (0.4 + 1.5 * high) * dt
        self.pos[:, 2] += np.cos(t * 1.4 + self.phase) * (0.3 + 1.0 * high) * dt

        # Wrap around room
        wrap_low = self.pos[:, 1] < -2.5
        self.pos[wrap_low, 1] = 2.8
        wrap_high = self.pos[:, 1] > 2.9
        self.pos[wrap_high, 1] = -2.4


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

    vec3 colDeep   = vec3(0.01, 0.018, 0.055);
    vec3 colGas1   = vec3(0.04, 0.35, 0.58);
    vec3 colGas2   = vec3(0.45, 0.08, 0.52);

    vec3 col = mix(colDeep, colGas1, smoothstep(0.25, 0.75, f) * (0.65 + 0.7 * u_mid));
    col = mix(col, colGas2, smoothstep(0.45, 0.90, q.x) * (0.45 + 0.65 * u_high));

    // Glowing light core behind centerpiece for volumetric god rays to scatter from
    float lightDist = length(uv - vec2(0.0, 0.12));
    float sun = exp(-lightDist * (3.2 - 1.0 * u_low));
    col += mix(vec3(0.15, 0.85, 1.0), vec3(1.0, 0.45, 0.75), u_high) * sun * (0.85 + 0.9 * u_low);

    fragColor = vec4(col, 1.0);
}
"""

LINE_VERT = """
#version 330
in vec3 in_pos;
in vec4 in_col;
uniform mat4 u_mvp;
out vec4 v_col;
void main() {
    gl_Position = u_mvp * vec4(in_pos, 1.0);
    v_col = in_col;
}
"""

LINE_FRAG = """
#version 330
in vec4 v_col;
out vec4 fragColor;
void main() {
    fragColor = v_col;
}
"""

QUAD_3D_VERT = """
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

QUAD_3D_FRAG = """
#version 330
uniform sampler2D u_tex;
uniform float u_use_tex;
in vec2 v_uv;
in vec4 v_col;
out vec4 fragColor;
void main() {
    if (u_use_tex > 0.5) {
        vec4 t = texture(u_tex, v_uv);
        if (t.a < 0.08) discard;
        fragColor = vec4(t.rgb * v_col.rgb, t.a * v_col.a);
    } else {
        // Soft glowing snow crystal circle
        float d = length(v_uv - 0.5) * 2.0;
        float a = smoothstep(1.0, 0.15, d) * v_col.a;
        if (a < 0.02) discard;
        fragColor = vec4(v_col.rgb, a);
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

    // Volumetric radial light scattering (24 samples toward light source)
    vec2 delta = (uv - lightPos) * (1.0 / 24.0) * 0.85;
    vec2 sampleUV = uv;
    float illumDecay = 1.0;
    vec3 rays = vec3(0.0);

    for (int i = 0; i < 24; i++) {
        sampleUV -= delta;
        vec3 s = texture(u_scene, clamp(sampleUV, 0.0, 1.0)).rgb;
        rays += s * illumDecay * 0.045;
        illumDecay *= 0.94;
    }

    vec3 base = texture(u_scene, uv).rgb;
    vec3 col = base + rays * (0.45 + 0.55 * u_low + 0.35 * u_high);

    // Subtle vignette + tone-map
    vec2 c = uv - 0.5;
    col *= 1.0 - 0.35 * dot(c, c);
    col = col / (1.0 + col);
    col = pow(col, vec3(0.4545));

    fragColor = vec4(col, 1.0);
}
"""


def build_billboard_quads(centers: np.ndarray, sizes: np.ndarray, colors: np.ndarray, aspect: float = 1.0) -> np.ndarray:
    """
    Expands N 3D centers into N*6 vertices (2 triangles each) of camera-facing quads.
    Returns float32 array [N*6, 9]: (x, y, z, u, v, r, g, b, a).
    """
    n = len(centers)
    hw = (sizes * 0.5 * aspect)[:, None]
    hh = (sizes * 0.5)[:, None]
    cx = centers[:, 0:1]
    cy = centers[:, 1:2]
    cz = centers[:, 2:3]

    # Corners: BL, BR, TR, BL, TR, TL
    verts = np.empty((n, 6, 9), dtype="f4")
    # Positions
    verts[:, 0, 0:3] = np.hstack([cx - hw, cy - hh, cz])
    verts[:, 1, 0:3] = np.hstack([cx + hw, cy - hh, cz])
    verts[:, 2, 0:3] = np.hstack([cx + hw, cy + hh, cz])
    verts[:, 3, 0:3] = np.hstack([cx - hw, cy - hh, cz])
    verts[:, 4, 0:3] = np.hstack([cx + hw, cy + hh, cz])
    verts[:, 5, 0:3] = np.hstack([cx - hw, cy + hh, cz])
    # UVs (top of image at +hh -> v=0, bottom at -hh -> v=1)
    uvs = np.array([[0, 1], [1, 1], [1, 0], [0, 1], [1, 0], [0, 0]], dtype="f4")
    verts[:, :, 3:5] = uvs[None, :, :]
    # Colors
    verts[:, :, 5:9] = colors[:, None, :]
    return verts.reshape(-1, 9)


def main():
    t0 = time.time()
    num_frames, env_low, env_mid, env_high = analyze_audio(WAV_PATH, FPS)

    ragdolls = RagdollSim(count=4)
    hair = HairSim(n_strands=56, n_segs=12, seg_len=0.11)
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

    prog_line = ctx.program(vertex_shader=LINE_VERT, fragment_shader=LINE_FRAG)
    prog_quad3d = ctx.program(vertex_shader=QUAD_3D_VERT, fragment_shader=QUAD_3D_FRAG)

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
    prog_quad3d["u_tex"].value = 0

    ffmpeg_log = open("/tmp/ffmpeg_stage7.log", "wb")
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

    print(f"Rendering {num_frames} frames (720p 3D Verlet + God Rays)...", flush=True)
    dt = 1.0 / FPS

    for i in range(num_frames):
        t = i / FPS
        low, mid, high = float(env_low[i]), float(env_mid[i]), float(env_high[i])

        # Gentle camera orbit
        cam_x = np.sin(t * 0.35) * 0.65
        cam_y = np.cos(t * 0.25) * 0.18 + 0.1
        view = np.eye(4, dtype="f4")
        view[0, 3] = -cam_x
        view[1, 3] = -cam_y
        view[2, 3] = -4.2 + 0.25 * low
        mvp = (proj @ view).T.astype("f4") # column-major for OpenGL

        head_offset = np.array([np.sin(t * 0.9) * 0.15, np.cos(t * 1.2) * 0.12 + 0.25, 0.0], dtype="f4")

        ragdolls.step(dt, low, high)
        hair.step(dt, t, head_offset, low, high)
        snow.step(dt, t, low, high)

        # --- 1. Render Gaseous Background + 3D Scene into fbo_scene ---
        fbo_scene.use()
        ctx.clear(0.0, 0.0, 0.0, 1.0, depth=1.0)
        ctx.disable(moderngl.DEPTH_TEST)

        prog_gas["u_time"].value = float(t)
        prog_gas["u_low"].value = low
        prog_gas["u_mid"].value = mid
        prog_gas["u_high"].value = high
        gas_vao.render(moderngl.TRIANGLE_STRIP)

        # Enable 3D depth testing + blending
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)

        # 3D Lines: Ragdoll Skeletons + Hair Strands
        line_verts = []
        # Ragdoll bones (neon cyan/magenta)
        bone_col = np.array([0.15 + 0.85 * high, 0.85, 0.95, 0.92], dtype="f4")
        for r_idx in range(ragdolls.count):
            for a, b, _ in BONES:
                line_verts.append(np.concatenate([ragdolls.pos[r_idx, a], bone_col]))
                line_verts.append(np.concatenate([ragdolls.pos[r_idx, b], bone_col]))

        # Hair strands (iridescent violet -> cyan tips)
        for s_idx in range(hair.n_strands):
            for seg in range(hair.n_segs - 1):
                frac = seg / (hair.n_segs - 1)
                c1 = np.array([0.8 - 0.6 * frac, 0.25 + 0.7 * frac, 1.0, 0.85 * (1.0 - 0.35 * frac)], dtype="f4")
                line_verts.append(np.concatenate([hair.pos[s_idx, seg], c1]))
                line_verts.append(np.concatenate([hair.pos[s_idx, seg + 1], c1]))

        line_arr = np.asarray(line_verts, dtype="f4")
        line_vbo = ctx.buffer(line_arr.tobytes())
        line_vao = ctx.vertex_array(prog_line, [(line_vbo, "3f 4f", "in_pos", "in_col")])
        prog_line["u_mvp"].write(mvp.tobytes())
        line_vao.render(moderngl.LINES)
        line_vbo.release()
        line_vao.release()

        # 3D Textured Quads: Central Mr. Teehee Head + 4 Ragdoll Heads + Face-Flakes
        face_centers = [head_offset]
        face_sizes = [1.15 + 0.18 * low]
        face_cols = [np.array([1.0, 1.0, 1.0, 0.98], dtype="f4")]

        for r_idx in range(ragdolls.count):
            face_centers.append(ragdolls.pos[r_idx, 0])
            face_sizes.append(0.42)
            face_cols.append(np.array([0.9, 0.95, 1.0, 0.95], dtype="f4"))

        # Face-flakes
        ff_pos = snow.pos[snow.is_face]
        for p in ff_pos:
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
        fq_vao = ctx.vertex_array(prog_quad3d, [(fq_vbo, "3f 2f 4f", "in_pos", "in_uv", "in_col")])
        tex_face.use(location=0)
        prog_quad3d["u_mvp"].write(mvp.tobytes())
        prog_quad3d["u_use_tex"].value = 1.0
        fq_vao.render(moderngl.TRIANGLES)
        fq_vbo.release()
        fq_vao.release()

        # 3D Snow Crystal Particles
        sn_pos = snow.pos[~snow.is_face]
        sn_sizes = np.full(len(sn_pos), 0.055, dtype="f4")
        sn_cols = np.tile(np.array([0.75, 0.92, 1.0, 0.72], dtype="f4"), (len(sn_pos), 1))
        sn_quads = build_billboard_quads(sn_pos, sn_sizes, sn_cols, aspect=1.0)
        sn_vbo = ctx.buffer(sn_quads.tobytes())
        sn_vao = ctx.vertex_array(prog_quad3d, [(sn_vbo, "3f 2f 4f", "in_pos", "in_uv", "in_col")])
        prog_quad3d["u_use_tex"].value = 0.0
        sn_vao.render(moderngl.TRIANGLES)
        sn_vbo.release()
        sn_vao.release()

        ctx.disable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)

        # --- 2. Volumetric God Rays Post-Pass ---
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
        err = open("/tmp/ffmpeg_stage7.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
