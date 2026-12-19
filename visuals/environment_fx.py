"""RTX 3070 Ti Offline Cinema Environment FX for Shadow Forest (ModernGL 3.3).

Includes:
  1. ShadowMapRenderer   - 2048x2048 directional depth shadow map with 9-tap PCF soft shadows
  2. GrassField          - 140,000 GPU-instanced 5-blade curved grass & undergrowth tufts w/ wind, foot-trample, & shadows
  3. GodRaySystem        - 72 Fresnel volumetric aurora light shafts + 650 instanced pastel pink/blue/green fireflies + low ground mist
  4. Leaf-Card Foliage   - Lush 14-card alpha-cutout leafy tree canopies
  5. RoseBulbField       - Procedural Flowery Carrot-Bulb Rose landmarks (sparse, uncluttered)
  6. BloomPostProcessor  - 4x MSAA RGBA16F HDR scene FBO + 3-tier multi-scale bloom + ACES filmic tone-mapping
"""

import math
import numpy as np
import moderngl
from PIL import Image, ImageDraw

from rig import mat4_rot_x, mat4_rot_y, mat4_rot_z, mat4_scale, mat4_translate


def _mat4_ortho(l: float, r: float, b: float, t: float, n: float, f: float) -> np.ndarray:
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = 2.0 / (r - l)
    m[1, 1] = 2.0 / (t - b)
    m[2, 2] = -2.0 / (f - n)
    m[0, 3] = -(r + l) / (r - l)
    m[1, 3] = -(t + b) / (t - b)
    m[2, 3] = -(f + n) / (f - n)
    m[3, 3] = 1.0
    return m


def _mat4_look_at_dir(eye: np.ndarray, tgt: np.ndarray) -> np.ndarray:
    f = tgt - eye
    f = f / (float(np.linalg.norm(f)) + 1e-6)
    up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    s = np.cross(f, up)
    s = s / (float(np.linalg.norm(s)) + 1e-6)
    u = np.cross(s, f)
    m = np.eye(4, dtype=np.float32)
    m[0, :3] = s
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3] = -float(np.dot(s, eye))
    m[1, 3] = -float(np.dot(u, eye))
    m[2, 3] = float(np.dot(f, eye))
    return m


# ---------------------------------------------------------------------------
# 1. Real Dynamic 2048x2048 PCF Soft Shadow Map Renderer
# ---------------------------------------------------------------------------

SHADOW_VERT = """
#version 330
in vec3 in_pos;
in vec2 in_uv;
uniform mat4 u_light_mvp;
out vec2 v_uv;
void main() {
    v_uv = in_uv;
    gl_Position = u_light_mvp * vec4(in_pos, 1.0);
}
"""

SHADOW_FRAG = """
#version 330
in vec2 v_uv;
uniform sampler2D u_tex;
uniform int u_use_tex;
void main() {
    if (u_use_tex == 1) {
        if (texture(u_tex, v_uv).a < 0.35) discard;
    }
}
"""


class ShadowMapRenderer:
    """2048x2048 directional shadow map tracking the player clearing."""

    def __init__(self, ctx: moderngl.Context, mesh_vbos: dict, size: int = 2048):
        self.ctx = ctx
        self.mesh_vbos = mesh_vbos
        self.size = size
        self.depth_tex = ctx.depth_texture((size, size))
        self.depth_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.depth_tex.repeat_x = False
        self.depth_tex.repeat_y = False
        self.depth_tex.compare_func = ""
        self.fbo = ctx.framebuffer(depth_attachment=self.depth_tex)
        self.prog = ctx.program(vertex_shader=SHADOW_VERT, fragment_shader=SHADOW_FRAG)
        self._vao_cache = {}
        self.light_vp = np.eye(4, dtype=np.float32)

    def _get_vao(self, base_vao):
        key = id(base_vao)
        vao = self._vao_cache.get(key)
        if vao is None:
            vbo = self.mesh_vbos.get(key)
            if vbo is None:
                return None
            vao = self.ctx.vertex_array(self.prog, [(vbo, "3f 12x 2f 12x", "in_pos", "in_uv")])
            self._vao_cache[key] = vao
        return vao

    def begin(self, focus_pos) -> np.ndarray:
        fx, fy, fz = float(focus_pos[0]), float(focus_pos[1]), float(focus_pos[2])
        # Snap shadow frustum to texel grid to prevent shadow-edge shimmering!
        texel = 48.0 / float(self.size)
        fx = round(fx / texel) * texel
        fz = round(fz / texel) * texel
        ldir = np.array([0.30, 0.90, 0.40], dtype=np.float32)
        ldir = ldir / float(np.linalg.norm(ldir))
        tgt = np.array([fx, fy, fz], dtype=np.float32)
        leye = tgt + ldir * 32.0
        lview = _mat4_look_at_dir(leye, tgt)
        lproj = _mat4_ortho(-24.0, 24.0, -24.0, 24.0, 2.0, 72.0)
        self.light_vp = lproj @ lview
        self.fbo.use()
        self.fbo.clear(depth=1.0)
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.fbo.depth_mask = True
        return self.light_vp

    def draw_caster(self, base_vao, model_mat: np.ndarray, tex=None) -> None:
        svao = self._get_vao(base_vao)
        if svao is None:
            return
        lmvp = self.light_vp @ model_mat
        self.prog["u_light_mvp"].write(lmvp.T.tobytes())
        if tex is not None:
            tex.use(0)
            self.prog["u_tex"].value = 0
            self.prog["u_use_tex"].value = 1
        else:
            self.prog["u_use_tex"].value = 0
        svao.render()


# ---------------------------------------------------------------------------
# 2. 140,000 GPU-Instanced 5-Blade Wind-Swaying & Shadow-Receiving Carpet Grass
# ---------------------------------------------------------------------------

GRASS_VERT = """
#version 330
in vec3 in_pos;
in vec3 in_col;
in float in_h;

in vec3 inst_pos;
in float inst_scale;
in float inst_rot;
in float inst_phase;

uniform mat4 u_vp;
uniform mat4 u_light_vp;
uniform float u_time;
uniform vec3 u_trample0;
uniform vec3 u_trample1;

out vec3 v_col;
out vec3 v_world_pos;
out vec4 v_light_pos;
out float v_h;
out float v_phase;

void main() {
    float c = cos(inst_rot);
    float s = sin(inst_rot);
    vec3 lp = vec3(in_pos.x * c - in_pos.z * s, in_pos.y, in_pos.x * s + in_pos.z * c) * inst_scale;

    // Multi-octave rolling wind gusts across the meadow carpet
    float gust = sin(u_time * 2.15 + inst_pos.x * 0.26 + inst_pos.z * 0.21 + inst_phase)
               + 0.48 * sin(u_time * 4.1 + inst_pos.x * 0.62 - inst_pos.z * 0.46)
               + 0.22 * cos(u_time * 6.5 + inst_phase * 2.0);
    float bend = in_h * in_h;
    lp.x += gust * 0.15 * inst_scale * bend;
    lp.z += gust * 0.09 * inst_scale * bend;

    vec3 wp = inst_pos + lp;

    // Real-time character foot-trample parting!
    vec2 d0 = wp.xz - u_trample0.xz;
    float l0 = length(d0);
    if (l0 < 1.45 && l0 > 0.001) {
        float push0 = pow(1.0 - l0 / 1.45, 1.45) * 0.68 * bend;
        wp.xz += (d0 / l0) * push0;
        wp.y -= push0 * 0.44;
    }
    vec2 d1 = wp.xz - u_trample1.xz;
    float l1 = length(d1);
    if (l1 < 1.65 && l1 > 0.001) {
        float push1 = pow(1.0 - l1 / 1.65, 1.45) * 0.74 * bend;
        wp.xz += (d1 / l1) * push1;
        wp.y -= push1 * 0.46;
    }

    v_world_pos = wp;
    v_light_pos = u_light_vp * vec4(wp, 1.0);
    v_col = in_col;
    v_h = in_h;
    v_phase = inst_phase;
    gl_Position = u_vp * vec4(wp, 1.0);
}
"""

