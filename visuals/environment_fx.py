"""RTX 3070 Ti Oblivion/Skyrim-tier Environment FX for Shadow Forest (ModernGL 3.3).

Includes:
  1. GrassField          - 16,000 GPU-instanced wind-swaying & foot-trampled grass tufts
  2. GodRaySystem        - Fresnel-faded volumetric aurora light shafts + floating fireflies
  3. Leaf-Card Foliage   - Procedural 256x256 alpha-cutout leafy frond cards replacing faceted tree blobs
  4. RoseBulbField       - Procedural Flowery Carrot-Bulb Rose flora (from user's tissue-paper sculpture!)
  5. BloomPostProcessor  - HDR RGBA16F scene FBO + 2-pass half-res Gaussian bloom composite
"""

import math
import numpy as np
import moderngl
from PIL import Image, ImageDraw

from rig import mat4_rot_x, mat4_rot_y, mat4_rot_z, mat4_scale, mat4_translate


# ---------------------------------------------------------------------------
# 1. GPU-Instanced Wind-Swaying & Foot-Trampled Grass Field
# ---------------------------------------------------------------------------

GRASS_VERT = """
#version 330
in vec3 in_pos;
in vec3 in_col;
in float in_h;          // 0 at root -> 1 at tip

// Per-instance attributes (divisor = 1)
in vec3 inst_pos;
in float inst_scale;
in float inst_rot;
in float inst_phase;

uniform mat4 u_vp;
uniform float u_time;
uniform vec3 u_trample0; // Mr. Teehee world pos
uniform vec3 u_trample1; // Active enemy world pos

out vec3 v_col;
out vec3 v_world_pos;
out float v_h;

void main() {
    float c = cos(inst_rot);
    float s = sin(inst_rot);
    vec3 lp = vec3(in_pos.x * c - in_pos.z * s, in_pos.y, in_pos.x * s + in_pos.z * c) * inst_scale;

    // Rolling Oblivion/Skyrim wind gust wave across the forest floor
    float gust = sin(u_time * 2.1 + inst_pos.x * 0.28 + inst_pos.z * 0.22 + inst_phase)
               + 0.45 * sin(u_time * 3.9 + inst_pos.x * 0.65 - inst_pos.z * 0.48);
    float bend = in_h * in_h;
    lp.x += gust * 0.14 * inst_scale * bend;
    lp.z += gust * 0.08 * inst_scale * bend;

    vec3 wp = inst_pos + lp;

    // Real-time character foot-trample bending!
    vec2 d0 = wp.xz - u_trample0.xz;
    float l0 = length(d0);
    if (l0 < 1.35 && l0 > 0.001) {
        float push0 = pow(1.0 - l0 / 1.35, 1.5) * 0.65 * bend;
        wp.xz += (d0 / l0) * push0;
        wp.y -= push0 * 0.42;
    }
    vec2 d1 = wp.xz - u_trample1.xz;
    float l1 = length(d1);
    if (l1 < 1.55 && l1 > 0.001) {
        float push1 = pow(1.0 - l1 / 1.55, 1.5) * 0.72 * bend;
        wp.xz += (d1 / l1) * push1;
        wp.y -= push1 * 0.45;
    }

    v_world_pos = wp;
    v_col = in_col;
    v_h = in_h;
    gl_Position = u_vp * vec4(wp, 1.0);
}
"""

GRASS_FRAG = """
#version 330
in vec3 v_col;
in vec3 v_world_pos;
in float v_h;

uniform vec3 u_cam_pos;
uniform vec3 u_fog_col;
uniform float u_fog_density;

out vec4 f_color;

void main() {
    // Soft twilight ambient + aurora pink/lavender rim highlight on grass tips!
    vec3 tip_glow = vec3(0.96, 0.56, 0.88) * (v_h * v_h * 0.34);
    vec3 lit = v_col * (0.48 + 0.62 * v_h) + tip_glow;

    float cam_dist = length(u_cam_pos - v_world_pos);
    float fog_f = clamp(1.0 - exp(-pow(cam_dist * u_fog_density, 2.0)), 0.0, 0.94);
    vec3 col = mix(lit, u_fog_col, fog_f);
    // Smooth distance fade so far grass dissolves softly into the moss
    float dist_fade = 1.0 - smoothstep(26.0, 40.0, cam_dist);
    if (dist_fade < 0.02) discard;
    f_color = vec4(col, dist_fade);
}
"""


