"""RTX 3070 Ti Multi-Shell Fur & Coily Hair Renderer (ModernGL 3.3).

Uses Shadow of the Colossus / Viva Pinata style multi-shell normal extrusion
with seamless 3D object-space strand hashing (zero UV seams!):
  - "mole"     : Short, ultra-soft velvety pastel mole fur (8 concentric micro-shells + cool velvet Fresnel sheen)
  - "ham_curl" : Tight helical coily/curly plush hair (9 shells with spiral 3D coil offset + warm blush wool sheen)
"""

import math
import numpy as np
import moderngl


FUR_VERT = """
#version 330
in vec3 in_pos;
in vec3 in_norm;
in vec2 in_uv;
in vec3 in_col;

uniform mat4 u_mvp;
uniform mat4 u_model;
uniform float u_shell_h;   // 0.0 (root) -> 1.0 (tip)
uniform float u_fur_len;   // world/local extrusion length
uniform float u_curl;      // helical coil amplitude
uniform float u_time;

out vec3 v_obj_pos;
out vec3 v_world_pos;
out vec3 v_norm;
out vec3 v_col;
out float v_h;

void main() {
    vec3 N = normalize(in_norm);
    // Build an orthonormal tangent frame around N for helical coil & droop displacement
    vec3 up_ref = abs(N.y) < 0.92 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
    vec3 T = normalize(cross(up_ref, N));
    vec3 B = cross(N, T);

    // Subtle plush gravity droop + gentle wind breath on outer tips
    float h2 = u_shell_h * u_shell_h;
    float sway = sin(u_time * 3.2 + in_pos.x * 7.0 + in_pos.y * 5.0) * 0.008 * h2;
    vec3 pos = in_pos + N * (u_shell_h * u_fur_len);
    pos += T * sway - vec3(0.0, 0.012 * h2, 0.0);

    // Helical 3D coil offset for curly hair (Ham Bear!)
    if (u_curl > 0.01) {
        float ang = u_shell_h * 5.2 + dot(in_pos, vec3(11.3, 17.7, 13.1));
        float r_c = u_fur_len * 0.24 * u_curl * sin(u_shell_h * 3.14159);
        pos += (T * cos(ang) + B * sin(ang)) * r_c;
    }

    vec4 wp = u_model * vec4(pos, 1.0);
    v_obj_pos = in_pos;
    v_world_pos = wp.xyz;
    v_norm = normalize(mat3(u_model) * N);
    v_col = in_col;
    v_h = u_shell_h;
    gl_Position = u_mvp * vec4(pos, 1.0);
}
"""

FUR_FRAG = """
#version 330
in vec3 v_obj_pos;
in vec3 v_world_pos;
in vec3 v_norm;
in vec3 v_col;
in float v_h;

uniform vec3 u_cam_pos;
uniform vec3 u_fog_col;
uniform float u_fog_density;
uniform float u_density;
uniform float u_curl;
uniform float u_thickness;
uniform vec3 u_rim_col;
uniform float u_emissive;
uniform float u_alpha;

out vec4 f_color;

vec3 hash33(vec3 p3) {
    p3 = fract(p3 * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yxz + 33.33);
    return fract((p3.xxy + p3.yxx) * p3.zyx);
}

void main() {
    // Seamless 3D object-space strand lattice (zero UV seams on lathes/spheres!)
    vec3 sp = v_obj_pos * u_density;

    // For coily hair, twist the 3D sample lattice helically as shell height rises!
    if (u_curl > 0.01) {
        float twist = v_h * 4.4 * u_curl;
        sp.x += cos(twist + sp.y * 0.55) * 0.42 * u_curl;
        sp.z += sin(twist + sp.y * 0.55) * 0.42 * u_curl;
    }

    vec3 cell = floor(sp);
    vec3 f = fract(sp) - 0.5;
    vec3 rnd = hash33(cell);

    // Randomize strand center & height per follicle cell
    vec3 jitter = (rnd - 0.5) * 0.45;
    float d = length(f - jitter);
    float max_h = 0.58 + 0.42 * rnd.z;
    if (v_h > max_h) discard;

    // Taper strand radius from plush base to soft tip
    float taper = (1.0 - (v_h / max_h)) * u_thickness;
    if (d > taper) discard;

    // Deep velvety root AO -> bright plush tips + soft Fresnel velvet sheen!
    vec3 N = normalize(v_norm);
    vec3 V = normalize(u_cam_pos - v_world_pos);
    vec3 L = normalize(vec3(0.3, 0.9, 0.4));
    float wrap = clamp(dot(N, L) * 0.55 + 0.45, 0.0, 1.0);
    float ao = mix(0.46, 1.12, pow(v_h, 0.72));
    float velvet_rim = pow(1.0 - max(dot(N, V), 0.0), 2.2) * (0.28 + 0.52 * v_h);

    // Subtle per-strand color variation so the coat feels alive & tactile
    vec3 strand_col = v_col * (0.90 + 0.20 * rnd.x);
    vec3 lit = strand_col * ao * (vec3(0.34, 0.27, 0.40) + vec3(0.76, 0.70, 0.86) * wrap)
             + u_rim_col * velvet_rim * 0.55
             + strand_col * u_emissive;

    float cam_dist = length(u_cam_pos - v_world_pos);
    float fog_f = clamp(1.0 - exp(-pow(cam_dist * u_fog_density, 2.0)), 0.0, 0.92);
    vec3 col = mix(lit, u_fog_col, fog_f);

    float tip_alpha = smoothstep(taper, taper * 0.45, d) * u_alpha;
    f_color = vec4(max(col, vec3(0.0)), tip_alpha);
}
"""