GRASS_FRAG = """
#version 330
in vec3 v_col;
in vec3 v_world_pos;
in vec4 v_light_pos;
in float v_h;
in float v_phase;

uniform vec3 u_cam_pos;
uniform vec3 u_fog_col;
uniform float u_fog_density;
uniform sampler2D u_shadow_map;
uniform int u_use_shadow;

out vec4 f_color;

float sample_shadow(vec4 lpos) {
    if (u_use_shadow == 0) return 1.0;
    vec3 proj = lpos.xyz / lpos.w;
    proj = proj * 0.5 + 0.5;
    if (proj.x < 0.01 || proj.x > 0.99 || proj.y < 0.01 || proj.y > 0.99 || proj.z > 1.0) return 1.0;
    float sh = 0.0;
    vec2 texel = vec2(1.0 / 2048.0);
    for (int dx = -1; dx <= 1; dx++) {
        for (int dy = -1; dy <= 1; dy++) {
            float d = texture(u_shadow_map, proj.xy + vec2(dx, dy) * texel * 1.35).r;
            sh += (proj.z - 0.0022 > d) ? 0.48 : 1.0;
        }
    }
    return sh / 9.0;
}

void main() {
    float sh = sample_shadow(v_light_pos);
    // Rich multi-tone meadow variation (deep emerald-sage -> pastel mint -> soft lavender-blush tips!)
    float patch_v = fract(sin(dot(floor(v_world_pos.xz * 0.45), vec2(12.9898, 78.233))) * 43758.5453);
    float tuft_v = fract(v_phase * 3.71);
    float ao = mix(0.24, 0.96, pow(v_h, 0.72));
    vec3 sage_c = v_col * vec3(0.72, 0.92, 0.80);
    vec3 mint_c = v_col * vec3(0.96, 1.00, 0.94);
    vec3 lav_c  = mix(v_col, vec3(0.80, 0.74, 0.92), 0.30 * v_h);
    vec3 base_c = mix(sage_c, mint_c, patch_v);
    base_c = mix(base_c, lav_c, smoothstep(0.60, 0.95, tuft_v) * 0.50);

    float flower_roll = fract(v_phase * 13.73 + floor(v_world_pos.x * 2.0) * 0.17);
    float is_bud = step(0.915, flower_roll) * smoothstep(0.64, 0.82, v_h);
    if (is_bud > 0.01) {
        float c_pick = fract(v_phase * 5.31);
        vec3 bud_col = (c_pick < 0.36) ? vec3(1.00, 0.70, 0.88) :
                       (c_pick < 0.68) ? vec3(1.00, 0.72, 0.56) :
                                         vec3(0.96, 0.32, 0.48);
        base_c = mix(base_c, bud_col * 1.25, is_bud);
    }
    // Balanced dewy moonlight sheen (no longer blowing out to HDR white over the flowers!)
    vec3 tip_glow = vec3(0.96, 0.66, 0.90) * (v_h * v_h * 0.14 * sh) + vec3(0.84, 0.98, 0.92) * (pow(v_h, 4.0) * 0.09 * sh);
    vec3 lit = base_c * ao * (0.40 + 0.56 * sh) + tip_glow + base_c * (is_bud * 0.46);

    float cam_dist = length(u_cam_pos - v_world_pos);
    float fog_f = clamp(1.0 - exp(-pow(cam_dist * u_fog_density, 2.0)), 0.0, 0.94);
    vec3 col = mix(lit, u_fog_col, fog_f);
    float dist_fade = 1.0 - smoothstep(28.0, 44.0, cam_dist);
    if (dist_fade < 0.02) discard;
    f_color = vec4(max(col, vec3(0.0)), dist_fade);
}
"""


class GrassField:
    """140,000 GPU-instanced 5-blade curved grass & undergrowth tufts with real shadow reception!"""

    def __init__(self, ctx: moderngl.Context, terrain_h_fn, is_pond_fn=None, seed: int = 777, target_count: int = 185000):
        self.ctx = ctx
        self.prog = ctx.program(vertex_shader=GRASS_VERT, fragment_shader=GRASS_FRAG)

        # Build a lush 5-blade multi-height curved pastel-green grass & undergrowth tuft!
        verts = []
        base_c = (0.34, 0.56, 0.44)
        mid_c  = (0.50, 0.80, 0.62)
        tip_c  = (0.74, 0.96, 0.82)
        tip_l  = (0.84, 0.80, 0.98)  # occasional soft pastel lavender-tipped blade
        blade_specs = [
            (0.00, 0.00, 0.00, 0.044, 0.50, 0.09, tip_c),
            (1.26, 0.05, 0.03, 0.040, 0.46, 0.10, tip_c),
            (2.51, -0.05, 0.04, 0.038, 0.56, 0.12, tip_l),
            (3.77, 0.03, -0.05, 0.036, 0.32, 0.07, tip_c),
            (5.03, -0.04, -0.04, 0.036, 0.36, 0.08, tip_c),
        ]
        for ang, ox, oz, w0, h_max, lean, tc in blade_specs:
            ca, sa = math.cos(ang), math.sin(ang)
            w1 = w0 * 0.52
            y1 = h_max * 0.48
            p0l = (ox - w0 * ca, 0.0, oz - w0 * sa)
            p0r = (ox + w0 * ca, 0.0, oz + w0 * sa)
            p1l = (ox - w1 * ca + lean * 0.42 * sa, y1, oz - w1 * sa + lean * 0.42 * ca)
            p1r = (ox + w1 * ca + lean * 0.42 * sa, y1, oz + w1 * sa + lean * 0.42 * ca)
            p2  = (ox + lean * sa, h_max, oz + lean * ca)
            for p, c, h in (
                (p0l, base_c, 0.0), (p0r, base_c, 0.0), (p1r, mid_c, 0.5),
                (p0l, base_c, 0.0), (p1r, mid_c, 0.5),  (p1l, mid_c, 0.5),
                (p1l, mid_c, 0.5),  (p1r, mid_c, 0.5),  (p2, tc, 1.0),
            ):
                verts.extend([p[0], p[1], p[2], c[0], c[1], c[2], h])

        self.vbo_blade = ctx.buffer(np.array(verts, dtype=np.float32).tobytes())

        # Vectorized scatter of 140,000 grass tufts across the Shadow Forest corridor!
        rng = np.random.default_rng(seed)
        n_try = int(target_count * 1.25)
        xs = rng.uniform(-28.0, 28.0, size=n_try).astype(np.float32)
        zs = rng.uniform(-265.0, 16.0, size=n_try).astype(np.float32)
        # Gentle worn trail thinning right at x=0
        keep = ~((np.abs(xs) < 1.05) & (rng.random(n_try) < 0.55))
        xs, zs = xs[keep], zs[keep]
        if is_pond_fn is not None:
            p_mask = np.array([not is_pond_fn(float(x), float(z)) for x, z in zip(xs, zs)], dtype=bool)
            xs, zs = xs[p_mask], zs[p_mask]
        xs = xs[:target_count]
        zs = zs[:target_count]
        n_ok = len(xs)
        ys = np.array([float(terrain_h_fn(float(x), float(z))) - 0.02 for x, z in zip(xs, zs)], dtype=np.float32)
        scs = rng.uniform(0.62, 1.48, size=n_ok).astype(np.float32)
        rots = rng.uniform(0.0, 2.0 * math.pi, size=n_ok).astype(np.float32)
        phs = rng.uniform(0.0, 6.28, size=n_ok).astype(np.float32)

        inst_arr = np.column_stack([xs, ys, zs, scs, rots, phs]).astype(np.float32)
        self.count = n_ok
        self.vbo_inst = ctx.buffer(inst_arr.tobytes())
        self.vao = ctx.vertex_array(
            self.prog,
            [
                (self.vbo_blade, "3f 3f 1f", "in_pos", "in_col", "in_h"),
                (self.vbo_inst, "3f 1f 1f 1f/i", "inst_pos", "inst_scale", "inst_rot", "inst_phase"),
            ],
        )

    def render(self, vp_mat: np.ndarray, t: float, cam_pos, fog_col: tuple, fog_density: float,
               trample0=(999.0, 0.0, 999.0), trample1=(999.0, 0.0, 999.0),
               light_vp: np.ndarray = None, shadow_tex=None) -> None:
        self.prog["u_vp"].write(vp_mat.T.tobytes())
        self.prog["u_time"].value = float(t)
        self.prog["u_cam_pos"].write(np.array(cam_pos, dtype=np.float32).tobytes())
        self.prog["u_fog_col"].write(np.array(fog_col, dtype=np.float32).tobytes())
        self.prog["u_fog_density"].value = float(fog_density)
        self.prog["u_trample0"].write(np.array(trample0, dtype=np.float32).tobytes())
        self.prog["u_trample1"].write(np.array(trample1, dtype=np.float32).tobytes())
        if light_vp is not None and shadow_tex is not None:
            self.prog["u_light_vp"].write(light_vp.T.tobytes())
            shadow_tex.use(2)
            self.prog["u_shadow_map"].value = 2
            self.prog["u_use_shadow"].value = 1
        else:
            self.prog["u_light_vp"].write(np.eye(4, dtype=np.float32).T.tobytes())
            self.prog["u_use_shadow"].value = 0
        self.vao.render(instances=self.count)


