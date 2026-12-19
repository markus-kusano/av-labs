"""RTX 3070 Ti Multi-Shell Fur & Coily Hair Renderer (ModernGL 3.3).

Uses Shadow of the Colossus / Viva Pinata style multi-shell normal extrusion
with seamless 3D object-space strand hashing (zero UV seams!):
  - "mole"     : Short, ultra-soft velvety pastel mole fur (8 concentric micro-shells + cool velvet Fresnel sheen)
  - "ham_curl" : Tight helical coily/curly plush hair (9 shells with spiral 3D coil offset + warm blush wool sheen)
"""

import math
import numpy as np
import moderngl
from PIL import Image, ImageDraw


FUR_VERT = """
#version 330
in vec3 in_pos;
in vec3 in_norm;
in vec2 in_uv;
in vec3 in_col;

uniform mat4 u_mvp;
uniform mat4 u_model;
uniform int u_num_shells;  // GPU-instanced via gl_InstanceID!
uniform float u_fur_len;   // world/local extrusion length
uniform float u_curl;      // helical coil amplitude
uniform float u_time;

out vec3 v_obj_pos;
out vec3 v_world_pos;
out vec3 v_norm;
out vec3 v_col;
out float v_h;

void main() {
    float shell_h = float(gl_InstanceID + 1) / float(max(1, u_num_shells));
    vec3 N = normalize(in_norm);
    // Build an orthonormal tangent frame around N for helical coil & droop displacement
    vec3 up_ref = abs(N.y) < 0.92 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
    vec3 T = normalize(cross(up_ref, N));
    vec3 B = cross(N, T);

    // Subtle plush gravity droop + gentle wind breath on outer tips
    float h2 = shell_h * shell_h;
    float sway = sin(u_time * 3.2 + in_pos.x * 7.0 + in_pos.y * 5.0) * 0.008 * h2;
    vec3 pos = in_pos + N * (shell_h * u_fur_len);
    pos += T * sway - vec3(0.0, 0.012 * h2, 0.0);

    // Helical 3D coil offset for curly hair (Ham Bear!)
    if (u_curl > 0.01) {
        float ang = shell_h * 5.2 + dot(in_pos, vec3(11.3, 17.7, 13.1));
        float r_c = u_fur_len * 0.24 * u_curl * sin(shell_h * 3.14159);
        pos += (T * cos(ang) + B * sin(ang)) * r_c;
    }

    vec4 wp = u_model * vec4(pos, 1.0);
    v_obj_pos = in_pos;
    v_world_pos = wp.xyz;
    v_norm = normalize(mat3(u_model) * N);
    v_col = in_col;
    v_h = shell_h;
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
    // For coily sherpa wool, perturb the normal per-clump so every chunky curl catches directional light & shadow!
    if (u_curl > 0.01) {
        vec3 clump_off = (f - jitter) / max(0.05, taper);
        N = normalize(N + clump_off * 0.72);
    }
    vec3 V = normalize(u_cam_pos - v_world_pos);
    vec3 L = normalize(vec3(0.3, 0.9, 0.4));
    float wrap = clamp(dot(N, L) * 0.58 + 0.42, 0.0, 1.0);
    float ao = mix(0.42, 1.15, pow(v_h, 0.68));
    float velvet_rim = pow(1.0 - max(dot(N, V), 0.0), 2.1) * (0.30 + 0.55 * v_h);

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
        "shells": 28,
        "fur_len": 0.062,
        "density": 34.0,
        "curl": 0.0,
        "thickness": 0.92,
        "rim_col": (0.80, 0.90, 1.00),
    },
    "ham_curl": {
        "shells": 28,
        "fur_len": 0.095,
        "density": 14.5,
        "curl": 2.15,
        "thickness": 0.90,
        "rim_col": (1.00, 0.84, 0.94),
    },
    "statue_fur": {
        "shells": 16,
        "fur_len": 0.068,
        "density": 24.0,
        "curl": 0.85,
        "thickness": 0.80,
        "rim_col": (0.98, 0.88, 1.00),
    },
    "cheek_fluff": {
        "shells": 20,
        "fur_len": 0.032,
        "density": 42.0,
        "curl": 0.14,
        "thickness": 0.94,
        "rim_col": (1.00, 0.96, 0.98),
    },
    "reindeer_fuzz": {
        "shells": 22,
        "fur_len": 0.044,
        "density": 38.0,
        "curl": 0.12,
        "thickness": 0.90,
        "rim_col": (0.72, 0.42, 0.44),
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
        self.prog["u_num_shells"].value = n_shells
        # Single GPU-instanced draw call for all 24-28 shells via gl_InstanceID!
        fur_vao.render(instances=n_shells)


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


def make_sherpa_curl_texture(size: int = 256, seed: int = 515) -> Image.Image:
    """Seamless 256x256 procedural curly teddy-bear / sherpa wool base texture (Option 1)."""
    # Deep shadowed wool-crevice base so curls pop with crisp tactile contrast!
    im = Image.new("RGB", (size, size), (128, 120, 138))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)

    # Tile-wrap 280 overlapping C-shaped & spiral wool curls with dark dimple cores + lit ridges
    for _ in range(280):
        cx = float(rng.uniform(0.0, size))
        cy = float(rng.uniform(0.0, size))
        r = float(rng.uniform(7.0, 15.0))
        a0 = float(rng.uniform(0.0, 360.0))
        span = float(rng.uniform(190.0, 290.0))
        w_curl = int(rng.uniform(3, 6))
        shade = float(rng.uniform(0.86, 1.14))
        c_shad = (int(min(255, 108 * shade)), int(min(255, 98 * shade)), int(min(255, 118 * shade)))
        c_mid  = (int(min(255, 206 * shade)), int(min(255, 198 * shade)), int(min(255, 216 * shade)))
        c_hi   = (int(min(255, 246 * shade)), int(min(255, 238 * shade)), int(min(255, 252 * shade)))

        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                x, y = cx + ox, cy + oy
                if x < -r * 2 or x > size + r * 2 or y < -r * 2 or y > size + r * 2:
                    continue
                # Dark crevice shadow ring under the curl
                d.ellipse([x - r, y - r, x + r, y + r], fill=c_shad)
                # Chunky curved wool lock arc
                d.arc([x - r * 0.88, y - r * 0.88, x + r * 0.88, y + r * 0.88], start=a0, end=a0 + span, fill=c_mid, width=w_curl)
                # Soft bright top-lit sherpa highlight ridge
                d.arc([x - r * 0.72, y - r * 0.72 - 1.5, x + r * 0.72, y + r * 0.72 - 1.5], start=a0 + 20, end=a0 + span - 25, fill=c_hi, width=max(2, w_curl - 2))
    return im


def displace_sherpa_bumps(verts: np.ndarray, amp: float = 0.020, freq: float = 22.0) -> np.ndarray:
    """Organic 3D woolly curl-bump vertex displacement along normals (Option 3)."""
    v = verts.reshape(-1, 11).copy()
    px, py, pz = v[:, 0], v[:, 1], v[:, 2]
    nx, ny, nz = v[:, 3], v[:, 4], v[:, 5]
    # Multi-frequency 3D sinusoidal sherpa lumps
    b1 = np.sin(px * freq + py * (freq * 0.85)) * np.cos(pz * freq - py * (freq * 0.65))
    b2 = np.sin(pz * (freq * 1.45) + px * (freq * 1.15) + 1.7) * 0.55
    disp = (b1 + b2) * (amp * 0.65)
    v[:, 0] += nx * disp
    v[:, 1] += ny * disp
    v[:, 2] += nz * disp
    # Scale UVs cleanly so the sherpa curl texture wraps at plush teddy-bear density
    v[:, 6] *= 2.4
    v[:, 7] *= 2.4
    return v.reshape(-1).astype(np.float32)


def make_wool_bobble_cluster_mesh(radius: float = 0.052, col=(0.74, 0.72, 0.79), seed: int = 818) -> np.ndarray:
    """Tight 3D cluster of 5 overlapping plush wool bobbles for sculptural sheep/teddy fleece breakup (Option 4)."""
    rng = np.random.default_rng(seed)
    verts = []
    # 5 tightly nested low-poly rounded puff spheres arranged like a clump of sheep's wool
    offsets = [
        (0.0, 0.0, 0.0, 1.0),
        (0.55, 0.25, 0.20, 0.78),
        (-0.52, 0.20, 0.28, 0.80),
        (0.18, -0.38, 0.32, 0.74),
        (-0.24, 0.45, -0.22, 0.76),
    ]
    n_lat, n_lon = 5, 7
    for ox, oy, oz, sc in offsets:
        r = radius * sc
        cx, cy, cz = ox * radius, oy * radius, oz * radius
        shade = float(rng.uniform(0.90, 1.12))
        c = (min(1.0, col[0] * shade), min(1.0, col[1] * shade), min(1.0, col[2] * shade))
        ring_pts = []
        for ilat in range(n_lat + 1):
            phi = (ilat / float(n_lat)) * math.pi
            sp, cp = math.sin(phi), math.cos(phi)
            row = []
            for ilon in range(n_lon + 1):
                th = (ilon / float(n_lon)) * 2.0 * math.pi
                nx, ny, nz = sp * math.cos(th), cp, sp * math.sin(th)
                row.append((cx + nx * r, cy + ny * r, cz + nz * r, nx, ny, nz, ilon / float(n_lon), ilat / float(n_lat)))
            ring_pts.append(row)
        for ilat in range(n_lat):
            for ilon in range(n_lon):
                p00 = ring_pts[ilat][ilon]
                p10 = ring_pts[ilat + 1][ilon]
                p11 = ring_pts[ilat + 1][ilon + 1]
                p01 = ring_pts[ilat][ilon + 1]
                for p in (p00, p11, p10, p00, p01, p11):
                    verts.extend([p[0], p[1], p[2], p[3], p[4], p[5], p[6] * 1.5, p[7] * 1.5, c[0], c[1], c[2]])
    return np.array(verts, dtype=np.float32)


def make_statue_stone_texture(size: int = 256, seed: int = 707) -> Image.Image:
    """Weathered antique pastel-marble & carved fluted-column stone texture for giant statues."""
    im = Image.new("RGB", (size, size), (194, 190, 206))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    # Vertical carved Greek/cathedral fluting grooves
    for gx in range(0, size, 16):
        d.rectangle([gx, 0, gx + 3, size], fill=(156, 150, 172))
        d.rectangle([gx + 4, 0, gx + 6, size], fill=(224, 220, 236))
    # Subtle marbled pastel-lavender & rose-pewter stone veins
    for _ in range(36):
        x0 = float(rng.uniform(0, size))
        y0 = float(rng.uniform(0, size))
        pts = [(x0, y0)]
        for _ in range(6):
            x0 += float(rng.uniform(-22, 22))
            y0 += float(rng.uniform(8, 28))
            pts.append((x0, y0))
        vc = (int(rng.integers(145, 178)), int(rng.integers(136, 168)), int(rng.integers(168, 204)))
        d.line(pts, fill=vc, width=int(rng.integers(1, 4)))
    # Weathered stone pores & tiny pastel-mint moss speckles
    for _ in range(260):
        px, py = int(rng.integers(0, size)), int(rng.integers(0, size))
        r = int(rng.integers(1, 4))
        c = (158, 190, 176) if rng.random() < 0.22 else (142, 136, 158)
        d.ellipse([px - r, py - r, px + r, py + r], fill=c)
    return im


def make_burlap_sack_texture(size: int = 256, seed: int = 612) -> Image.Image:
    """Woven flax burlap / canvas sack texture with cross-hatch threads & stitched seams."""
    im = Image.new("RGB", (size, size), (192, 172, 156))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    # Tight woven horizontal & vertical burlap weft/warp threads
    for y in range(0, size, 6):
        sh = int(rng.integers(-14, 14))
        c = (min(255, max(90, 186 + sh)), min(255, max(80, 166 + sh)), min(255, max(80, 150 + sh)))
        d.line([(0, y), (size, y)], fill=c, width=3)
        d.line([(0, y + 3), (size, y + 3)], fill=(142, 122, 112), width=1)
    for x in range(0, size, 6):
        sh = int(rng.integers(-14, 14))
        c = (min(255, max(90, 198 + sh)), min(255, max(80, 178 + sh)), min(255, max(80, 162 + sh)))
        d.line([(x, 0), (x, size)], fill=c, width=2)
    # Soft pastel-lavender/rose patchwork wear smudges + bold stitched seam line
    for _ in range(28):
        px, py = int(rng.integers(0, size)), int(rng.integers(0, size))
        rx, ry = int(rng.integers(10, 28)), int(rng.integers(8, 22))
        d.ellipse([px - rx, py - ry, px + rx, py + ry], fill=(176, 152, 156))
    for sy in range(8, size, 16):
        d.line([(size // 2 - 4, sy), (size // 2 + 4, sy + 6)], fill=(108, 86, 82), width=2)
    return im


def make_wood_bark_texture(size: int = 256, seed: int = 808) -> Image.Image:
    """Rich gnarled wood-bark texture with organic vertical fissures, knots, & pastel moss highlights."""
    im = Image.new("RGB", (size, size), (104, 78, 92))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    # Vertical meandering bark ridges & deep shadow grooves
    for bx in range(0, size, 8):
        pts_d, pts_l = [], []
        x_cur = float(bx)
        for by in range(0, size + 16, 16):
            x_cur += float(rng.uniform(-3.2, 3.2))
            pts_d.append((x_cur, by))
            pts_l.append((x_cur + 3.5, by))
        d.line(pts_d, fill=(58, 40, 56), width=int(rng.integers(2, 5)))
        d.line(pts_l, fill=(146, 116, 128), width=int(rng.integers(1, 3)))
    # 5 organic gnarled wood knots
    for _ in range(5):
        kx, ky = int(rng.integers(20, size - 20)), int(rng.integers(20, size - 20))
        kr = int(rng.integers(8, 16))
        d.ellipse([kx - kr, ky - kr * 1.4, kx + kr, ky + kr * 1.4], fill=(64, 44, 58), outline=(144, 112, 124), width=2)
        d.ellipse([kx - kr // 2, ky - kr // 2, kx + kr // 2, ky + kr // 2], fill=(44, 28, 42))
    # Tiny pastel-mint lichen flecks clinging to bark crevices
    for _ in range(60):
        lx, ly = int(rng.integers(0, size)), int(rng.integers(0, size))
        r = int(rng.integers(2, 5))
        d.ellipse([lx - r, ly - r, lx + r, ly + r], fill=(138, 178, 154))
    return im


def make_velvet_fur_texture(size: int = 256, seed: int = 919) -> Image.Image:
    """Dense micro-velvet undercoat fur-grain texture so Mr. Mole looks ultra-plush with zero gaps."""
    rng = np.random.default_rng(seed)
    base = np.full((size, size, 3), 218, dtype=np.int32)
    noise = rng.integers(-24, 24, size=(size, size, 1))
    im = Image.fromarray(np.clip(base + noise, 165, 252).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    for _ in range(900):
        x, y = int(rng.integers(0, size)), int(rng.integers(0, size))
        sh = int(rng.integers(178, 248))
        d.line([(x, y), (x + int(rng.integers(-2, 3)), y + int(rng.integers(4, 10)))], fill=(sh, sh, min(255, sh + 8)), width=2)
    return im


def make_filigree_armor_texture(size: int = 256, seed: int = 333) -> Image.Image:
    """Ornate Dark Souls pastel rose-steel Gothic filigree plate armor texture (rivets, bevels, & scroll engravings!)."""
    im = Image.new("RGB", (size, size), (242, 198, 224))
    d = ImageDraw.Draw(im)
    # Horizontal brushed metallic plate bands & specular gradient sheen
    for y in range(size):
        band = math.sin((y / float(size)) * math.pi * 6.0) * 14.0
        r = int(min(255, max(160, 238 + band)))
        g = int(min(255, max(130, 192 + band * 0.9)))
        b = int(min(255, max(150, 220 + band)))
        d.line([(0, y), (size, y)], fill=(r, g, b))
    # Overlapping Gothic articulated plate seams (dark rose-plum groove + bright pearl-gold highlight edge!)
    for py in (32, 88, 144, 200):
        d.line([(0, py), (size, py)], fill=(156, 98, 134), width=3)
        d.line([(0, py + 3), (size, py + 3)], fill=(255, 236, 248), width=2)
        # Hammered rose-gold rivets along each plate seam
        for rx in range(16, size, 32):
            d.ellipse([rx - 4, py - 10, rx + 4, py - 2], fill=(255, 238, 206), outline=(164, 108, 138), width=1)
    # Delicate Gothic floral diamond filigree scrollwork across the plates!
    for cy in (60, 116, 172, 228):
        for cx in range(32, size, 64):
            pts = [(cx, cy - 16), (cx + 18, cy), (cx, cy + 16), (cx - 18, cy), (cx, cy - 16)]
            d.line(pts, fill=(255, 232, 246), width=2)
            d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], outline=(196, 128, 168), width=2)
    # Vertical center spine ridge line
    d.line([(size // 2, 0), (size // 2, size)], fill=(255, 242, 250), width=3)
    d.line([(size // 2 + 3, 0), (size // 2 + 3, size)], fill=(172, 112, 148), width=2)
    return im


def make_reindeer_coat_texture(size: int = 256, seed: int = 626) -> Image.Image:
    """Realistic pastel-pink & warm cocoa-brown dappled reindeer coat with creamy-white markings."""
    im = Image.new("RGB", (size, size), (196, 146, 134))  # Warm pastel cocoa-rose base
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    # Soft pastel-pink & cocoa-brown coat mottling
    for _ in range(110):
        px, py = int(rng.integers(0, size)), int(rng.integers(0, size))
        rx, ry = int(rng.integers(10, 30)), int(rng.integers(10, 26))
        roll = rng.random()
        if roll < 0.42:
            col = (228, 170, 178)  # Pastel dusty rose-pink patch
        elif roll < 0.78:
            col = (158, 110, 94)   # Warm cocoa-brown patch
        else:
            col = (248, 238, 234)  # Creamy-white fawn fleck!
        d.ellipse([px - rx, py - ry, px + rx, py + ry], fill=col)
    # Fine directional fur hair strokes in warm brown, blush-pink & cream white
    for _ in range(720):
        x, y = int(rng.integers(0, size)), int(rng.integers(0, size))
        roll = rng.random()
        if roll < 0.30:
            c = (250, 242, 238)
        elif roll < 0.65:
            c = (232, 178, 188)
        else:
            c = (134, 88, 74)
        d.line([(x, y), (x + int(rng.integers(-2, 3)), y + int(rng.integers(5, 13)))], fill=c, width=2)
    return im


def make_scratched_sword_texture(size: int = 256, seed: int = 727) -> Image.Image:
    """Battle-worn brushed steel & subtle Damascus grain with diagonal combat scratches & edge nicks."""
    rng = np.random.default_rng(seed)
    arr = np.zeros((size, size, 3), dtype=np.float32)
    xs = np.linspace(0.0, 1.0, size)[None, :]
    fuller = 1.0 - 0.24 * np.exp(-((xs - 0.5) * 6.5) ** 2)
    edge_gleam = 1.0 + 0.14 * np.exp(-((np.abs(xs - 0.5) - 0.46) * 14.0) ** 2)
    ys = np.linspace(0.0, 1.0, size)[:, None]
    damascus = 0.06 * np.sin(xs * 22.0 + np.sin(ys * 18.0) * 1.8)
    val = np.clip((0.78 * fuller * edge_gleam + damascus), 0.35, 0.98)
    arr[:, :, 0] = val * 228.0
    arr[:, :, 1] = val * 204.0
    arr[:, :, 2] = val * 234.0
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    # Fine vertical brushed metal lines
    for _ in range(180):
        x = int(rng.integers(0, size))
        y0 = int(rng.integers(0, size))
        y1 = min(size, y0 + int(rng.integers(14, 52)))
        sh = int(rng.integers(168, 240))
        d.line([(x, y0), (x, y1)], fill=(sh, int(sh * 0.90), min(255, int(sh * 1.04))), width=1)
    # Bold diagonal battle scratches (dark gouge + bright raised metal burr!)
    for _ in range(56):
        x0 = int(rng.integers(0, size))
        y0 = int(rng.integers(0, size))
        ang = float(rng.uniform(-0.75, 0.75)) + (0.45 if rng.random() < 0.5 else -0.45)
        ln = float(rng.uniform(18, 76))
        x1 = int(x0 + np.cos(ang) * ln)
        y1 = int(y0 + np.sin(ang) * ln)
        d.line([(x0, y0), (x1, y1)], fill=(68, 52, 80), width=2)
        d.line([(x0 + 1, y0 + 1), (x1 + 1, y1 + 1)], fill=(252, 238, 250), width=1)
    # Chipped edge nicks along left & right borders
    for _ in range(18):
        ny = int(rng.integers(6, size - 6))
        side = 0 if rng.random() < 0.5 else size - 1
        dx = 7 if side == 0 else -7
        d.polygon([(side, ny - 3), (side + dx, ny), (side, ny + 3)], fill=(58, 42, 68))
    return im


def make_surreal_iris_texture(size: int = 128, seed: int = 828) -> Image.Image:
    """Hyper-detailed veined sclera + hypnotic concentric iris rings for Ham Bear & Mr. Minion."""
    im = Image.new("RGB", (size, size), (248, 238, 244))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    cx, cy = size // 2, size // 2
    # Subtle pastel-rose bloodshot veins radiating inward from outer sclera
    for _ in range(22):
        ang = float(rng.uniform(0, 2.0 * np.pi))
        r0 = size * 0.49
        pts = [(cx + np.cos(ang) * r0, cy + np.sin(ang) * r0)]
        for _ in range(4):
            r0 -= size * 0.065
            ang += float(rng.uniform(-0.22, 0.22))
            pts.append((cx + np.cos(ang) * r0, cy + np.sin(ang) * r0))
        d.line(pts, fill=(224, 118, 154), width=1)
    # Hypnotic concentric pastel-magenta & lavender iris rings
    for r, col in [
        (int(size * 0.30), (146, 54, 128)),
        (int(size * 0.25), (244, 134, 212)),
        (int(size * 0.19), (168, 224, 252)),
        (int(size * 0.14), (252, 168, 224)),
    ]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    # Radial iris striations
    for i in range(28):
        a = i * (2.0 * np.pi / 28.0)
        d.line([
            (cx + np.cos(a) * size * 0.10, cy + np.sin(a) * size * 0.10),
            (cx + np.cos(a) * size * 0.29, cy + np.sin(a) * size * 0.29),
        ], fill=(116, 38, 108), width=1)
    # Deep black pupil + dual crisp glossy catchlights
    pr = int(size * 0.10)
    d.ellipse([cx - pr, cy - pr, cx + pr, cy + pr], fill=(14, 10, 22))
    d.ellipse([cx - pr - 7, cy - pr - 7, cx - pr + 3, cy - pr + 3], fill=(255, 255, 255))
    d.ellipse([cx + pr - 1, cy + pr - 2, cx + pr + 4, cy + pr + 3], fill=(255, 244, 255))
    return im


def make_plush_eye_texture(size: int = 128, seed: int = 929) -> Image.Image:
    """Glossy Nintendo-plush / doll eye with warm radial iris depth & dual white catchlights."""
    im = Image.new("RGB", (size, size), (22, 16, 30))
    d = ImageDraw.Draw(im)
    cx, cy = size // 2, size // 2
    d.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], fill=(54, 34, 62))
    d.ellipse([cx - 36, cy - 36, cx + 36, cy + 36], fill=(28, 18, 36))
    d.arc([cx - 34, cy - 34, cx + 34, cy + 34], start=20, end=110, fill=(148, 112, 168), width=5)
    d.ellipse([cx - 24, cy - 26, cx - 4, cy - 6], fill=(255, 252, 255))
    d.ellipse([cx + 10, cy + 12, cx + 20, cy + 22], fill=(246, 232, 255))
    return im


def make_forest_ground_hires(size: int = 1024, seed: int = 404) -> Image.Image:
    """Crisp 1024x1024 seamless pastel-lavender loam, pebbles, moss micro-clumps, & fallen cherry petals."""
    rng = np.random.default_rng(seed)
    # Multi-frequency seamless tileable value noise (using periodic FFT-like trig harmonics + fine soil grain)
    y_g, x_g = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    tau = 2.0 * np.pi
    soil = (
        0.50
        + 0.14 * np.sin(x_g * tau * 3.0 + np.cos(y_g * tau * 2.0) * 1.4)
        + 0.10 * np.cos(y_g * tau * 5.0 - np.sin(x_g * tau * 4.0) * 1.2)
        + 0.08 * np.sin((x_g + y_g) * tau * 9.0) * np.cos((x_g - y_g) * tau * 7.0)
        + 0.06 * np.sin(x_g * tau * 17.0 + y_g * tau * 13.0)
    )
    fine = rng.normal(0.0, 0.065, size=(size, size)).astype(np.float32)
    val = np.clip(soil + fine, 0.18, 0.96)
    arr = np.zeros((size, size, 3), dtype=np.float32)
    # Rich pastel lavender-lilac forest loam
    arr[:, :, 0] = val * 224.0 + 18.0
    arr[:, :, 1] = val * 174.0 + 14.0
    arr[:, :, 2] = val * 232.0 + 20.0
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    # Micro soil clods & tiny river pebbles with dark contact shadow + bright top edge
    for _ in range(950):
        px, py = int(rng.integers(0, size)), int(rng.integers(0, size))
        rx, ry = int(rng.integers(2, 8)), int(rng.integers(2, 6))
        d.ellipse([px - rx + 1, py - ry + 2, px + rx + 1, py + ry + 2], fill=(102, 74, 120))
        sh = int(rng.integers(156, 224))
        d.ellipse([px - rx, py - ry, px + rx, py + ry], fill=(sh, int(sh * 0.84), min(255, int(sh * 1.04))))
    # Soft pastel-mint moss micro-tufts scattered across the soil
    for _ in range(360):
        mx, my = int(rng.integers(0, size)), int(rng.integers(0, size))
        mr = int(rng.integers(6, 18))
        d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(154, 198, 174))
    # Crisp fallen pastel-pink cherry blossom petals (tiny bright flecks!)
    for _ in range(280):
        fx, fy = int(rng.integers(0, size)), int(rng.integers(0, size))
        pr = int(rng.integers(2, 5))
        pcol = (255, 198, 226) if rng.random() < 0.65 else (255, 224, 240)
        d.ellipse([fx - pr, fy - pr + 1, fx + pr, fy + pr - 1], fill=pcol)
    return im


def make_chainmail_hires(size: int = 256) -> Image.Image:
    """Crisp 256x256 interwoven metallic pastel-rose chainmail rings with specular highlights."""
    im = Image.new("RGB", (size, size), (84, 52, 78))
    d = ImageDraw.Draw(im)
    step = 16
    for row in range(-1, size // step + 2):
        ox = (step // 2) if (row % 2 == 1) else 0
        cy = row * (step // 2 + 2)
        for col in range(-1, size // step + 2):
            cx = col * step + ox
            # Dark shadow ring underlap
            d.ellipse([cx - 7, cy - 6, cx + 7, cy + 8], outline=(54, 30, 52), width=3)
            # Metallic rose-silver ring body
            d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], outline=(218, 162, 198), width=2)
            # Bright top specular glint on each ring
            d.arc([cx - 6, cy - 6, cx + 6, cy + 6], start=210, end=330, fill=(255, 232, 248), width=2)
    return im


def make_crochet_hat_hires(size: int = 256) -> Image.Image:
    """Crisp 256x256 Granny Cherry Crochet Hat with fine yarn knit stitches, plump cherries & leaves."""
    im = Image.new("RGB", (size, size), (248, 188, 220))
    d = ImageDraw.Draw(im)
    # Fine horizontal & vertical crochet yarn loops
    for y in range(0, size, 8):
        shade = 240 if (y // 8) % 2 == 0 else 252
        d.line([(0, y), (size, y)], fill=(shade, int(shade * 0.76), int(shade * 0.89)), width=4)
        for x in range(0, size, 12):
            ox = 6 if (y // 8) % 2 == 1 else 0
            d.arc([x + ox - 5, y - 3, x + ox + 5, y + 6], start=0, end=180, fill=(214, 146, 184), width=2)
    # Soft cream scalloped brim band along bottom
    d.rectangle([0, size - 36, size, size], fill=(255, 236, 246))
    for x in range(0, size, 16):
        d.line([(x, size - 36), (x, size)], fill=(230, 178, 206), width=2)
    # Crisp cherry pairs with curved green stems, leafy fronds, & glossy highlights!
    for cx in (42, 128, 214):
        cy = 122
        # Curved green stems
        d.line([(cx - 16, cy + 16), (cx, cy - 28)], fill=(66, 152, 82), width=5)
        d.line([(cx + 16, cy + 20), (cx, cy - 28)], fill=(66, 152, 82), width=5)
        # Leafy green frond
        d.ellipse([cx - 2, cy - 38, cx + 26, cy - 18], fill=(82, 178, 96), outline=(52, 122, 64), width=2)
        # Plump twin red cherries with dark outline & bright specular shine
        for ox, oy in ((-18, 22), (18, 26)):
            d.ellipse([cx + ox - 16, cy + oy - 15, cx + ox + 16, cy + oy + 15], fill=(228, 36, 68), outline=(142, 18, 40), width=2)
            d.ellipse([cx + ox - 9, cy + oy - 9, cx + ox - 1, cy + oy - 1], fill=(255, 196, 212))
    return im


def make_carrot_bulb_texture(size: int = 256, seed: int = 505) -> Image.Image:
    """Organic MHW fibrous root-bulb skin with horizontal tuber rings, vertical fibers & earthy base soil."""
    rng = np.random.default_rng(seed)
    y_g, x_g = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    # Warm pastel peach-rose bulb fading to earthy lavender-plum soil staining near bottom (y_g > 0.72)
    soil = np.clip((y_g - 0.62) / 0.38, 0.0, 1.0)
    rings = 0.07 * np.sin(y_g * 2.0 * np.pi * 16.0 + np.sin(x_g * 2.0 * np.pi * 3.0) * 0.9)
    fibers = 0.05 * np.sin(x_g * 2.0 * np.pi * 24.0 + y_g * 8.0)
    val = np.clip(0.86 + rings + fibers, 0.55, 1.0)
    arr = np.zeros((size, size, 3), dtype=np.float32)
    arr[:, :, 0] = (val * 244.0) * (1.0 - soil * 0.42) + 116.0 * (soil * 0.42)
    arr[:, :, 1] = (val * 194.0) * (1.0 - soil * 0.48) + 88.0 * (soil * 0.48)
    arr[:, :, 2] = (val * 184.0) * (1.0 - soil * 0.30) + 132.0 * (soil * 0.30)
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    # Crisp horizontal carrot root-creases & tiny rootlet hairs
    for _ in range(44):
        ry = int(rng.integers(14, size - 14))
        rx0 = int(rng.integers(0, size - 36))
        rw = int(rng.integers(24, 96))
        d.line([(rx0, ry), (rx0 + rw, ry + int(rng.integers(-3, 4)))], fill=(154, 96, 108), width=2)
        d.line([(rx0, ry + 2), (rx0 + rw, ry + 2 + int(rng.integers(-2, 3)))], fill=(255, 224, 218), width=1)
    # Subtle earthy soil speckles near root base
    for _ in range(180):
        sx = int(rng.integers(0, size))
        sy = int(rng.integers(int(size * 0.58), size))
        r = int(rng.integers(1, 4))
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(104, 72, 112))
    return im


def make_rose_petal_texture(size: int = 256, seed: int = 606) -> Image.Image:
    """Lush MHW silky rose petal: deep magenta throat -> pastel blush edge, delicate veins & glistening dewdrops!"""
    rng = np.random.default_rng(seed)
    y_g, x_g = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    # y_g = 0 at petal base (deep luminous magenta-rose), y_g = 1 at ruffled tip (soft luminous pastel blush!)
    edge_soft = 1.0 - 0.14 * ((x_g - 0.5) * 2.0) ** 2
    arr = np.zeros((size, size, 3), dtype=np.float32)
    arr[:, :, 0] = (232.0 + 23.0 * y_g) * edge_soft
    arr[:, :, 1] = (92.0 + 128.0 * (y_g ** 0.78)) * edge_soft
    arr[:, :, 2] = (154.0 + 88.0 * (y_g ** 0.82)) * edge_soft
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    # Delicate branching botanical veins radiating upward from petal base (cx, 0)
    cx = size // 2
    for vi in range(-7, 8):
        pts = [(cx + vi * 4, 0)]
        px, py = float(cx + vi * 4), 0.0
        for step in range(1, 9):
            u = step / 8.0
            px = cx + vi * (4.0 + u * 16.5) + math.sin(u * 4.5 + vi) * 3.5
            py = u * size
            pts.append((px, py))
        vcol = (255, 206, 232) if abs(vi) <= 2 else (218, 118, 168)
        d.line(pts, fill=vcol, width=2 if vi == 0 else 1)
    # Glistening MHW dewdrops resting on the silky petal surface!
    for _ in range(14):
        dx = int(rng.integers(26, size - 26))
        dy = int(rng.integers(32, size - 24))
        dr = int(rng.integers(3, 7))
        d.ellipse([dx - dr, dy - dr + 1, dx + dr, dy + dr + 1], fill=(176, 86, 134))
        d.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=(255, 224, 242))
        d.ellipse([dx - dr + 1, dy - dr + 1, dx - dr + 4, dy - dr + 4], fill=(255, 255, 255))
    return im


def make_botanical_leaf_texture(size: int = 256, seed: int = 707) -> Image.Image:
    """Lush MHW pastel-mint tropical leaf with pale midrib, feathery lateral veins & dew highlights."""
    rng = np.random.default_rng(seed)
    y_g, x_g = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    dist_mid = np.abs(x_g - 0.5) * 2.0
    arr = np.zeros((size, size, 3), dtype=np.float32)
    # Deeper sage-emerald along outer edges -> luminous mint-pastel near midrib & tip
    arr[:, :, 0] = 136.0 + 48.0 * y_g - 28.0 * dist_mid
    arr[:, :, 1] = 204.0 + 38.0 * y_g - 32.0 * dist_mid
    arr[:, :, 2] = 162.0 + 36.0 * y_g - 24.0 * dist_mid
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    cx = size // 2
    # Pale luminous central midrib
    d.line([(cx, 0), (cx, size)], fill=(224, 252, 234), width=5)
    d.line([(cx + 3, 0), (cx + 3, size)], fill=(92, 152, 118), width=2)
    # Feathery diagonal lateral veins curving toward the leaf tip
    for ly in range(18, size - 12, 22):
        for s in (-1, 1):
            d.line([(cx, ly), (cx + s * 64, ly + 22), (cx + s * 118, ly + 30)], fill=(198, 242, 214), width=2)
            d.line([(cx, ly + 2), (cx + s * 64, ly + 24)], fill=(96, 156, 122), width=1)
    # Tiny glistening dew droplets
    for _ in range(10):
        dx = int(rng.integers(32, size - 32))
        dy = int(rng.integers(24, size - 24))
        dr = int(rng.integers(3, 6))
        d.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=(232, 255, 244))
        d.ellipse([dx - dr + 1, dy - dr + 1, dx - dr + 3, dy - dr + 3], fill=(255, 255, 255))
    return im


def make_moon_rock_texture(size: int = 512, seed: int = 1337) -> Image.Image:
    """Majora's Mask cratered volcanic moon rock: pockmarked craters, rugged basalt ridges & ominous fissures."""
    rng = np.random.default_rng(seed)
    y_g, x_g = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    tau = 2.0 * np.pi
    rock = (
        0.58
        + 0.14 * np.sin(x_g * tau * 4.0 + np.cos(y_g * tau * 3.0) * 1.6)
        + 0.10 * np.cos(y_g * tau * 7.0 - np.sin(x_g * tau * 6.0) * 1.2)
        + 0.08 * np.sin((x_g + y_g) * tau * 13.0)
        + rng.normal(0.0, 0.055, size=(size, size)).astype(np.float32)
    )
    val = np.clip(rock, 0.22, 0.96)
    arr = np.zeros((size, size, 3), dtype=np.float32)
    arr[:, :, 0] = val * 186.0 + 18.0
    arr[:, :, 1] = val * 168.0 + 14.0
    arr[:, :, 2] = val * 204.0 + 22.0
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    # Deep Majora's Mask pockmarked impact craters (bright raised rim + dark recessed bowl!)
    for _ in range(95):
        cx = int(rng.integers(0, size))
        cy = int(rng.integers(0, size))
        cr = int(rng.integers(6, 32))
        d.ellipse([cx - cr - 2, cy - cr - 2, cx + cr + 2, cy + cr + 2], fill=(216, 198, 228))
        d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=(92, 76, 112))
        d.ellipse([cx - cr + 3, cy - cr + 4, cx + cr - 1, cy + cr - 1], fill=(134, 116, 154))
    # Ominous jagged rocky cracks & fissures across the moon's surface
    for _ in range(28):
        fx, fy = float(rng.uniform(0, size)), float(rng.uniform(0, size))
        pts = [(fx, fy)]
        ang = float(rng.uniform(0, tau))
        for _ in range(6):
            ang += float(rng.uniform(-0.7, 0.7))
            fx += math.cos(ang) * float(rng.uniform(10, 28))
            fy += math.sin(ang) * float(rng.uniform(10, 28))
            pts.append((fx, fy))
        d.line(pts, fill=(48, 34, 62), width=int(rng.integers(2, 4)))
        d.line([(px + 1, py + 1) for px, py in pts], fill=(196, 178, 212), width=1)
    return im