class GrassField:
    """16,000 GPU-instanced curved grass tufts with wind waves + character foot-trampling."""

    def __init__(self, ctx: moderngl.Context, terrain_h_fn, is_pond_fn=None, seed: int = 777):
        self.ctx = ctx
        self.prog = ctx.program(vertex_shader=GRASS_VERT, fragment_shader=GRASS_FRAG)

        # Build a 3-blade crossed curved grass tuft (base dark mossy plum-green -> sage tip!)
        verts = []
        base_c = (0.14, 0.22, 0.20)
        mid_c  = (0.26, 0.44, 0.34)
        tip_c  = (0.56, 0.72, 0.58)
        for bi in range(3):
            ang = bi * (math.pi / 3.0) + 0.22
            ca, sa = math.cos(ang), math.sin(ang)
            lean = 0.08 + 0.04 * (bi % 2)
            # 2-segment tapered curved blade (base -> mid -> tip)
            w0, w1 = 0.042, 0.022
            y1, y2 = 0.24, 0.52
            p0l = (-w0 * ca, 0.0, -w0 * sa)
            p0r = ( w0 * ca, 0.0,  w0 * sa)
            p1l = (-w1 * ca + lean * 0.4 * sa, y1, -w1 * sa + lean * 0.4 * ca)
            p1r = ( w1 * ca + lean * 0.4 * sa, y1,  w1 * sa + lean * 0.4 * ca)
            p2  = (lean * sa, y2, lean * ca)
            for p, c, h in (
                (p0l, base_c, 0.0), (p0r, base_c, 0.0), (p1r, mid_c, 0.5),
                (p0l, base_c, 0.0), (p1r, mid_c, 0.5),  (p1l, mid_c, 0.5),
                (p1l, mid_c, 0.5),  (p1r, mid_c, 0.5),  (p2, tip_c, 1.0),
            ):
                verts.extend([p[0], p[1], p[2], c[0], c[1], c[2], h])

        self.vbo_blade = ctx.buffer(np.array(verts, dtype=np.float32).tobytes())

        # Scatter ~16,000 grass tufts across the Shadow Forest corridor (skipping ponds)
        rng = np.random.default_rng(seed)
        inst_data = []
        target_count = 16000
        xs = rng.uniform(-26.0, 26.0, size=target_count * 2)
        zs = rng.uniform(-160.0, 14.0, size=target_count * 2)
        for x, z in zip(xs, zs):
            if len(inst_data) >= target_count:
                break
            # Slightly thinner right down the center of the worn dirt trail so the path reads cleanly
            if abs(x) < 1.15 and rng.random() < 0.65:
                continue
            if is_pond_fn is not None and is_pond_fn(float(x), float(z)):
                continue
            y = float(terrain_h_fn(float(x), float(z))) - 0.02
            sc = float(rng.uniform(0.68, 1.45))
            rot = float(rng.uniform(0.0, 2.0 * math.pi))
            ph = float(rng.uniform(0.0, 6.28))
            inst_data.append((x, y, z, sc, rot, ph))

        self.count = len(inst_data)
        self.vbo_inst = ctx.buffer(np.array(inst_data, dtype=np.float32).tobytes())
        self.vao = ctx.vertex_array(
            self.prog,
            [
                (self.vbo_blade, "3f 3f 1f", "in_pos", "in_col", "in_h"),
                (self.vbo_inst, "3f 1f 1f 1f/i", "inst_pos", "inst_scale", "inst_rot", "inst_phase"),
            ],
        )

    def render(self, vp_mat: np.ndarray, t: float, cam_pos: np.ndarray, fog_col: tuple, fog_density: float, trample0=(999.0, 0.0, 999.0), trample1=(999.0, 0.0, 999.0)) -> None:
        self.prog["u_vp"].write(vp_mat.T.tobytes())
        self.prog["u_time"].value = float(t)
        self.prog["u_cam_pos"].write(np.array(cam_pos, dtype=np.float32).tobytes())
        self.prog["u_fog_col"].write(np.array(fog_col, dtype=np.float32).tobytes())
        self.prog["u_fog_density"].value = float(fog_density)
        self.prog["u_trample0"].write(np.array(trample0, dtype=np.float32).tobytes())
        self.prog["u_trample1"].write(np.array(trample1, dtype=np.float32).tobytes())
        self.vao.render(instances=self.count)