# ---------------------------------------------------------------------------
# 3. Dense Volumetric Aurora God Rays + 650 Instanced Pastel Pink/Blue/Green Fireflies + Low Ground Mist
# ---------------------------------------------------------------------------

GODRAY_VERT = """
#version 330
in vec3 in_pos;
in vec3 in_norm;
in float in_v;

uniform mat4 u_vp;
uniform mat4 u_model;

out vec3 v_world_pos;
out vec3 v_norm;
out float v_v;

void main() {
    vec4 wp = u_model * vec4(in_pos, 1.0);
    v_world_pos = wp.xyz;
    v_norm = normalize(mat3(u_model) * in_norm);
    v_v = in_v;
    gl_Position = u_vp * wp;
}
"""

GODRAY_FRAG = """
#version 330
in vec3 v_world_pos;
in vec3 v_norm;
in float v_v;

uniform vec3 u_cam_pos;
uniform vec3 u_col;
uniform float u_time;
uniform float u_phase;
uniform float u_alpha;

out vec4 f_color;

void main() {
    vec3 V = normalize(u_cam_pos - v_world_pos);
    float edge = pow(abs(dot(normalize(v_norm), V)), 2.1);
    float v_fade = smoothstep(0.0, 0.24, v_v) * smoothstep(1.0, 0.58, v_v);
    float shimmer = 0.72 + 0.28 * sin(u_time * 1.35 + u_phase + v_v * 5.2 + v_world_pos.x * 0.4);
    float cam_dist = length(u_cam_pos - v_world_pos);
    float dist_fade = smoothstep(2.8, 7.5, cam_dist) * (1.0 - smoothstep(30.0, 56.0, cam_dist));
    float a = edge * v_fade * shimmer * dist_fade * u_alpha;
    if (a < 0.003) discard;
    f_color = vec4(u_col * 1.45, a);
}
"""

FIREFLY_VERT = """
#version 330
in vec2 in_quad;

in vec3 inst_pos;
in vec3 inst_col;
in float inst_phase;
in float inst_size;

uniform mat4 u_vp;
uniform vec3 u_cam_right;
uniform vec3 u_cam_up;
uniform float u_time;

out vec2 v_uv;
out vec3 v_col;
out float v_pulse;

void main() {
    vec3 wp = inst_pos;
    wp.x += sin(u_time * 0.85 + inst_phase) * 0.72;
    wp.y += sin(u_time * 1.55 + inst_phase * 1.7) * 0.42;
    wp.z += cos(u_time * 0.74 + inst_phase * 1.3) * 0.72;
    float pulse = 0.45 + 0.55 * sin(u_time * 3.6 + inst_phase * 2.5);
    float r = inst_size * (0.72 + 0.48 * pulse);
    vec3 pos = wp + u_cam_right * (in_quad.x * r) + u_cam_up * (in_quad.y * r);
    v_uv = in_quad;
    v_col = inst_col;
    v_pulse = pulse;
    gl_Position = u_vp * vec4(pos, 1.0);
}
"""

FIREFLY_FRAG = """
#version 330
in vec2 v_uv;
in vec3 v_col;
in float v_pulse;

out vec4 f_color;

void main() {
    float d = length(v_uv);
    if (d > 1.0) discard;
    // Rich pastel pink/blue/green bokeh aura with soft inner core (preserves pastel hues through ACES bloom!)
    float core = exp(-d * d * 6.5);
    float halo = pow(1.0 - d, 2.0) * 0.72;
    vec3 col = mix(v_col, vec3(1.0), core * 0.18) * (1.30 + 0.45 * v_pulse);
    float a = (core + halo) * (0.62 + 0.38 * v_pulse);
    f_color = vec4(col, a);
}
"""

MIST_VERT = """
#version 330
in vec2 in_quad;

in vec3 inst_pos;
in float inst_rad;
in float inst_phase;

uniform mat4 u_vp;
uniform float u_time;

out vec2 v_uv;
out vec3 v_world_pos;
out float v_phase;

void main() {
    vec3 wp = inst_pos;
    wp.x += sin(u_time * 0.22 + inst_phase) * 1.8;
    wp.z += cos(u_time * 0.18 + inst_phase) * 1.4;
    wp.x += in_quad.x * inst_rad;
    wp.z += in_quad.y * inst_rad;
    v_uv = in_quad;
    v_world_pos = wp;
    v_phase = inst_phase;
    gl_Position = u_vp * vec4(wp, 1.0);
}
"""

MIST_FRAG = """
#version 330
in vec2 v_uv;
in vec3 v_world_pos;
in float v_phase;

uniform vec3 u_cam_pos;
uniform float u_time;

out vec4 f_color;

void main() {
    float d = length(v_uv);
    if (d > 1.0) discard;
    float radial = pow(1.0 - d, 2.4);
    float wisp = 0.65 + 0.35 * sin(v_world_pos.x * 0.55 + u_time * 0.45 + v_phase) * cos(v_world_pos.z * 0.50 - u_time * 0.35);
    float cam_dist = length(u_cam_pos - v_world_pos);
    float dist_fade = smoothstep(3.5, 9.0, cam_dist) * (1.0 - smoothstep(26.0, 48.0, cam_dist));
    float a = radial * wisp * dist_fade * 0.13;
    if (a < 0.003) discard;
    vec3 mist_col = vec3(0.42, 0.28, 0.52);
    f_color = vec4(mist_col, a);
}
"""