def make_flesh_tendril_texture(size: int = 256, seed: int = 666) -> Image.Image:
    """Raw striated crimson flesh, pale torn sinew streaks, dark veins & wet glossy gore sheen."""
    rng = np.random.default_rng(seed)
    y_g, x_g = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    # Vertical striated muscle fibers
    striation = 0.50 + 0.22 * np.sin(x_g * 2.0 * np.pi * 18.0 + np.sin(y_g * 12.0) * 1.4) + 0.14 * np.cos(y_g * 2.0 * np.pi * 6.0)
    val = np.clip(striation + rng.normal(0.0, 0.06, size=(size, size)).astype(np.float32), 0.15, 1.0)
    arr = np.zeros((size, size, 3), dtype=np.float32)
    arr[:, :, 0] = val * 198.0 + 34.0
    arr[:, :, 1] = val * 44.0 + 10.0
    arr[:, :, 2] = val * 62.0 + 16.0
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    # Pale glistening torn sinew & fascia streaks running along the flesh
    for _ in range(36):
        sx = float(rng.uniform(0, size))
        pts = [(sx, 0.0)]
        for step in range(1, 9):
            sx += float(rng.uniform(-7, 7))
            pts.append((sx, step * (size / 8.0)))
        d.line(pts, fill=(238, 172, 182), width=int(rng.integers(1, 3)))
    # Dark bruised coagulated veins
    for _ in range(28):
        vx = float(rng.uniform(0, size))
        vy = float(rng.uniform(0, size))
        pts = [(vx, vy)]
        for _ in range(5):
            vx += float(rng.uniform(-12, 12))
            vy += float(rng.uniform(8, 28))
            pts.append((vx, vy))
        d.line(pts, fill=(68, 12, 26), width=2)
    return im