# ---------------------------------------------------------------------------
# 2. Volumetric Aurora Light Beams (God Rays) + Drifting Fireflies
# ---------------------------------------------------------------------------

GODRAY_VERT = """
#version 330
in vec3 in_pos;
in vec3 in_norm;
in float in_v; // 0 at top canopy -> 1 at forest floor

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
    // Soft Fresnel edge fade so the light cone NEVER has hard geometric edges!
    float edge = pow(abs(dot(normalize(v_norm), V)), 2.0);
    // Fade gently at both canopy top and forest floor
    float v_fade = smoothstep(0.0, 0.25, v_v) * smoothstep(1.0, 0.62, v_v);
    // Subtle shimmering aurora curtain ripple along the shaft
    float shimmer = 0.78 + 0.22 * sin(u_time * 1.15 + u_phase + v_v * 4.5);
    float cam_dist = length(u_cam_pos - v_world_pos);
    float dist_fade = smoothstep(3.0, 7.5, cam_dist) * (1.0 - smoothstep(28.0, 52.0, cam_dist));
    float a = edge * v_fade * shimmer * dist_fade * u_alpha;
    if (a < 0.004) discard;
    f_color = vec4(u_col * 1.35, a);
}
"""


class GodRaySystem:
    """Volumetric Fresnel-faded aurora light beams + drifting glowing fireflies."""

    def __init__(self, ctx: moderngl.Context, terrain_h_fn, seed: int = 909):
        self.ctx = ctx
        self.prog = ctx.program(vertex_shader=GODRAY_VERT, fragment_shader=GODRAY_FRAG)

        # Open tapered cone (top radius 0.65 -> bottom radius 2.4, height 13.0)
        segs = 18
        r_top, r_bot, h_top, h_bot = 0.65, 2.55, 13.0, -0.5
        verts = []
        for si in range(segs):
            a0 = (si / segs) * 2.0 * math.pi
            a1 = ((si + 1) / segs) * 2.0 * math.pi
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            t0 = (c0 * r_top, h_top, s0 * r_top)
            t1 = (c1 * r_top, h_top, s1 * r_top)
            b0 = (c0 * r_bot, h_bot, s0 * r_bot)
            b1 = (c1 * r_bot, h_bot, s1 * r_bot)
            n0 = (c0, 0.14, s0)
            n1 = (c1, 0.14, s1)
            for p, n, v in (
                (t0, n0, 0.0), (b0, n0, 1.0), (b1, n1, 1.0),
                (t0, n0, 0.0), (b1, n1, 1.0), (t1, n1, 0.0),
            ):
                verts.extend([p[0], p[1], p[2], n[0], n[1], n[2], v])
        self.vbo = ctx.buffer(np.array(verts, dtype=np.float32).tobytes())
        self.vao = ctx.vertex_array(self.prog, [(self.vbo, "3f 3f 1f", "in_pos", "in_norm", "in_v")])

        rng = np.random.default_rng(seed)
        self.shafts = []
        palette = [
            (1.00, 0.56, 0.86),  # aurora pink
            (0.84, 0.52, 1.00),  # aurora violet
            (1.00, 0.78, 0.92),  # warm pastel rose
        ]
        for k in range(28):
            z = -6.0 - k * 5.6 + float(rng.uniform(-1.8, 1.8))
            x = float(rng.uniform(-14.0, 14.0))
            if abs(x) < 2.2:
                x += 3.2 if x >= 0 else -3.2
            y = float(terrain_h_fn(x, z))
            col = palette[k % len(palette)]
            sc = float(rng.uniform(0.85, 1.35))
            ph = float(rng.uniform(0.0, 6.28))
            self.shafts.append((x, y, z, sc, col, ph))

        # Floating aurora dust motes / fireflies
        self.fireflies = []
        for k in range(180):
            fx = float(rng.uniform(-16.0, 16.0))
            fz = float(rng.uniform(-155.0, 10.0))
            fy = float(terrain_h_fn(fx, fz)) + float(rng.uniform(0.45, 3.8))
            fph = float(rng.uniform(0.0, 6.28))
            fcol = palette[k % len(palette)]
            self.fireflies.append((fx, fy, fz, fph, fcol))

    def render(self, vp_mat: np.ndarray, t: float, cam_pos: np.ndarray, fbo) -> None:
        # Additive soft volumetric light beams (no depth write!)
        fbo.depth_mask = False
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE
        self.prog["u_vp"].write(vp_mat.T.tobytes())
        self.prog["u_cam_pos"].write(np.array(cam_pos, dtype=np.float32).tobytes())
        self.prog["u_time"].value = float(t)
        cx, cz = float(cam_pos[0]), float(cam_pos[2])
        for x, y, z, sc, col, ph in self.shafts:
            if abs(z - cz) > 48.0 or abs(x - cx) > 36.0:
                continue
            drift = math.sin(t * 0.25 + ph) * 0.45
            m = (
                mat4_translate(x + drift, y, z)
                @ mat4_rot_z(-0.24)
                @ mat4_rot_x(0.16)
                @ mat4_scale(sc, 1.0, sc)
            )
            self.prog["u_model"].write(m.T.tobytes())
            self.prog["u_col"].write(np.array(col, dtype=np.float32).tobytes())
            self.prog["u_phase"].value = ph
            self.prog["u_alpha"].value = 0.145
            self.vao.render()
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        fbo.depth_mask = True

    def draw_fireflies(self, draw_fn, puff_mesh, t: float, cam_pos: np.ndarray) -> None:
        cx, cz = float(cam_pos[0]), float(cam_pos[2])
        for fx, fy, fz, fph, fcol in self.fireflies:
            if abs(fz - cz) > 34.0 or abs(fx - cx) > 26.0:
                continue
            wx = fx + math.sin(t * 0.85 + fph) * 0.55
            wy = fy + math.sin(t * 1.45 + fph * 1.7) * 0.35
            wz = fz + math.cos(t * 0.72 + fph) * 0.55
            pulse = 0.55 + 0.45 * math.sin(t * 3.4 + fph * 2.3)
            sc = 0.22 * (0.7 + 0.45 * pulse)
            draw_fn(puff_mesh, mat4_translate(wx, wy, wz) @ mat4_scale(sc, sc, sc), emissive=1.85 * pulse, alpha=0.72 * pulse, is_glow=1, glow_col=fcol)