class GodRaySystem:
    """72 Volumetric Aurora God Rays + 650 Instanced Pastel Pink/Blue/Green Fireflies + Low Ground Mist."""

    def __init__(self, ctx: moderngl.Context, terrain_h_fn, seed: int = 909):
        self.ctx = ctx
        self.prog = ctx.program(vertex_shader=GODRAY_VERT, fragment_shader=GODRAY_FRAG)
        self.ff_prog = ctx.program(vertex_shader=FIREFLY_VERT, fragment_shader=FIREFLY_FRAG)
        self.mist_prog = ctx.program(vertex_shader=MIST_VERT, fragment_shader=MIST_FRAG)

        # Open tapered god-ray cone
        segs = 20
        r_top, r_bot, h_top, h_bot = 0.62, 2.65, 13.5, -0.5
        verts = []
        for si in range(segs):
            a0 = (si / segs) * 2.0 * math.pi
            a1 = ((si + 1) / segs) * 2.0 * math.pi
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            t0, t1 = (c0 * r_top, h_top, s0 * r_top), (c1 * r_top, h_top, s1 * r_top)
            b0, b1 = (c0 * r_bot, h_bot, s0 * r_bot), (c1 * r_bot, h_bot, s1 * r_bot)
            n0, n1 = (c0, 0.14, s0), (c1, 0.14, s1)
            for p, n, v in ((t0, n0, 0.0), (b0, n0, 1.0), (b1, n1, 1.0), (t0, n0, 0.0), (b1, n1, 1.0), (t1, n1, 0.0)):
                verts.extend([p[0], p[1], p[2], n[0], n[1], n[2], v])
        self.vbo = ctx.buffer(np.array(verts, dtype=np.float32).tobytes())
        self.vao = ctx.vertex_array(self.prog, [(self.vbo, "3f 3f 1f", "in_pos", "in_norm", "in_v")])

        rng = np.random.default_rng(seed)
        self.shafts = []
        ray_palette = [
            (1.00, 0.52, 0.86),  # aurora pink
            (0.76, 0.56, 1.00),  # aurora violet
            (0.68, 0.86, 1.00),  # soft aurora sky-blue
            (1.00, 0.78, 0.92),  # warm pastel rose
        ]
        for k in range(105):
            z = 4.0 - k * 2.55 + float(rng.uniform(-1.2, 1.2))
            x = float(rng.uniform(-18.0, 18.0))
            if abs(x) < 1.8:
                x += 2.8 if x >= 0 else -2.8
            y = float(terrain_h_fn(x, z))
            col = ray_palette[k % len(ray_palette)]
            sc = float(rng.uniform(0.65, 1.45))
            ph = float(rng.uniform(0.0, 6.28))
            self.shafts.append((x, y, z, sc, col, ph))

        # 650 GPU-Instanced Pastel Pink, Pastel Blue, & Pastel Green Fireflies!
        quad = ctx.buffer(np.array([-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1], dtype=np.float32).tobytes())
        ff_palette = [
            (1.00, 0.38, 0.78),  # vibrant pastel pink
            (0.36, 0.78, 1.00),  # vibrant pastel blue
            (0.38, 1.00, 0.66),  # vibrant pastel green
        ]
        ff_data = []
        for k in range(950):
            fx = float(rng.uniform(-22.0, 22.0))
            fz = float(rng.uniform(-262.0, 14.0))
            fy = float(terrain_h_fn(fx, fz)) + float(rng.uniform(0.32, 4.4))
            c = ff_palette[k % 3]
            fph = float(rng.uniform(0.0, 6.28))
            fsz = float(rng.uniform(0.075, 0.165))
            ff_data.append((fx, fy, fz, c[0], c[1], c[2], fph, fsz))
        self.ff_count = len(ff_data)
        self.ff_vbo = ctx.buffer(np.array(ff_data, dtype=np.float32).tobytes())
        self.ff_vao = ctx.vertex_array(
            self.ff_prog,
            [
                (quad, "2f", "in_quad"),
                (self.ff_vbo, "3f 3f 1f 1f/i", "inst_pos", "inst_col", "inst_phase", "inst_size"),
            ],
        )

        # 64 Low-Lying Drifting Silent-Hill Ground Mist Ribbons!
        mist_data = []
        for k in range(96):
            mx = float(rng.uniform(-20.0, 20.0))
            mz = float(rng.uniform(-258.0, 10.0))
            my = float(terrain_h_fn(mx, mz)) + float(rng.uniform(0.28, 0.82))
            mrad = float(rng.uniform(4.2, 8.8))
            mph = float(rng.uniform(0.0, 6.28))
            mist_data.append((mx, my, mz, mrad, mph))
        self.mist_count = len(mist_data)
        self.mist_vbo = ctx.buffer(np.array(mist_data, dtype=np.float32).tobytes())
        self.mist_vao = ctx.vertex_array(
            self.mist_prog,
            [
                (quad, "2f", "in_quad"),
                (self.mist_vbo, "3f 1f 1f/i", "inst_pos", "inst_rad", "inst_phase"),
            ],
        )

    def render(self, vp_mat: np.ndarray, t: float, cam_pos, fbo, cam_right=None, cam_up=None) -> None:
        fbo.depth_mask = False

        # 1. Low-lying drifting ground mist (soft alpha blend)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self.mist_prog["u_vp"].write(vp_mat.T.tobytes())
        self.mist_prog["u_cam_pos"].write(np.array(cam_pos, dtype=np.float32).tobytes())
        self.mist_prog["u_time"].value = float(t)
        self.mist_vao.render(instances=self.mist_count)

        # 2. Additive Volumetric Aurora God Rays
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE
        self.prog["u_vp"].write(vp_mat.T.tobytes())
        self.prog["u_cam_pos"].write(np.array(cam_pos, dtype=np.float32).tobytes())
        self.prog["u_time"].value = float(t)
        cx, cz = float(cam_pos[0]), float(cam_pos[2])
        for x, y, z, sc, col, ph in self.shafts:
            if abs(z - cz) > 52.0 or abs(x - cx) > 38.0:
                continue
            drift = math.sin(t * 0.25 + ph) * 0.45
            m = mat4_translate(x + drift, y, z) @ mat4_rot_z(-0.24) @ mat4_rot_x(0.16) @ mat4_scale(sc, 1.0, sc)
            self.prog["u_model"].write(m.T.tobytes())
            self.prog["u_col"].write(np.array(col, dtype=np.float32).tobytes())
            self.prog["u_phase"].value = ph
            self.prog["u_alpha"].value = 0.13
            self.vao.render()

        # 3. 650 GPU-Instanced Pastel Pink, Blue, & Green Fireflies!
        if cam_right is not None and cam_up is not None:
            self.ff_prog["u_vp"].write(vp_mat.T.tobytes())
            self.ff_prog["u_cam_right"].write(np.array(cam_right, dtype=np.float32).tobytes())
            self.ff_prog["u_cam_up"].write(np.array(cam_up, dtype=np.float32).tobytes())
            self.ff_prog["u_time"].value = float(t)
            self.ff_vao.render(instances=self.ff_count)

        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        fbo.depth_mask = True

    def draw_fireflies(self, draw_fn, puff_mesh, t: float, cam_pos) -> None:
        # Kept as no-op shim for compatibility; fireflies now render via 650-instance GPU bokeh pass in render()!
        pass


# ---------------------------------------------------------------------------
# 4. Lush 14-Card Alpha-Cutout Leafy Tree Canopies
# ---------------------------------------------------------------------------