FUR_PRESETS = {
    "mole": {
        "shells": 8,
        "fur_len": 0.042,
        "density": 48.0,
        "curl": 0.0,
        "thickness": 0.62,
        "rim_col": (0.78, 0.88, 1.00),
    },
    "ham_curl": {
        "shells": 9,
        "fur_len": 0.072,
        "density": 22.0,
        "curl": 1.85,
        "thickness": 0.66,
        "rim_col": (1.00, 0.82, 0.92),
    },
}


class ShellFurRenderer:
    """Renders multi-shell velvety fur & helical coily hair reusing existing mesh VBOs."""

    def __init__(self, ctx: moderngl.Context, mesh_vbos: dict):
        self.ctx = ctx
        self.mesh_vbos = mesh_vbos
        self.prog = ctx.program(vertex_shader=FUR_VERT, fragment_shader=FUR_FRAG)
        self._vao_cache = {}

    def _get_vao(self, base_vao):
        key = id(base_vao)
        vao = self._vao_cache.get(key)
        if vao is None:
            vbo = self.mesh_vbos.get(key)
            if vbo is None:
                return None
            vao = self.ctx.vertex_array(self.prog, [(vbo, "3f 3f 8x 3f", "in_pos", "in_norm", "in_col")])
            self._vao_cache[key] = vao
        return vao

    def render_shells(
        self,
        base_vao,
        model_mat: np.ndarray,
        vp_mat: np.ndarray,
        preset_name: str,
        t: float,
        cam_pos,
        fog_col: tuple,
        fog_density: float,
        emissive: float = 0.0,
        alpha: float = 1.0,
    ) -> None:
        if alpha < 0.05:
            return
        preset = FUR_PRESETS.get(preset_name)
        if preset is None:
            return
        fur_vao = self._get_vao(base_vao)
        if fur_vao is None:
            return

        mvp = vp_mat @ model_mat
        self.prog["u_mvp"].write(mvp.T.tobytes())
        self.prog["u_model"].write(model_mat.T.tobytes())
        self.prog["u_fur_len"].value = float(preset["fur_len"])
        self.prog["u_density"].value = float(preset["density"])
        self.prog["u_curl"].value = float(preset["curl"])
        self.prog["u_thickness"].value = float(preset["thickness"])
        self.prog["u_rim_col"].write(np.array(preset["rim_col"], dtype=np.float32).tobytes())
        self.prog["u_time"].value = float(t)
        self.prog["u_cam_pos"].write(np.array(cam_pos, dtype=np.float32).tobytes())
        self.prog["u_fog_col"].write(np.array(fog_col, dtype=np.float32).tobytes())
        self.prog["u_fog_density"].value = float(fog_density)
        self.prog["u_emissive"].value = float(emissive)
        self.prog["u_alpha"].value = float(alpha)

        n_shells = int(preset["shells"])
        for si in range(1, n_shells + 1):
            self.prog["u_shell_h"].value = si / float(n_shells)
            fur_vao.render()


def make_corkscrew_coil_mesh(
    turns: float = 2.0,
    helix_r: float = 0.036,
    tube_r: float = 0.017,
    length: float = 0.14,
    col=(0.94, 0.72, 0.74),
) -> np.ndarray:
    """Procedural 3D helical corkscrew wool-coil tuft for Ham Bear's silhouette breakup!"""
    n_steps = 16
    n_ring = 5
    rings = []
    for i in range(n_steps + 1):
        u = i / float(n_steps)
        ang = u * turns * 2.0 * math.pi
        hr = helix_r * (0.65 + 0.45 * math.sin(u * math.pi))
        tr = tube_r * (1.0 - 0.55 * (u ** 1.6))
        cx = math.cos(ang) * hr
        cy = u * length
        cz = math.sin(ang) * hr
        # Radial & binormal vectors around the helix centerline
        rx, rz = math.cos(ang), math.sin(ang)
        ring = []
        for j in range(n_ring):
            th = (j / float(n_ring)) * 2.0 * math.pi
            ct, st = math.cos(th), math.sin(th)
            nx = rx * ct
            ny = st
            nz = rz * ct
            # Warm plush root-to-tip shading along the coil
            shade = 0.84 + 0.24 * u
            c = (min(1.0, col[0] * shade), min(1.0, col[1] * shade), min(1.0, col[2] * shade))
            ring.append((cx + nx * tr, cy + ny * tr, cz + nz * tr, nx, ny, nz, c))
        rings.append(ring)

    verts = []
    for i in range(n_steps):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            p00, p01 = r0[j], r0[jn]
            p10, p11 = r1[j], r1[jn]
            for p in (p00, p10, p11, p00, p11, p01):
                verts.extend([p[0], p[1], p[2], p[3], p[4], p[5], 0.5, 0.5, p[6][0], p[6][1], p[6][2]])
    return np.array(verts, dtype=np.float32)