# ---------------------------------------------------------------------------
# 3. Revamped Alpha-Card Leafy Tree Canopies (Oblivion / Skyrim Foliage!)
# ---------------------------------------------------------------------------

def make_leaf_card_texture(size: int = 256, seed: int = 314) -> Image.Image:
    """Procedural 256x256 RGBA overlapping leafy frond cluster with aurora rim highlights."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)

    # Subtle dark central twig skeleton
    cx, cy = size * 0.5, size * 0.52
    for _ in range(5):
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        r = size * float(rng.uniform(0.24, 0.38))
        d.line([(cx, cy), (cx + math.cos(ang) * r, cy + math.sin(ang) * r)], fill=(48, 28, 46, 220), width=4)

    # Layer 48 overlapping teardrop/oval leaves (dark shadow core -> pastel cherry/rose outer leaves!)
    palettes = [
        (92, 46, 86, 255),     # deep plum shadow leaf
        (146, 76, 128, 255),   # twilight mauve leaf
        (218, 126, 174, 255),  # pastel cherry blossom
        (246, 168, 206, 255),  # soft sakura pink
        (255, 208, 232, 255),  # aurora backlit tip leaf
    ]
    for k in range(52):
        # Outer leaves brighter & catching the pink aurora!
        dist_f = float(rng.uniform(0.04, 0.40))
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        lx = cx + math.cos(ang) * dist_f * size
        ly = cy + math.sin(ang) * dist_f * size
        lw = size * float(rng.uniform(0.065, 0.115))
        lh = size * float(rng.uniform(0.040, 0.075))
        p_idx = min(len(palettes) - 1, int(dist_f / 0.40 * len(palettes)) + (1 if rng.random() < 0.25 else 0))
        col = palettes[p_idx]
        # Draw rotated leaf on small stamp
        leaf = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        ld = ImageDraw.Draw(leaf)
        ld.ellipse([32 - lw * 0.9, 32 - lh * 0.9, 32 + lw * 0.9, 32 + lh * 0.9], fill=col)
        # Delicate central leaf vein highlight
        ld.line([(32 - lw * 0.6, 32), (32 + lw * 0.6, 32)], fill=(255, 228, 242, 110), width=1)
        rot_l = leaf.rotate(float(rng.uniform(0.0, 360.0)), resample=Image.BILINEAR)
        im.alpha_composite(rot_l, (int(lx - 32), int(ly - 32)))
    return im


def make_leaf_crown_cluster(radius: float = 1.25, col=(1.0, 0.94, 0.98), seed: int = 101) -> np.ndarray:
    """Multi-angled crossed alpha-cutout leafy frond cards forming a lush airy canopy cluster!"""
    rng = np.random.default_rng(seed)
    verts = []

    def add_card(cx, cy, cz, w, h, yaw, pitch, tint):
        cyaw, syaw = math.cos(yaw), math.sin(yaw)
        cp, sp = math.cos(pitch), math.sin(pitch)
        # Local card corners
        pts = [(-w, -h, 0.0), (w, -h, 0.0), (w, h, 0.0), (-w, h, 0.0)]
        uvs = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
        wpts = []
        for x, y, z in pts:
            # rot_x(pitch) then rot_y(yaw)
            y1 = y * cp - z * sp
            z1 = y * sp + z * cp
            x2 = x * cyaw + z1 * syaw
            z2 = -x * syaw + z1 * cyaw
            wpts.append((cx + x2, cy + y1, cz + z2))
        # Outward-upward normal for soft canopy shading
        nx, ny, nz = float(cx * 0.4), max(0.35, float(cy * 0.6 + 0.55)), float(cz * 0.4)
        nl = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        c = (col[0] * tint, col[1] * tint, col[2] * tint)
        for i0, i1, i2 in ((0, 1, 2), (0, 2, 3), (0, 2, 1), (0, 3, 2)):
            for idx in (i0, i1, i2):
                p = wpts[idx]
                u, v = uvs[idx]
                verts.extend([p[0], p[1], p[2], nx, ny, nz, u, v, c[0], c[1], c[2]])

    # 7 criss-crossing leafy cards arranged in an airy organic dome
    for ci in range(7):
        ang = (ci / 7.0) * 2.0 * math.pi + float(rng.uniform(-0.25, 0.25))
        r = radius * (0.28 if ci < 5 else 0.08)
        ox = math.cos(ang) * r
        oz = math.sin(ang) * r
        oy = float(rng.uniform(-0.18, 0.28)) * radius
        cw = radius * float(rng.uniform(0.72, 0.96))
        ch = radius * float(rng.uniform(0.68, 0.90))
        pitch = float(rng.uniform(-0.55, 0.55)) if ci < 5 else float(rng.uniform(1.15, 1.45))
        tint = float(rng.uniform(0.84, 1.06))
        add_card(ox, oy, oz, cw, ch, ang + 0.5, pitch, tint)

    return np.array(verts, dtype=np.float32)


# ---------------------------------------------------------------------------
# 4. Flowery Carrot-Bulb Rose Plant (from user's tissue-paper sculpture!)
# ---------------------------------------------------------------------------

def _make_ruffled_petal_mesh(length: float, width: float, curl: float, col_base: tuple, col_tip: tuple) -> np.ndarray:
    """Sculpts a broad, gracefully ruffled outer rose petal (matches the splayed tissue-paper wings!)."""
    segs_u = 6  # along length
    segs_v = 4  # across width
    grid = []
    for iu in range(segs_u + 1):
        u = iu / segs_u
        # Broad fan-shaped petal profile tapering into the pinched carrot neck
        w_u = width * (0.16 + 0.95 * math.sin(u * math.pi * 0.86) ** 0.72)
        z_u = u * length
        # Gentle upward lift then graceful outward droop at the ruffled tip
        y_arch = math.sin(u * math.pi * 0.75) * (length * 0.34) - (u * u) * curl
        row = []
        for iv in range(segs_v + 1):
            v = (iv / segs_v) * 2.0 - 1.0  # -1..+1
            x = v * w_u * 0.5
            # Cupping + tissue-paper ruffle waves along the outer edge!
            cup = (v * v) * 0.055 * (1.0 - 0.5 * u)
            ruffle = math.sin(v * 4.2 + u * 3.0) * 0.032 * (u ** 1.3)
            y = y_arch + cup + ruffle
            c = (
                col_base[0] * (1.0 - u) + col_tip[0] * u,
                col_base[1] * (1.0 - u) + col_tip[1] * u,
                col_base[2] * (1.0 - u) + col_tip[2] * u,
            )
            row.append((x, y, z_u, c))
        grid.append(row)

    verts = []
    for iu in range(segs_u):
        for iv in range(segs_v):
            p00 = grid[iu][iv]
            p10 = grid[iu + 1][iv]
            p11 = grid[iu + 1][iv + 1]
            p01 = grid[iu][iv + 1]
            e1 = np.array([p10[0] - p00[0], p10[1] - p00[1], p10[2] - p00[2]])
            e2 = np.array([p01[0] - p00[0], p01[1] - p00[1], p01[2] - p00[2]])
            n = np.cross(e2, e1)
            nl = float(np.linalg.norm(n)) + 1e-6
            n = n / nl
            for tri in ((p00, p10, p11), (p00, p11, p01), (p00, p11, p10), (p00, p01, p11)):
                for p in tri:
                    verts.extend([p[0], p[1], p[2], float(n[0]), float(n[1]), float(n[2]), 0.5, 0.5, p[3][0], p[3][1], p[3][2]])
    return np.array(verts, dtype=np.float32)


def build_rose_bulb_meshes(upload_mesh, make_lathe) -> dict:
    """Builds the Flowery Carrot-Bulb Rose plant modeled directly from the tissue-paper sculpture!"""
    # 1. Grounded bulbous carrot/radish root base narrowing into a pinched twisted neck!
    bulb_col  = (0.95, 0.78, 0.72)  # warm blush-cream / pale peach carrot-bulb
    neck_col  = (0.86, 0.62, 0.66)
    bulb = upload_mesh(make_lathe([
        (0.06, -0.04), (0.22, 0.04), (0.27, 0.14), (0.24, 0.26),
        (0.16, 0.37), (0.10, 0.46), (0.09, 0.54), (0.12, 0.60),
    ], segs=10, color=bulb_col, rx_scale=1.04, rz_scale=0.96))
    # Subtle twisted papery collar wrapping the pinched neck
    neck_wrap = upload_mesh(make_lathe([
        (0.14, 0.36), (0.11, 0.46), (0.13, 0.56),
    ], segs=7, color=neck_col))

    # 2. Wide splayed ruffled outer petals (4-6 big tissue-paper wings!)
    outer_petal = upload_mesh(_make_ruffled_petal_mesh(
        length=0.68, width=0.56, curl=0.14,
        col_base=(0.98, 0.64, 0.78), col_tip=(1.00, 0.84, 0.92),
    ))
    # 3. Mid-tier cupped rose petals rising upward around the spiral bud
    mid_petal = upload_mesh(_make_ruffled_petal_mesh(
        length=0.44, width=0.38, curl=-0.16,
        col_base=(0.95, 0.42, 0.64), col_tip=(1.00, 0.72, 0.84),
    ))
    # 4. Tight inner spiral pink rose-bud core rising out of the center!
    rose_core = upload_mesh(make_lathe([
        (0.06, 0.00), (0.15, 0.09), (0.16, 0.20), (0.11, 0.30), (0.04, 0.36), (0.01, 0.38),
    ], segs=8, color=(0.96, 0.34, 0.58), rx_scale=1.05, rz_scale=0.95))

    return {
        "bulb": bulb, "neck_wrap": neck_wrap,
        "outer_petal": outer_petal, "mid_petal": mid_petal, "rose_core": rose_core,
    }


class RoseBulbField:
    """Scatters blooming Flowery Carrot-Bulb Rose landmarks along the Shadow Forest trail & clearings."""

    def __init__(self, terrain_h_fn, is_pond_fn=None, seed: int = 4242):
        rng = np.random.default_rng(seed)
        self.plants = []
        # Place sparse landmark blooms beside the trail so the meadow stays clean & uncluttered!
        for z in np.arange(4.0, -150.0, -9.5):
            for side in (-1.0, 1.0):
                if rng.random() < 0.45:
                    continue
                x = side * float(rng.uniform(2.6, 11.5))
                pz = float(z + rng.uniform(-2.0, 2.0))
                if is_pond_fn is not None and is_pond_fn(x, pz):
                    continue
                y = float(terrain_h_fn(x, pz))
                # Mix of knee-high landmark blooms (1.1-1.6x) and smaller baby bulbs!
                sc = float(rng.uniform(0.72, 1.55))
                yaw = float(rng.uniform(0.0, 2.0 * math.pi))
                ph = float(rng.uniform(0.0, 6.28))
                self.plants.append((x, y, pz, sc, yaw, ph))

    def draw(self, draw_fn, meshes: dict, t: float, cam_pos: np.ndarray) -> None:
        cx, cz = float(cam_pos[0]), float(cam_pos[2])
        for x, y, z, sc, yaw, ph in self.plants:
            if abs(z - cz) > 36.0 or abs(x - cx) > 28.0:
                continue
            sway_x = math.sin(t * 1.4 + ph) * 0.06
            sway_z = math.cos(t * 1.1 + ph) * 0.05
            base_m = mat4_translate(x, y, z) @ mat4_rot_y(yaw) @ mat4_rot_x(sway_x) @ mat4_rot_z(sway_z) @ mat4_scale(sc, sc, sc)
            draw_fn(meshes["bulb"], base_m, emissive=0.06)
            draw_fn(meshes["neck_wrap"], base_m, emissive=0.08)

            # Crown blossom seated at the pinched neck (y = 0.56)
            bloom_m = base_m @ mat4_translate(0.0, 0.55, 0.0)
            breathe = 1.0 + 0.05 * math.sin(t * 1.8 + ph)
            # 5 wide splayed ruffled outer petals (exact tissue-paper wing silhouette!)
            for pi in range(5):
                ang = (pi / 5.0) * 2.0 * math.pi + 0.2
                pm = bloom_m @ mat4_rot_y(ang) @ mat4_rot_x(0.18 + 0.06 * math.sin(t * 2.0 + ph + pi)) @ mat4_scale(breathe, 1.0, breathe)
                draw_fn(meshes["outer_petal"], pm, emissive=0.22)
            # 4 mid-tier cupped pink rose petals rising around the center
            for mi in range(4):
                ang = (mi / 4.0) * 2.0 * math.pi + 0.65
                mm = bloom_m @ mat4_translate(0.0, 0.05, 0.0) @ mat4_rot_y(ang) @ mat4_rot_x(-0.55) @ mat4_scale(breathe, breathe, breathe)
                draw_fn(meshes["mid_petal"], mm, emissive=0.28)
            # Spiral rose-bud core glowing softly in the center
            draw_fn(meshes["rose_core"], bloom_m @ mat4_translate(0.0, 0.06, 0.0) @ mat4_rot_y(t * 0.25 + ph), emissive=0.38)


# ---------------------------------------------------------------------------
# 5. 2-Pass HDR Screen-Space Bloom (Oblivion Dreamy Glow!)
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
    float soft = smoothstep(u_threshold - 0.14, u_threshold + 0.22, lum);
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
        vec2 off = u_dir * float(i) * 1.45;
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
uniform sampler2D u_bloom;
uniform float u_strength;
out vec4 f_color;
void main() {
    vec3 base = texture(u_scene, v_uv).rgb;
    vec3 glow = texture(u_bloom, v_uv).rgb;
    vec3 col = base + glow * u_strength;
    // Gentle filmic shoulder so bright aurora & bloom never harshly clip
    col = col / (1.0 + max(vec3(0.0), col - vec3(0.88)) * 0.65);
    f_color = vec4(clamp(col, 0.0, 1.0), 1.0);
}
"""