def make_leaf_card_texture(size: int = 256, seed: int = 314) -> Image.Image:
    """Procedural 256x256 RGBA dense overlapping leafy frond cluster with aurora rim highlights."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)

    cx, cy = size * 0.5, size * 0.52
    for _ in range(7):
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        r = size * float(rng.uniform(0.24, 0.42))
        d.line([(cx, cy), (cx + math.cos(ang) * r, cy + math.sin(ang) * r)], fill=(44, 24, 44, 230), width=4)

    palettes = [
        (46, 20, 52, 255),
        (92, 42, 86, 255),
        (158, 76, 136, 255),
        (224, 132, 184, 255),
        (252, 182, 218, 255),
        (255, 224, 242, 255),
    ]
    for _ in range(96):
        dist_f = float(rng.uniform(0.02, 0.44))
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        lx = cx + math.cos(ang) * dist_f * size
        ly = cy + math.sin(ang) * dist_f * size
        lw = size * float(rng.uniform(0.056, 0.114))
        lh = size * float(rng.uniform(0.036, 0.070))
        p_idx = min(len(palettes) - 1, int(dist_f / 0.44 * len(palettes)) + (1 if rng.random() < 0.22 else 0))
        col = palettes[p_idx]
        leaf = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        ld = ImageDraw.Draw(leaf)
        # Soft dark drop-shadow behind each leaf/petal for genuine 3D foliage depth!
        ld.ellipse([32 - lw * 0.9 + 2, 32 - lh * 0.9 + 3, 32 + lw * 0.9 + 2, 32 + lh * 0.9 + 3], fill=(38, 16, 44, 150))
        ld.ellipse([32 - lw * 0.9, 32 - lh * 0.9, 32 + lw * 0.9, 32 + lh * 0.9], fill=col)
        ld.line([(32 - lw * 0.65, 32), (32 + lw * 0.65, 32)], fill=(255, 238, 248, 155), width=1)
        rot_l = leaf.rotate(float(rng.uniform(0.0, 360.0)), resample=Image.BILINEAR)
        im.alpha_composite(rot_l, (int(lx - 32), int(ly - 32)))
    return im


def make_leaf_crown_cluster(radius: float = 1.32, col=(1.0, 0.94, 0.98), seed: int = 101) -> np.ndarray:
    """Deep, volumetric 20-card criss-crossing alpha-cutout foliage dome with core-to-rim AO!"""
    rng = np.random.default_rng(seed)
    verts = []

    def add_card(cx, cy, cz, w, h, yaw, pitch, tint):
        cyaw, syaw = math.cos(yaw), math.sin(yaw)
        cp, sp = math.cos(pitch), math.sin(pitch)
        pts = [(-w, -h, 0.0), (w, -h, 0.0), (w, h, 0.0), (-w, h, 0.0)]
        uvs = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
        wpts = []
        for x, y, z in pts:
            y1 = y * cp - z * sp
            z1 = y * sp + z * cp
            x2 = x * cyaw + z1 * syaw
            z2 = -x * syaw + z1 * cyaw
            wpts.append((cx + x2, cy + y1, cz + z2))
        nx, ny, nz = float(cx * 0.45), max(0.32, float(cy * 0.65 + 0.55)), float(cz * 0.45)
        nl = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        c = (col[0] * tint, col[1] * tint, col[2] * tint)
        for i0, i1, i2 in ((0, 1, 2), (0, 2, 3), (0, 2, 1), (0, 3, 2)):
            for idx in (i0, i1, i2):
                p = wpts[idx]
                u, v = uvs[idx]
                verts.extend([p[0], p[1], p[2], nx, ny, nz, u, v, c[0], c[1], c[2]])

    # 6 dark inner core cards (deep foliage shadow!) + 14 sunlit outer dome cards for lush 3D volume!
    for ci in range(20):
        is_inner = ci < 6
        ang = (ci / (6.0 if is_inner else 14.0)) * 2.0 * math.pi + float(rng.uniform(-0.32, 0.32))
        r = radius * (float(rng.uniform(0.05, 0.22)) if is_inner else float(rng.uniform(0.24, 0.52)))
        ox = math.cos(ang) * r
        oz = math.sin(ang) * r
        oy = float(rng.uniform(-0.22, 0.14) if is_inner else rng.uniform(-0.22, 0.44)) * radius
        cw = radius * (float(rng.uniform(0.58, 0.78)) if is_inner else float(rng.uniform(0.68, 0.96)))
        ch = radius * (float(rng.uniform(0.52, 0.72)) if is_inner else float(rng.uniform(0.60, 0.88)))
        pitch = float(rng.uniform(-0.68, 0.68)) if ci < 15 else float(rng.uniform(1.02, 1.48))
        tint = float(rng.uniform(0.50, 0.66)) if is_inner else float(rng.uniform(0.84, 1.14))
        add_card(ox, oy, oz, cw, ch, ang + 0.5, pitch, tint)

    return np.array(verts, dtype=np.float32)


# ---------------------------------------------------------------------------
# 5. Flowery Carrot-Bulb Rose Landmarks (Sparse, Uncluttered)
# ---------------------------------------------------------------------------

def _make_ruffled_petal_mesh(length: float, width: float, curl: float, col_base: tuple, col_tip: tuple) -> np.ndarray:
    segs_u, segs_v = 8, 6
    grid = []
    for iu in range(segs_u + 1):
        u = iu / segs_u
        w_u = width * (0.16 + 0.95 * math.sin(u * math.pi * 0.86) ** 0.72)
        z_u = u * length
        y_arch = math.sin(u * math.pi * 0.75) * (length * 0.34) - (u * u) * curl
        row = []
        for iv in range(segs_v + 1):
            v_tex = iv / segs_v
            v = v_tex * 2.0 - 1.0
            x = v * w_u * 0.5
            cup = (v * v) * 0.055 * (1.0 - 0.5 * u)
            ruffle = math.sin(v * 4.2 + u * 3.0) * 0.032 * (u ** 1.3)
            y = y_arch + cup + ruffle
            c = (
                col_base[0] * (1.0 - u) + col_tip[0] * u,
                col_base[1] * (1.0 - u) + col_tip[1] * u,
                col_base[2] * (1.0 - u) + col_tip[2] * u,
            )
            row.append((x, y, z_u, c, v_tex, u))
        grid.append(row)

    verts = []
    for iu in range(segs_u):
        for iv in range(segs_v):
            p00, p10 = grid[iu][iv], grid[iu + 1][iv]
            p11, p01 = grid[iu + 1][iv + 1], grid[iu][iv + 1]
            e1 = np.array([p10[0] - p00[0], p10[1] - p00[1], p10[2] - p00[2]])
            e2 = np.array([p01[0] - p00[0], p01[1] - p00[1], p01[2] - p00[2]])
            n = np.cross(e2, e1)
            n = n / (float(np.linalg.norm(n)) + 1e-6)
            for tri in ((p00, p10, p11), (p00, p11, p01), (p00, p11, p10), (p00, p01, p11)):
                for p in tri:
                    verts.extend([p[0], p[1], p[2], float(n[0]), float(n[1]), float(n[2]), p[4], p[5], p[3][0], p[3][1], p[3][2]])
    return np.array(verts, dtype=np.float32)


def build_rose_bulb_meshes(upload_mesh, make_lathe) -> dict:
    bulb_col = (0.98, 0.86, 0.82)
    neck_col = (0.90, 0.74, 0.76)
    bulb = upload_mesh(make_lathe([
        (0.06, -0.04), (0.22, 0.04), (0.27, 0.14), (0.24, 0.26),
        (0.16, 0.37), (0.10, 0.46), (0.09, 0.54), (0.12, 0.60),
    ], segs=12, color=bulb_col, rx_scale=1.04, rz_scale=0.96, uv_u_repeat=2.0))
    neck_wrap = upload_mesh(make_lathe([
        (0.14, 0.36), (0.11, 0.46), (0.13, 0.56),
    ], segs=8, color=neck_col, uv_u_repeat=2.0))
    # Lush MHW sweeping tropical basal leaves & curled green calyx sepals!
    basal_leaf = upload_mesh(_make_ruffled_petal_mesh(
        length=0.86, width=0.40, curl=0.22,
        col_base=(0.74, 0.94, 0.82), col_tip=(0.88, 1.00, 0.92),
    ))
    calyx_sepal = upload_mesh(_make_ruffled_petal_mesh(
        length=0.44, width=0.22, curl=0.26,
        col_base=(0.68, 0.92, 0.78), col_tip=(0.84, 0.98, 0.88),
    ))
    # 3-Tier sculpted translucent rose bloom (bright pastel base so tex_petal shines with luminous dewy glow!)
    outer_petal = upload_mesh(_make_ruffled_petal_mesh(
        length=0.72, width=0.58, curl=0.14,
        col_base=(1.00, 0.88, 0.94), col_tip=(1.00, 0.97, 0.99),
    ))
    mid_petal = upload_mesh(_make_ruffled_petal_mesh(
        length=0.48, width=0.42, curl=-0.16,
        col_base=(1.00, 0.76, 0.88), col_tip=(1.00, 0.94, 0.98),
    ))
    inner_petal = upload_mesh(_make_ruffled_petal_mesh(
        length=0.30, width=0.28, curl=-0.24,
        col_base=(1.00, 0.66, 0.82), col_tip=(1.00, 0.92, 0.96),
    ))
    rose_core = upload_mesh(make_lathe([
        (0.06, 0.00), (0.15, 0.09), (0.16, 0.20), (0.11, 0.30), (0.04, 0.36), (0.01, 0.38),
    ], segs=10, color=(0.98, 0.42, 0.66), rx_scale=1.05, rz_scale=0.95, uv_u_repeat=2.0))
    # Bioluminescent glowing stamens & drifting pollen spore motes!
    stamen_stem = upload_mesh(make_lathe([
        (0.012, 0.00), (0.009, 0.14), (0.006, 0.28),
    ], segs=5, color=(1.00, 0.88, 0.74)))
    stamen_tip = upload_mesh(make_lathe([
        (0.004, -0.022), (0.024, 0.0), (0.004, 0.022),
    ], segs=6, color=(1.00, 0.94, 0.62)))
    pollen_mote = upload_mesh(make_lathe([
        (0.003, -0.018), (0.018, 0.0), (0.003, 0.018),
    ], segs=5, color=(1.00, 0.82, 0.94)))
    return {
        "bulb": bulb, "neck_wrap": neck_wrap,
        "basal_leaf": basal_leaf, "calyx_sepal": calyx_sepal,
        "outer_petal": outer_petal, "mid_petal": mid_petal, "inner_petal": inner_petal,
        "rose_core": rose_core, "stamen_stem": stamen_stem, "stamen_tip": stamen_tip,
        "pollen_mote": pollen_mote,
    }


class RoseBulbField:
    """Scatters sparse lush MHW-style Flowery Carrot-Bulb Rose landmarks beside the trail."""

    def __init__(self, terrain_h_fn, is_pond_fn=None, seed: int = 4242):
        rng = np.random.default_rng(seed)
        self.plants = []
        for z in np.arange(4.0, -255.0, -9.5):
            for side in (-1.0, 1.0):
                if rng.random() < 0.45:
                    continue
                x = side * float(rng.uniform(2.8, 11.5))
                pz = float(z + rng.uniform(-2.0, 2.0))
                if is_pond_fn is not None and is_pond_fn(x, pz):
                    continue
                y = float(terrain_h_fn(x, pz))
                sc = float(rng.uniform(0.75, 1.55))
                yaw = float(rng.uniform(0.0, 2.0 * math.pi))
                ph = float(rng.uniform(0.0, 6.28))
                self.plants.append((x, y, pz, sc, yaw, ph))

    def draw(self, draw_fn, meshes: dict, t: float, cam_pos) -> None:
        cx, cz = float(cam_pos[0]), float(cam_pos[2])
        _btex = meshes.get("bulb_tex")
        _ptex = meshes.get("petal_tex")
        _ltex = meshes.get("leaf_tex")
        for x, y, z, sc, yaw, ph in self.plants:
            if abs(z - cz) > 38.0 or abs(x - cx) > 30.0:
                continue
            sway_x = math.sin(t * 1.4 + ph) * 0.06
            sway_z = math.cos(t * 1.1 + ph) * 0.05
            base_m = mat4_translate(x, y, z) @ mat4_rot_y(yaw) @ mat4_rot_x(sway_x) @ mat4_rot_z(sway_z) @ mat4_scale(sc, sc, sc)
            draw_fn(meshes["bulb"], base_m, tex=_btex, emissive=0.06)
            draw_fn(meshes["neck_wrap"], base_m, tex=_btex, emissive=0.08)

            # 1. Sweeping lush basal tropical leaves radiating out from the bulb base
            for li in range(5):
                lang = (li / 5.0) * 2.0 * math.pi + 0.42
                l_sw = 0.06 * math.sin(t * 1.7 + ph + li * 1.3)
                lm = base_m @ mat4_translate(0.0, 0.08, 0.0) @ mat4_rot_y(lang) @ mat4_rot_x(0.32 + l_sw)
                draw_fn(meshes["basal_leaf"], lm, tex=_ltex, emissive=0.14)

            bloom_m = base_m @ mat4_translate(0.0, 0.55, 0.0)
            breathe = 1.0 + 0.05 * math.sin(t * 1.8 + ph)

            # 2. Curled leafy calyx sepals cradling the underside of the rose bloom
            for si in range(5):
                sang = (si / 5.0) * 2.0 * math.pi + 0.52
                sm = bloom_m @ mat4_translate(0.0, -0.02, 0.0) @ mat4_rot_y(sang) @ mat4_rot_x(0.55)
                draw_fn(meshes["calyx_sepal"], sm, tex=_ltex, emissive=0.16)

            # 3. 3-Tier sculpted translucent rose bloom (veined silky petals + luminous backlit subsurface glow!)
            for pi in range(5):
                ang = (pi / 5.0) * 2.0 * math.pi + 0.2
                pm = bloom_m @ mat4_rot_y(ang) @ mat4_rot_x(0.18 + 0.06 * math.sin(t * 2.0 + ph + pi)) @ mat4_scale(breathe, 1.0, breathe)
                draw_fn(meshes["outer_petal"], pm, tex=_ptex, emissive=0.48)
            for mi in range(5):
                ang = (mi / 5.0) * 2.0 * math.pi + 0.65
                mm = bloom_m @ mat4_translate(0.0, 0.05, 0.0) @ mat4_rot_y(ang) @ mat4_rot_x(-0.52) @ mat4_scale(breathe, breathe, breathe)
                draw_fn(meshes["mid_petal"], mm, tex=_ptex, emissive=0.56)
            for ii in range(4):
                ang = (ii / 4.0) * 2.0 * math.pi + 0.30
                im_m = bloom_m @ mat4_translate(0.0, 0.11, 0.0) @ mat4_rot_y(ang) @ mat4_rot_x(-0.98) @ mat4_scale(breathe, breathe, breathe)
                draw_fn(meshes["inner_petal"], im_m, tex=_ptex, emissive=0.64)
            draw_fn(meshes["rose_core"], bloom_m @ mat4_translate(0.0, 0.06, 0.0) @ mat4_rot_y(t * 0.25 + ph), tex=_ptex, emissive=0.68)

            # 4. Delicate curved stamens with glowing bioluminescent pollen tips!
            for sti in range(6):
                st_ang = (sti / 6.0) * 2.0 * math.pi + ph
                st_sw = 0.08 * math.sin(t * 2.4 + sti * 1.1 + ph)
                stm = bloom_m @ mat4_translate(0.0, 0.22, 0.0) @ mat4_rot_y(st_ang) @ mat4_rot_x(0.32 + st_sw)
                draw_fn(meshes["stamen_stem"], stm, emissive=0.32)
                draw_fn(meshes["stamen_tip"], stm @ mat4_translate(0.0, 0.28, 0.0), emissive=1.65)

            # 5. Gently spiraling bioluminescent pollen spores rising out of each rose!
            for mti in range(3):
                mu = (t * 0.28 + ph * 0.17 + mti * 0.333) % 1.0
                ma = t * 1.8 + mti * 2.1 + ph
                mr = 0.14 + mu * 0.26
                mm_p = bloom_m @ mat4_translate(math.cos(ma) * mr, 0.24 + mu * 0.72, math.sin(ma) * mr)
                draw_fn(meshes["pollen_mote"], mm_p, emissive=1.85, alpha=math.sin(mu * math.pi) * 0.85)


def build_tree_vine_meshes(upload_mesh, height: float = 7.6, seed: int = 808) -> dict:
    """Spiraling pastel-green rose vines wrapping up Shadow Forest trunks with pastel pink, red & pastel orange roses!"""
    rng = np.random.default_rng(seed)
    profile = [
        (0.00, 0.54, 0.00, 0.00),
        (0.09, 0.34, 0.05, 0.02),
        (0.22, 0.25, 0.14, -0.06),
        (0.38, 0.21, 0.18, -0.14),
        (0.54, 0.17, 0.06, -0.10),
        (0.70, 0.14, -0.10, 0.04),
        (0.86, 0.10, -0.16, 0.12),
        (1.00, 0.05, -0.12, 0.16),
    ]

    def sample_trunk(fy: float):
        for i in range(len(profile) - 1):
            f0, r0, x0, z0 = profile[i]
            f1, r1, x1, z1 = profile[i + 1]
            if f0 <= fy <= f1:
                u = (fy - f0) / max(1e-5, f1 - f0)
                return (
                    r0 + (r1 - r0) * u,
                    x0 + (x1 - x0) * u,
                    z0 + (z1 - z0) * u,
                )
        return profile[-1][1], profile[-1][2], profile[-1][3]

    stem_verts = []
    leaf_verts = []
    rose_verts = []

    def add_quad(dst, p0, p1, p2, p3, uv0, uv1, uv2, uv3, col):
        e1 = p1 - p0
        e2 = p3 - p0
        n = np.cross(e1, e2)
        nl = float(np.linalg.norm(n))
        n = n / nl if nl > 1e-6 else np.array([0.0, 1.0, 0.0], dtype=np.float32)
        for tri, uvs in (((p0, p1, p2), (uv0, uv1, uv2)), ((p0, p2, p3), (uv0, uv2, uv3)),
                         ((p0, p2, p1), (uv0, uv2, uv1)), ((p0, p3, p2), (uv0, uv3, uv2))):
            for pt, uv in zip(tri, uvs):
                dst.extend([float(pt[0]), float(pt[1]), float(pt[2]), float(n[0]), float(n[1]), float(n[2]), uv[0], uv[1], col[0], col[1], col[2]])

    def add_mini_rose(dst, center, out_dir, col_outer, col_inner, rad: float):
        out_n = out_dir / (float(np.linalg.norm(out_dir)) + 1e-6)
        up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float32) if abs(out_n[1]) < 0.9 else np.array([1.0, 0.0, 0.0], dtype=np.float32)
        t1 = np.cross(up_ref, out_n)
        t1 = t1 / (float(np.linalg.norm(t1)) + 1e-6)
        t2 = np.cross(out_n, t1)
        # 5 outer cupped petals + 3 inner upright bud petals!
        for ring_i, (n_pet, r_p, tilt, col) in enumerate(((5, rad, 0.42, col_outer), (3, rad * 0.62, 0.82, col_inner))):
            for pi in range(n_pet):
                a = (pi / float(n_pet)) * 2.0 * math.pi + ring_i * 0.55
                rdir = t1 * math.cos(a) + t2 * math.sin(a)
                sdir = -t1 * math.sin(a) + t2 * math.cos(a)
                p_base = center + out_n * (0.02 + ring_i * 0.035)
                p_tip = p_base + (rdir * (1.0 - tilt * 0.45) + out_n * tilt) * r_p
                p_l = p_base + (rdir * 0.55 + out_n * (tilt * 0.5) - sdir * 0.52) * r_p
                p_r = p_base + (rdir * 0.55 + out_n * (tilt * 0.5) + sdir * 0.52) * r_p
                add_quad(dst, p_base, p_l, p_tip, p_r, (0.5, 0.0), (0.0, 0.5), (0.5, 1.0), (1.0, 0.5), col)

    rose_palettes = [
        ((1.00, 0.72, 0.88), (1.00, 0.52, 0.76)),  # Pastel pink rose
        ((0.94, 0.24, 0.40), (1.00, 0.46, 0.58)),  # Rich rose-red
        ((1.00, 0.72, 0.54), (1.00, 0.54, 0.42)),  # Pastel peach-orange rose
    ]
    vine_col = (0.48, 0.78, 0.56)
    leaf_col = (0.76, 0.96, 0.82)

    # 2 intertwining helical vines climbing from base roots (fy=0.05) up into the branches (fy=0.76)!
    for strand in range(2):
        n_steps = 36
        base_ang = strand * math.pi + 0.4
        pts_c = []
        outs = []
        for s in range(n_steps + 1):
            u = s / float(n_steps)
            fy = 0.05 + u * 0.71
            rad, ox, oz = sample_trunk(fy)
            ang = base_ang + u * (2.0 * math.pi * 2.45) * (1.0 if strand == 0 else -1.0)
            r_v = rad + 0.032 + 0.015 * math.sin(u * 19.0 + strand)
            px = ox + math.cos(ang) * r_v
            py = fy * height
            pz = oz + math.sin(ang) * r_v
            pts_c.append(np.array([px, py, pz], dtype=np.float32))
            outs.append(np.array([math.cos(ang), 0.12, math.sin(ang)], dtype=np.float32))

        # Build 4-sided vine stem tube
        vine_r = 0.026
        for s in range(n_steps):
            p0, p1 = pts_c[s], pts_c[s + 1]
            tang = p1 - p0
            tang = tang / (float(np.linalg.norm(tang)) + 1e-6)
            o0 = outs[s] / (float(np.linalg.norm(outs[s])) + 1e-6)
            side = np.cross(tang, o0)
            side = side / (float(np.linalg.norm(side)) + 1e-6)
            ring0 = [p0 + o0 * vine_r, p0 + side * vine_r, p0 - o0 * vine_r, p0 - side * vine_r]
            ring1 = [p1 + o0 * vine_r, p1 + side * vine_r, p1 - o0 * vine_r, p1 - side * vine_r]
            for j in range(4):
                jn = (j + 1) % 4
                add_quad(stem_verts, ring0[j], ring0[jn], ring1[jn], ring1[j], (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0), vine_col)

            # Pastel-green botanical leaves sprouting along the vine
            if s % 2 == 1:
                out_v = o0
                l_side = side * (1.0 if (s + strand) % 2 == 0 else -1.0)
                l_dir = out_v * 0.72 + l_side * 0.58 + np.array([0.0, -0.22, 0.0], dtype=np.float32)
                l_dir = l_dir / (float(np.linalg.norm(l_dir)) + 1e-6)
                l_w = np.cross(l_dir, np.array([0.0, 1.0, 0.0], dtype=np.float32))
                l_w = l_w / (float(np.linalg.norm(l_w)) + 1e-6)
                l_len = float(rng.uniform(0.24, 0.38))
                l_wid = l_len * 0.44
                lb = p0 + out_v * 0.02
                lt = lb + l_dir * l_len
                ll = lb + l_dir * (l_len * 0.48) - l_w * l_wid
                lr = lb + l_dir * (l_len * 0.48) + l_w * l_wid
                add_quad(leaf_verts, lb, ll, lt, lr, (0.5, 0.0), (0.0, 0.5), (0.5, 1.0), (1.0, 0.5), leaf_col)

            # Pastel pink, rich red, & pastel orange roses blooming along the vine!
            if s >= 2 and s % 3 == 0:
                c_out, c_in = rose_palettes[(s // 3 + strand) % 3]
                r_rad = float(rng.uniform(0.13, 0.21))
                add_mini_rose(rose_verts, p0 + o0 * 0.04, o0, c_out, c_in, r_rad)

    return {
        "stem": upload_mesh(np.array(stem_verts, dtype=np.float32)),
        "leaves": upload_mesh(np.array(leaf_verts, dtype=np.float32)),
        "roses": upload_mesh(np.array(rose_verts, dtype=np.float32)),
    }


# ---------------------------------------------------------------------------
# 6. 4x MSAA HDR Scene FBO + 3-Tier Multi-Scale Bloom + ACES Filmic Tone-Map
# ---------------------------------------------------------------------------

QUAD_VERT = """
#version 330
in vec2 in_pos;
out vec2 v_uv;
void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