def make_bone_texture(size: int = 256, seed: int = 777) -> Image.Image:
    """Weathered anatomical ivory bone: longitudinal calcified grain, porous pits, hairline cracks & blood-stained ends."""
    rng = np.random.default_rng(seed)
    y_g, x_g = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    # Warm aged-ivory bone with subtle darker joint ends (y near 0 or 1)
    end_stain = np.clip(1.0 - np.sin(y_g * np.pi) ** 0.55, 0.0, 1.0)
    grain = 0.88 + 0.07 * np.sin(x_g * 2.0 * np.pi * 16.0 + np.sin(y_g * 10.0) * 0.7) + rng.normal(0.0, 0.035, size=(size, size)).astype(np.float32)
    val = np.clip(grain, 0.55, 1.0)
    arr = np.zeros((size, size, 3), dtype=np.float32)
    arr[:, :, 0] = (val * 244.0) * (1.0 - end_stain * 0.22) + 158.0 * (end_stain * 0.22)
    arr[:, :, 1] = (val * 234.0) * (1.0 - end_stain * 0.56) + 52.0 * (end_stain * 0.56)
    arr[:, :, 2] = (val * 212.0) * (1.0 - end_stain * 0.54) + 64.0 * (end_stain * 0.54)
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    # Fine longitudinal osteon striations
    for _ in range(90):
        x = int(rng.integers(0, size))
        y0 = int(rng.integers(0, size))
        y1 = min(size, y0 + int(rng.integers(16, 68)))
        d.line([(x, y0), (x + int(rng.integers(-2, 3)), y1)], fill=(192, 178, 152), width=1)
    # Porous trabecular marrow micro-pits & calcified bone pores
    for _ in range(210):
        px, py = int(rng.integers(0, size)), int(rng.integers(0, size))
        r = int(rng.integers(1, 3))
        d.ellipse([px - r, py - r, px + r, py + r], fill=(156, 138, 118))
    # Sharp dark anatomical hairline cracks
    for _ in range(18):
        fx, fy = float(rng.uniform(0, size)), float(rng.uniform(0, size))
        pts = [(fx, fy)]
        for _ in range(5):
            fx += float(rng.uniform(-9, 9))
            fy += float(rng.uniform(6, 22))
            pts.append((fx, fy))
        d.line(pts, fill=(104, 86, 74), width=1)
    return im