class BloomPostProcessor:
    """HDR RGBA16F scene FBO + half-res 2-pass Gaussian bloom -> composite to output FBO."""

    def __init__(self, ctx: moderngl.Context, w: int, h: int):
        self.ctx = ctx
        self.w, self.h = w, h
        self.bw, self.bh = max(1, w // 2), max(1, h // 2)

        self.scene_tex = ctx.texture((w, h), 4, dtype="f2")
        self.scene_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.scene_tex.repeat_x = False
        self.scene_tex.repeat_y = False
        self.scene_depth = ctx.depth_renderbuffer((w, h))
        self.scene_fbo = ctx.framebuffer(color_attachments=[self.scene_tex], depth_attachment=self.scene_depth)

        self.bloom_a = ctx.texture((self.bw, self.bh), 4, dtype="f2")
        self.bloom_b = ctx.texture((self.bw, self.bh), 4, dtype="f2")
        for bt in (self.bloom_a, self.bloom_b):
            bt.filter = (moderngl.LINEAR, moderngl.LINEAR)
            bt.repeat_x = False
            bt.repeat_y = False
        self.fbo_a = ctx.framebuffer(color_attachments=[self.bloom_a])
        self.fbo_b = ctx.framebuffer(color_attachments=[self.bloom_b])

        self.p_ext = ctx.program(vertex_shader=QUAD_VERT, fragment_shader=BLOOM_EXTRACT_FRAG)
        self.p_blur = ctx.program(vertex_shader=QUAD_VERT, fragment_shader=BLOOM_BLUR_FRAG)
        self.p_comp = ctx.program(vertex_shader=QUAD_VERT, fragment_shader=BLOOM_COMP_FRAG)

        qv = ctx.buffer(np.array([-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1], dtype=np.float32).tobytes())
        self.vao_ext = ctx.vertex_array(self.p_ext, [(qv, "2f", "in_pos")])
        self.vao_blur = ctx.vertex_array(self.p_blur, [(qv, "2f", "in_pos")])
        self.vao_comp = ctx.vertex_array(self.p_comp, [(qv, "2f", "in_pos")])

    def composite_to(self, dst_fbo, threshold: float = 0.76, strength: float = 0.40) -> None:
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.disable(moderngl.BLEND)

        # 1. Extract bright emissives & aurora highlights to half-res FBO A
        self.fbo_a.use()
        self.scene_tex.use(0)
        self.p_ext["u_scene"].value = 0
        self.p_ext["u_threshold"].value = float(threshold)
        self.vao_ext.render()

        # 2. Separable 2-pass Gaussian blur (Horizontal -> Vertical, 2 iterations for dreamy Oblivion radius)
        for _ in range(2):
            self.fbo_b.use()
            self.bloom_a.use(0)
            self.p_blur["u_tex"].value = 0
            self.p_blur["u_dir"].value = (1.0 / self.bw, 0.0)
            self.vao_blur.render()

            self.fbo_a.use()
            self.bloom_b.use(0)
            self.p_blur["u_tex"].value = 0
            self.p_blur["u_dir"].value = (0.0, 1.0 / self.bh)
            self.vao_blur.render()

        # 3. Composite HDR scene + dreamy bloom onto final output FBO (ready for crisp HUD overlay!)
        dst_fbo.use()
        self.scene_tex.use(0)
        self.bloom_a.use(1)
        self.p_comp["u_scene"].value = 0
        self.p_comp["u_bloom"].value = 1
        self.p_comp["u_strength"].value = float(strength)
        self.vao_comp.render()

        self.ctx.enable(moderngl.BLEND)
        self.ctx.enable(moderngl.DEPTH_TEST)