BLOOM_EXTRACT_FRAG = """
#version 330
in vec2 v_uv;
uniform sampler2D u_scene;
uniform float u_threshold;
out vec4 f_color;
void main() {
    vec3 c = texture(u_scene, v_uv).rgb;
    float lum = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float soft = smoothstep(u_threshold - 0.16, u_threshold + 0.24, lum);
    f_color = vec4(c * soft, 1.0);
}
"""

BLOOM_BLUR_FRAG = """
#version 330
in vec2 v_uv;
uniform sampler2D u_tex;
uniform vec2 u_dir;
out vec4 f_color;
void main() {
    const float w[5] = float[](0.227027, 0.1945946, 0.1216216, 0.054054, 0.016216);
    vec3 res = texture(u_tex, v_uv).rgb * w[0];
    for (int i = 1; i < 5; i++) {
        vec2 off = u_dir * float(i) * 1.55;
        res += texture(u_tex, v_uv + off).rgb * w[i];
        res += texture(u_tex, v_uv - off).rgb * w[i];
    }
    f_color = vec4(res, 1.0);
}
"""

BLOOM_COMP_FRAG = """
#version 330
in vec2 v_uv;
uniform sampler2D u_scene;
uniform sampler2D u_bloom1;
uniform sampler2D u_bloom2;
uniform sampler2D u_bloom3;
uniform float u_strength;
out vec4 f_color;

vec3 aces_tonemap(vec3 x) {
    const float a = 2.51;
    const float b = 0.03;
    const float c = 2.43;
    const float d = 0.59;
    const float e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
}

void main() {
    vec3 base = texture(u_scene, v_uv).rgb;
    vec3 g1 = texture(u_bloom1, v_uv).rgb;
    vec3 g2 = texture(u_bloom2, v_uv).rgb;
    vec3 g3 = texture(u_bloom3, v_uv).rgb;
    vec3 glow = g1 * 0.45 + g2 * 0.35 + g3 * 0.28;
    vec3 col = base + glow * u_strength;
    // Gentle ACES filmic roll-off blended with vibrant pastel preservation
    vec3 aces = aces_tonemap(col * 1.08);
    col = mix(clamp(col, 0.0, 1.0), aces, 0.58);
    // Subtle cinematic edge vignette
    vec2 vig_uv = v_uv * 2.0 - 1.0;
    float vig = 1.0 - dot(vig_uv, vig_uv) * 0.10;
    f_color = vec4(clamp(col * vig, 0.0, 1.0), 1.0);
}
"""


class BloomPostProcessor:
    """4x MSAA HDR RGBA16F scene FBO + 3-tier multi-scale bloom + ACES filmic composite."""

    def __init__(self, ctx: moderngl.Context, w: int, h: int, samples: int = 4):
        self.ctx = ctx
        self.w, self.h = w, h

        # Hardware 4x MSAA HDR renderbuffer FBO for razor-sharp grass, fur, & leaves!
        self.msaa_color = ctx.renderbuffer((w, h), 4, samples=samples, dtype="f2")
        self.msaa_depth = ctx.depth_renderbuffer((w, h), samples=samples)
        self.scene_fbo = ctx.framebuffer(color_attachments=[self.msaa_color], depth_attachment=self.msaa_depth)

        # Single-sample resolved HDR texture FBO
        self.scene_tex = ctx.texture((w, h), 4, dtype="f2")
        self.scene_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.scene_tex.repeat_x = False
        self.scene_tex.repeat_y = False
        self.resolve_fbo = ctx.framebuffer(color_attachments=[self.scene_tex])

        # 3-tier multi-scale bloom pyramid (1/2, 1/4, 1/8)
        self.tiers = []
        for div in (2, 4, 8):
            tw, th = max(1, w // div), max(1, h // div)
            ta = ctx.texture((tw, th), 4, dtype="f2")
            tb = ctx.texture((tw, th), 4, dtype="f2")
            for bt in (ta, tb):
                bt.filter = (moderngl.LINEAR, moderngl.LINEAR)
                bt.repeat_x = False
                bt.repeat_y = False
            fa = ctx.framebuffer(color_attachments=[ta])
            fb = ctx.framebuffer(color_attachments=[tb])
            self.tiers.append((tw, th, ta, tb, fa, fb))

        self.p_ext = ctx.program(vertex_shader=QUAD_VERT, fragment_shader=BLOOM_EXTRACT_FRAG)
        self.p_blur = ctx.program(vertex_shader=QUAD_VERT, fragment_shader=BLOOM_BLUR_FRAG)
        self.p_comp = ctx.program(vertex_shader=QUAD_VERT, fragment_shader=BLOOM_COMP_FRAG)

        qv = ctx.buffer(np.array([-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1], dtype=np.float32).tobytes())
        self.vao_ext = ctx.vertex_array(self.p_ext, [(qv, "2f", "in_pos")])
        self.vao_blur = ctx.vertex_array(self.p_blur, [(qv, "2f", "in_pos")])
        self.vao_comp = ctx.vertex_array(self.p_comp, [(qv, "2f", "in_pos")])

    def composite_to(self, dst_fbo, threshold: float = 0.74, strength: float = 0.44) -> None:
        # Resolve 4x MSAA HDR FBO -> single-sample HDR scene texture!
        self.ctx.copy_framebuffer(self.resolve_fbo, self.scene_fbo)

        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.disable(moderngl.BLEND)

        # Tier 0: Extract bright HDR highlights
        tw0, th0, ta0, tb0, fa0, fb0 = self.tiers[0]
        fa0.use()
        self.scene_tex.use(0)
        self.p_ext["u_scene"].value = 0
        self.p_ext["u_threshold"].value = float(threshold)
        self.vao_ext.render()

        # Blur each tier & downsample to the next for wide Oblivion-tier multi-scale bloom!
        prev_tex = ta0
        for idx, (tw, th, ta, tb, fa, fb) in enumerate(self.tiers):
            if idx > 0:
                fa.use()
                prev_tex.use(0)
                self.p_blur["u_tex"].value = 0
                self.p_blur["u_dir"].value = (1.0 / tw, 0.0)
                self.vao_blur.render()
            for _ in range(2):
                fb.use()
                ta.use(0)
                self.p_blur["u_tex"].value = 0
                self.p_blur["u_dir"].value = (1.0 / tw, 0.0)
                self.vao_blur.render()

                fa.use()
                tb.use(0)
                self.p_blur["u_tex"].value = 0
                self.p_blur["u_dir"].value = (0.0, 1.0 / th)
                self.vao_blur.render()
            prev_tex = ta

        # Composite HDR scene + 3-tier bloom + ACES filmic tone-map -> dst_fbo
        dst_fbo.use()
        self.scene_tex.use(0)
        self.tiers[0][2].use(1)
        self.tiers[1][2].use(2)
        self.tiers[2][2].use(3)
        self.p_comp["u_scene"].value = 0
        self.p_comp["u_bloom1"].value = 1
        self.p_comp["u_bloom2"].value = 2
        self.p_comp["u_bloom3"].value = 3
        self.p_comp["u_strength"].value = float(strength)
        self.vao_comp.render()

        self.ctx.enable(moderngl.BLEND)
        self.ctx.enable(moderngl.DEPTH_TEST)


# ---------------------------------------------------------------------------
# 7. Reflective Shimmering Pastel Pond Water (Dual-Wave Normals + Aurora Fresnel + Shore Foam!)
# ---------------------------------------------------------------------------

WATER_VERT = """
#version 330
in vec2 in_pos; // unit disc [-1..1]

uniform mat4 u_vp;
uniform vec3 u_center;
uniform float u_radius;
uniform float u_time;

out vec2 v_local;
out vec3 v_world_pos;

void main() {
    vec2 lp = in_pos * u_radius;
    // Gentle organic surface breathing & wave swell
    float swell = sin(u_time * 1.9 + lp.x * 1.3 + lp.y * 1.1) * 0.022
                + cos(u_time * 2.7 - lp.x * 1.7 + lp.y * 1.5) * 0.014;
    float edge_damp = 1.0 - smoothstep(0.65, 1.0, length(in_pos));
    vec3 wp = vec3(u_center.x + lp.x, u_center.y + swell * edge_damp, u_center.z + lp.y);
    v_local = in_pos;
    v_world_pos = wp;
    gl_Position = u_vp * vec4(wp, 1.0);
}
"""

WATER_FRAG = """
#version 330
in vec2 v_local;
in vec3 v_world_pos;

uniform vec3 u_cam_pos;
uniform vec3 u_fog_col;
uniform float u_fog_density;
uniform float u_time;

out vec4 f_color;

float wave_h(vec2 p, float t) {
    float h = 0.0;
    h += sin(p.x * 2.8 + t * 1.9 + sin(p.y * 1.9 - t * 1.1) * 0.8) * 0.35;
    h += cos(p.y * 3.6 - t * 2.3 + cos(p.x * 2.2 + t * 1.3) * 0.7) * 0.30;
    h += sin((p.x + p.y) * 5.2 + t * 3.1) * 0.18;
    h += cos((p.x - p.y) * 6.8 - t * 2.8) * 0.14;
    return h;
}

void main() {
    float r = length(v_local);
    if (r > 1.0) discard;

    // Analytic finite-difference animated ripple normal
    vec2 wp = v_world_pos.xz;
    float eps = 0.08;
    float h0 = wave_h(wp, u_time);
    float hx = wave_h(wp + vec2(eps, 0.0), u_time);
    float hz = wave_h(wp + vec2(0.0, eps), u_time);
    vec3 N = normalize(vec3((h0 - hx) * 0.65, 1.0, (h0 - hz) * 0.65));

    vec3 V = normalize(u_cam_pos - v_world_pos);
    float ndv = max(dot(N, V), 0.0);
    float fresnel = pow(1.0 - ndv, 2.8);

    // Deep dreamy rose-amethyst pond interior -> bright reflected pastel aurora curtains!
    vec3 deep_col = vec3(0.46, 0.22, 0.56);
    vec3 mid_col  = vec3(0.92, 0.52, 0.78);
    float depth_t = smoothstep(0.95, 0.18, r);
    vec3 body_col = mix(mid_col, deep_col, depth_t * 0.68);

    // Reflected swirling pastel pink/lavender/mint aurora sky on the ripples
    vec3 R = reflect(-V, N);
    float aur_band = 0.5 + 0.5 * sin(R.x * 5.5 + u_time * 0.75 + h0 * 2.4);
    vec3 sky_refl = mix(vec3(1.00, 0.60, 0.88), vec3(0.76, 0.86, 1.00), aur_band * 0.55);
    vec3 col = mix(body_col, sky_refl, clamp(0.26 + fresnel * 0.72, 0.0, 0.94));

    // Shimmering HDR crystalline specular glints dancing across wave crests!
    vec3 L1 = normalize(vec3(0.30, 0.88, 0.40));
    vec3 L2 = normalize(vec3(-0.45, 0.75, -0.35));
    float spec1 = pow(max(dot(N, normalize(L1 + V)), 0.0), 72.0);
    float spec2 = pow(max(dot(N, normalize(L2 + V)), 0.0), 48.0);
    col += vec3(1.00, 0.92, 0.98) * (spec1 * 1.95 + spec2 * 0.95);

    // Subtle concentric shore-edge pastel cream-pink foam ring!
    float foam_wave = sin(r * 28.0 - u_time * 2.4 + h0 * 2.5) * 0.5 + 0.5;
    float shore_foam = smoothstep(0.74, 0.93, r) * (0.45 + 0.55 * foam_wave);
    col = mix(col, vec3(1.00, 0.90, 0.96), shore_foam * 0.58);

    // Distance fog + smooth feathered shoreline alpha
    float cam_dist = length(u_cam_pos - v_world_pos);
    float fog_f = clamp(1.0 - exp(-pow(cam_dist * u_fog_density, 2.0)), 0.0, 0.92);
    col = mix(col, u_fog_col, fog_f);
    float edge_alpha = smoothstep(1.0, 0.76, r) * (0.78 + 0.18 * fresnel + 0.12 * shore_foam);
    f_color = vec4(max(col, vec3(0.0)), clamp(edge_alpha, 0.0, 0.96));
}
"""


class WaterRenderer:
    """Reflective shimmering pastel pond water with dual-wave ripples, aurora Fresnel, HDR glints, & shore foam."""

    def __init__(self, ctx: moderngl.Context, rings: int = 12, segs: int = 36):
        self.ctx = ctx
        self.prog = ctx.program(vertex_shader=WATER_VERT, fragment_shader=WATER_FRAG)
        verts = []
        for ir in range(rings):
            r0 = ir / float(rings)
            r1 = (ir + 1) / float(rings)
            for si in range(segs):
                a0 = (si / float(segs)) * 2.0 * math.pi
                a1 = ((si + 1) / float(segs)) * 2.0 * math.pi
                p00 = (math.cos(a0) * r0, math.sin(a0) * r0)
                p10 = (math.cos(a0) * r1, math.sin(a0) * r1)
                p11 = (math.cos(a1) * r1, math.sin(a1) * r1)
                p01 = (math.cos(a1) * r0, math.sin(a1) * r0)
                for p in (p00, p10, p11, p00, p11, p01):
                    verts.extend([p[0], p[1]])
        self.vbo = ctx.buffer(np.array(verts, dtype=np.float32).tobytes())
        self.vao = ctx.vertex_array(self.prog, [(self.vbo, "2f", "in_pos")])

    def render_pond(self, vp_mat: np.ndarray, center: tuple, radius: float, t: float, cam_pos, fog_col: tuple, fog_density: float) -> None:
        self.prog["u_vp"].write(vp_mat.T.tobytes())
        self.prog["u_center"].write(np.array(center, dtype=np.float32).tobytes())
        self.prog["u_radius"].value = float(radius)
        self.prog["u_time"].value = float(t)
        self.prog["u_cam_pos"].write(np.array(cam_pos, dtype=np.float32).tobytes())
        self.prog["u_fog_col"].write(np.array(fog_col, dtype=np.float32).tobytes())
        self.prog["u_fog_density"].value = float(fog_density)
        self.vao.render()
