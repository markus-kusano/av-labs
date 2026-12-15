#!/usr/bin/env python3
"""
Stage 17: Low-Poly N64 Ocarina of Time Style — Mr. Teehee's Shadow Temple!
Rendered with headless OpenGL 3.3+ (moderngl + xvfb-run):
- Narrow dark hallway with dirty faded pastel-pink brick texture & flickering wall torches
- Opens into a foggy Shadow Temple courtyard with a gnarled tree & puffy pink leaves
- Curvey pastel-pink Link Mr. Teehee with dark shadowy belts, gauntlets, boots,
  back shield & sword scabbard, pointed pink cap, and glowing Navi fairy
- Spooky pastel-purple unicorn enemy with pastel rainbow mane/tail & pastel-blue bottom
  jumping up and down in the foggy courtyard!
"""
import subprocess
import time
import numpy as np
import moderngl
from PIL import Image, ImageDraw

WAV_PATH = "/home/antigravity/av-labs/out/stage15_b_bukem_dnb_extended.wav"
OUT_MP4 = "/home/antigravity/av-labs/out/stage17l_full_moveset.mp4"

W, H = 960, 720  # Classic N64 4:3 crisp aspect ratio
FPS = 30
DURATION = 24.0


# --- Math Helpers (Column-major 4x4 matrices for OpenGL) ---
def mat4_identity():
    return np.eye(4, dtype=np.float32)


def mat4_translate(x, y, z):
    m = np.eye(4, dtype=np.float32)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def mat4_scale(sx, sy, sz):
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[1, 1], m[2, 2] = sx, sy, sz
    return m


def mat4_rot_x(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4, dtype=np.float32)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def mat4_rot_y(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def mat4_rot_z(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def mat4_perspective(fov_deg, aspect, near, far):
    f = 1.0 / np.tan(np.radians(fov_deg) * 0.5)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = (2.0 * far * near) / (near - far)
    m[3, 2] = -1.0
    return m


def mat4_look_at(eye, target, up=(0.0, 1.0, 0.0)):
    eye = np.asarray(eye, dtype=np.float32)
    target = np.asarray(target, dtype=np.float32)
    up = np.asarray(up, dtype=np.float32)
    f = target - eye
    f /= np.linalg.norm(f) + 1e-8
    s = np.cross(f, up)
    s /= np.linalg.norm(s) + 1e-8
    u = np.cross(s, f)
    m = np.eye(4, dtype=np.float32)
    m[0, :3] = s
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3] = -np.dot(s, eye)
    m[1, 3] = -np.dot(u, eye)
    m[2, 3] = np.dot(f, eye)
    return m


# --- Low-Poly Mesh Builders (pos3 + normal3 + uv2 + color3 = 11 floats/vert) ---
def make_box(w=1.0, h=1.0, d=1.0, color=(1, 1, 1), uv_scale=(1.0, 1.0)):
    hw, hh, hd = w * 0.5, h * 0.5, d * 0.5
    faces = [
        # (normal, [(x,y,z,u,v), ...])
        ((0, 0, 1),  [(-hw, -hh, hd, 0, 0), (hw, -hh, hd, 1, 0), (hw, hh, hd, 1, 1), (-hw, hh, hd, 0, 1)]),
        ((0, 0, -1), [(hw, -hh, -hd, 0, 0), (-hw, -hh, -hd, 1, 0), (-hw, hh, -hd, 1, 1), (hw, hh, -hd, 0, 1)]),
        ((1, 0, 0),  [(hw, -hh, hd, 0, 0), (hw, -hh, -hd, 1, 0), (hw, hh, -hd, 1, 1), (hw, hh, hd, 0, 1)]),
        ((-1, 0, 0), [(-hw, -hh, -hd, 0, 0), (-hw, -hh, hd, 1, 0), (-hw, hh, hd, 1, 1), (-hw, hh, -hd, 0, 1)]),
        ((0, 1, 0),  [(-hw, hh, hd, 0, 0), (hw, hh, hd, 1, 0), (hw, hh, -hd, 1, 1), (-hw, hh, -hd, 0, 1)]),
        ((0, -1, 0), [(-hw, -hh, -hd, 0, 0), (hw, -hh, -hd, 1, 0), (hw, -hh, hd, 1, 1), (-hw, -hh, hd, 0, 1)]),
    ]
    verts = []
    for n, quad in faces:
        for idx in (0, 1, 2, 0, 2, 3):
            x, y, z, u, v = quad[idx]
            verts.extend([x, y, z, n[0], n[1], n[2], u * uv_scale[0], v * uv_scale[1], color[0], color[1], color[2]])
    return np.array(verts, dtype=np.float32)


def make_lathe(profile, segs=10, color=(1, 1, 1), rx_scale=1.0, rz_scale=1.0, uv_u_repeat=1.0):
    """
    Revolves a 2D profile [(radius, y), ...] around Y axis into low-poly triangles.
    Great for curvey torsos, flared tunics, hats, limbs, horns, and tree trunks!
    """
    verts = []
    angs = np.linspace(0, 2 * np.pi, segs + 1)
    for k in range(len(profile) - 1):
        r0, y0 = profile[k]
        r1, y1 = profile[k + 1]
        for s in range(segs):
            a0, a1 = angs[s], angs[s + 1]
            p00 = np.array([r0 * np.cos(a0) * rx_scale, y0, r0 * np.sin(a0) * rz_scale])
            p10 = np.array([r0 * np.cos(a1) * rx_scale, y0, r0 * np.sin(a1) * rz_scale])
            p11 = np.array([r1 * np.cos(a1) * rx_scale, y1, r1 * np.sin(a1) * rz_scale])
            p01 = np.array([r1 * np.cos(a0) * rx_scale, y1, r1 * np.sin(a0) * rz_scale])

            v0 = k / max(len(profile) - 1, 1)
            v1 = (k + 1) / max(len(profile) - 1, 1)
            u0 = (s / segs) * uv_u_repeat
            u1 = ((s + 1) / segs) * uv_u_repeat
            tris_uv = [
                ((p00, u0, v0), (p10, u1, v0), (p11, u1, v1)),
                ((p00, u0, v0), (p11, u1, v1), (p01, u0, v1)),
            ]
            for tri_uv in tris_uv:
                pA, pB, pC = tri_uv[0][0], tri_uv[1][0], tri_uv[2][0]
                n = np.cross(pB - pA, pC - pA)
                ln = np.linalg.norm(n)
                if ln < 1e-6:
                    continue
                n /= ln
                for pt, uu, vv in tri_uv:
                    verts.extend([pt[0], pt[1], pt[2], n[0], n[1], n[2], uu, vv, color[0], color[1], color[2]])
    return np.array(verts, dtype=np.float32)




def make_black_knight_greatsword():
    """
    Sculpted shorter all-black Black Knight Greatsword (~1.30 units) with rounded
    inward cutouts, mid-blade barbs, leaf tip, and diamond-beveled sharp edges.
    """
    profile = [
        (0.00, 0.135, 0.032),
        (0.14, 0.100, 0.030),
        (0.32, 0.085, 0.028),
        (0.46, 0.105, 0.028),
        (0.56, 0.155, 0.026),  # mid-blade barbs
        (0.63, 0.090, 0.026),  # rounded cutout 2
        (0.84, 0.102, 0.024),
        (0.98, 0.146, 0.022),  # leaf flare
        (1.30, 0.004, 0.003),  # sharp tip
    ]
    spine_col = (0.07, 0.06, 0.09)
    edge_col = (0.14, 0.11, 0.16)
    verts = []
    for k in range(len(profile) - 1):
        y0, w0, z0 = profile[k]
        y1, w1, z1 = profile[k + 1]
        ring0 = [
            (np.array([0.0, y0, z0]), spine_col),
            (np.array([w0, y0, 0.0]), edge_col),
            (np.array([0.0, y0, -z0]), spine_col),
            (np.array([-w0, y0, 0.0]), edge_col),
        ]
        ring1 = [
            (np.array([0.0, y1, z1]), spine_col),
            (np.array([w1, y1, 0.0]), edge_col),
            (np.array([0.0, y1, -z1]), spine_col),
            (np.array([-w1, y1, 0.0]), edge_col),
        ]
        for s in range(4):
            sn = (s + 1) % 4
            p00, c00 = ring0[s]
            p10, c10 = ring0[sn]
            p11, c11 = ring1[sn]
            p01, c01 = ring1[s]
            for tri in (((p00, c00), (p10, c10), (p11, c11)), ((p00, c00), (p11, c11), (p01, c01))):
                n = np.cross(tri[1][0] - tri[0][0], tri[2][0] - tri[0][0])
                ln = np.linalg.norm(n)
                if ln < 1e-6:
                    continue
                n /= ln
                for pt, col in tri:
                    verts.extend([pt[0], pt[1], pt[2], n[0], n[1], n[2], 0.5, 0.5, col[0], col[1], col[2]])
    return np.array(verts, dtype=np.float32)

def make_slash_crescent(r_in=1.25, r_out=1.92, half_arc=1.15, segs=12, color=(1.0, 0.65, 0.86)):
    """Partial front-facing crescent slash arc (no 360-deg ring behind character!)."""
    verts = []
    angs = np.linspace(-half_arc, half_arc, segs + 1)
    for s in range(segs):
        a0, a1 = angs[s], angs[s + 1]
        # Taper thickness at both ends of the crescent
        t0 = np.sin(((s) / segs) * np.pi)
        t1 = np.sin(((s + 1) / segs) * np.pi)
        ro0 = r_in + (r_out - r_in) * (0.25 + 0.75 * t0)
        ro1 = r_in + (r_out - r_in) * (0.25 + 0.75 * t1)
        p00 = np.array([r_in * np.sin(a0), 0.0, r_in * np.cos(a0)])
        p10 = np.array([ro0 * np.sin(a0), 0.0, ro0 * np.cos(a0)])
        p11 = np.array([ro1 * np.sin(a1), 0.0, ro1 * np.cos(a1)])
        p01 = np.array([r_in * np.sin(a1), 0.0, r_in * np.cos(a1)])
        for tri in ((p00, p10, p11), (p00, p11, p01), (p00, p11, p10), (p00, p01, p11)):
            for pt in tri:
                verts.extend([pt[0], pt[1], pt[2], 0.0, 1.0, 0.0, 0.5, 0.5, color[0], color[1], color[2]])
    return np.array(verts, dtype=np.float32)

def make_octa_puff(radius=1.0, color=(1, 1, 1)):
    """Low-poly N64 puffball (for tree leaves, unicorn mane puffs, and torch flames)."""
    pts = [
        (0, radius, 0), (radius, 0, 0), (0, 0, radius),
        (-radius, 0, 0), (0, 0, -radius), (0, -radius, 0),
    ]
    tris = [
        (0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 1, 4),
        (5, 1, 2), (5, 2, 3), (5, 3, 4), (5, 4, 1),
    ]
    verts = []
    for i0, i1, i2 in tris:
        p0, p1, p2 = np.array(pts[i0]), np.array(pts[i1]), np.array(pts[i2])
        n = np.cross(p1 - p0, p2 - p0)
        n /= np.linalg.norm(n) + 1e-8
        for pt in (p0, p1, p2):
            verts.extend([pt[0], pt[1], pt[2], n[0], n[1], n[2], 0.5, 0.5, color[0], color[1], color[2]])
    return np.array(verts, dtype=np.float32)


# --- Procedural N64 Textures ---
def make_dirty_pink_brick_texture() -> Image.Image:
    """64x64 dirty faded pastel-pink Shadow Temple brick texture."""
    rng = np.random.default_rng(77)
    im = Image.new("RGB", (64, 64), (72, 46, 62))  # dark dusty plum mortar
    d = ImageDraw.Draw(im)
    row_h = 16
    brick_w = 32
    for row in range(4):
        y0 = row * row_h
        offset = 16 if (row % 2 == 1) else 0
        for col in range(-1, 3):
            x0 = col * brick_w + offset
            tone = int(rng.integers(-12, 14))
            r = np.clip(168 + tone, 120, 210)
            g = np.clip(108 + tone // 2, 75, 145)
            b = np.clip(134 + tone, 95, 170)
            d.rectangle([x0 + 1, y0 + 1, x0 + brick_w - 2, y0 + row_h - 2], fill=(r, g, b))
            # Top highlight & bottom shadow grime
            d.line([(x0 + 1, y0 + 1), (x0 + brick_w - 2, y0 + 1)], fill=(min(255, r + 22), min(255, g + 18), min(255, b + 20)))
            d.line([(x0 + 1, y0 + row_h - 2), (x0 + brick_w - 2, y0 + row_h - 2)], fill=(r - 32, g - 26, b - 28))
    # Dirty speckles / weathering
    arr = np.asarray(im).copy().astype(np.int32)
    noise = rng.integers(-18, 15, size=(64, 64, 1))
    arr = np.clip(arr + noise, 25, 235).astype(np.uint8)
    return Image.fromarray(arr, "RGB")




def make_crochet_hat_texture() -> Image.Image:
    """64x64 pastel-pink & cream granny-square crochet texture with red cherries."""
    im = Image.new("RGB", (64, 64), (250, 175, 208))
    d = ImageDraw.Draw(im)
    # Pink ruffled brim (bottom v=0..16)
    d.rectangle([0, 0, 63, 16], fill=(248, 152, 194))
    for x in range(0, 64, 8):
        d.rectangle([x + 2, 2, x + 5, 12], fill=(255, 205, 226))
    # Cream granny-square center with red cherries & green leaves
    d.rectangle([6, 18, 57, 56], fill=(255, 244, 246), outline=(245, 160, 198), width=3)
    d.line([(32, 26), (22, 42)], fill=(95, 175, 92), width=3)
    d.line([(32, 26), (42, 42)], fill=(95, 175, 92), width=3)
    d.polygon([(32, 24), (44, 20), (39, 29)], fill=(88, 165, 86))
    d.ellipse([13, 37, 27, 51], fill=(235, 38, 72), outline=(165, 20, 48))
    d.ellipse([36, 37, 50, 51], fill=(235, 38, 72), outline=(165, 20, 48))
    d.point([(18, 41), (19, 41), (41, 41), (42, 41)], fill=(255, 210, 220))
    return im

def make_cherry_shield_texture() -> Image.Image:
    """64x64 weathered dark-wood shield texture with a faded pastel cherry emblem."""
    rng = np.random.default_rng(314)
    im = Image.new("RGB", (64, 64), (66, 44, 52))
    d = ImageDraw.Draw(im)
    # Wood grain planks & dark border
    for x in range(0, 64, 8):
        shade = int(rng.integers(-8, 9))
        d.rectangle([x, 0, x + 7, 63], fill=(66 + shade, 44 + shade // 2, 52 + shade))
    d.rectangle([0, 0, 63, 63], outline=(42, 26, 36), width=4)
    # Faded sage stem & leaf
    d.line([(32, 16), (23, 34)], fill=(118, 138, 108), width=2)
    d.line([(32, 16), (41, 34)], fill=(118, 138, 108), width=2)
    d.polygon([(32, 15), (42, 12), (38, 20)], fill=(112, 134, 104))
    # Two faded pastel-crimson cherries painted on the wood
    d.ellipse([16, 32, 29, 46], fill=(178, 86, 112), outline=(118, 52, 74))
    d.ellipse([34, 32, 47, 46], fill=(178, 86, 112), outline=(118, 52, 74))
    d.point([(20, 36), (21, 36), (38, 36), (39, 36)], fill=(224, 164, 178))
    arr = np.asarray(im).astype(np.int32) + rng.integers(-8, 8, size=(64, 64, 1))
    return Image.fromarray(np.clip(arr, 15, 240).astype(np.uint8), "RGB")

def make_courtyard_stone_texture() -> Image.Image:
    """64x64 foggy dark-lavender stone floor texture."""
    rng = np.random.default_rng(99)
    arr = np.zeros((64, 64, 3), dtype=np.uint8)
    arr[:, :] = [88, 66, 94]
    im = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(im)
    for y in range(0, 64, 16):
        d.line([(0, y), (63, y)], fill=(54, 38, 62))
    for x in range(0, 64, 16):
        d.line([(x, 0), (x, 63)], fill=(54, 38, 62))
    arr = np.asarray(im).astype(np.int32) + rng.integers(-10, 10, size=(64, 64, 1))
    return Image.fromarray(np.clip(arr, 20, 200).astype(np.uint8), "RGB")


VERTEX_SHADER = """
#version 330
in vec3 in_pos;
in vec3 in_norm;
in vec2 in_uv;
in vec3 in_col;

uniform mat4 u_mvp;
uniform mat4 u_model;

out vec3 v_world_pos;
out vec3 v_norm;
out vec2 v_uv;
out vec3 v_col;

void main() {
    vec4 wp = u_model * vec4(in_pos, 1.0);
    v_world_pos = wp.xyz;
    v_norm = normalize(mat3(u_model) * in_norm);
    v_uv = in_uv;
    v_col = in_col;
    gl_Position = u_mvp * vec4(in_pos, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330
in vec3 v_world_pos;
in vec3 v_norm;
in vec2 v_uv;
in vec3 v_col;

uniform sampler2D u_tex;
uniform int u_use_tex;
uniform vec3 u_cam_pos;
uniform vec3 u_fog_col;
uniform float u_fog_density;
uniform float u_emissive;
uniform int u_is_trail;

// Up to 6 flickering torch point lights + Navi light
uniform vec3 u_lights[7];
uniform vec3 u_light_cols[7];

out vec4 f_color;

void main() {
    if (u_is_trail == 1) {
        vec3 trail_dark = vec3(0.15, 0.08, 0.17);
        vec3 trail_pink = vec3(0.95, 0.56, 0.76);
        vec3 t_col = mix(trail_dark, trail_pink, smoothstep(0.0, 1.0, 0.35 * v_uv.x + 0.65 * v_uv.y));
        float a = pow(clamp(v_uv.x, 0.0, 1.0), 1.30) * (0.28 + 0.44 * clamp(v_uv.y, 0.0, 1.0));
        f_color = vec4(t_col, a);
        return;
    }
    vec3 base = v_col;
    if (u_use_tex == 1) {
        base *= texture(u_tex, v_uv).rgb;
    }

    // Moonlit ambient + soft directional fill
    vec3 N = normalize(v_norm);
    vec3 dir_light = normalize(vec3(0.3, 0.9, 0.4));
    float diff = max(dot(N, dir_light), 0.0) * 0.42;
    vec3 lit = base * (vec3(0.30, 0.24, 0.36) + vec3(0.75, 0.68, 0.85) * diff);

    // Point lights (wall torches + Navi)
    for (int i = 0; i < 7; i++) {
        vec3 to_l = u_lights[i] - v_world_pos;
        float dist = length(to_l);
        float atten = 1.0 / (1.0 + 0.14 * dist + 0.07 * dist * dist);
        float ndl = max(dot(N, normalize(to_l)), 0.15);
        lit += base * u_light_cols[i] * ndl * atten;
    }

    lit += base * u_emissive;

    // N64 Exponential Distance Fog
    float cam_dist = length(u_cam_pos - v_world_pos);
    float fog_f = 1.0 - exp(-pow(cam_dist * u_fog_density, 2.0));
    fog_f = clamp(fog_f, 0.0, 0.92);
    vec3 final_col = mix(lit, u_fog_col, fog_f);

    f_color = vec4(clamp(final_col, 0.0, 1.0), 1.0);
}
"""


def main():
    t0 = time.time()
    ctx = moderngl.create_standalone_context()
    ctx.enable(moderngl.DEPTH_TEST)
    ctx.enable(moderngl.BLEND)
    ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
    prog = ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=FRAGMENT_SHADER)

    fbo = ctx.simple_framebuffer((W, H))
    fbo.use()

    def upload_mesh(verts: np.ndarray):
        vbo = ctx.buffer(verts.tobytes())
        return ctx.vertex_array(prog, [(vbo, "3f 3f 2f 3f", "in_pos", "in_norm", "in_uv", "in_col")])

    # Textures
    brick_im = make_dirty_pink_brick_texture()
    tex_brick = ctx.texture((64, 64), 3, brick_im.tobytes())
    tex_brick.filter = (moderngl.LINEAR, moderngl.LINEAR)  # Classic N64 bilinear!

    stone_im = make_courtyard_stone_texture()
    tex_stone = ctx.texture((64, 64), 3, stone_im.tobytes())
    tex_stone.filter = (moderngl.LINEAR, moderngl.LINEAR)

    shield_im = make_cherry_shield_texture().transpose(Image.FLIP_TOP_BOTTOM)
    tex_shield = ctx.texture((64, 64), 3, shield_im.tobytes())
    tex_shield.filter = (moderngl.LINEAR, moderngl.LINEAR)

    hat_im = make_crochet_hat_texture()
    tex_hat = ctx.texture((64, 64), 3, hat_im.tobytes())
    tex_hat.filter = (moderngl.LINEAR, moderngl.LINEAR)

    # --- Build Environment Geometry ---
    # Narrow Hallway (x in [-2.2, +2.2], y in [0, 3.6], z in [2.0, -14.0])
    hall_floor = upload_mesh(make_box(4.4, 0.2, 16.0, (1.0, 0.92, 0.95), (2.2, 8.0)))
    hall_ceil = upload_mesh(make_box(4.4, 0.2, 16.0, (0.75, 0.65, 0.78), (2.2, 8.0)))
    hall_wall_l = upload_mesh(make_box(0.3, 3.6, 16.0, (1.0, 0.95, 0.98), (8.0, 1.8)))
    hall_wall_r = upload_mesh(make_box(0.3, 3.6, 16.0, (1.0, 0.95, 0.98), (8.0, 1.8)))
    arch_top = upload_mesh(make_box(4.8, 0.9, 0.6, (0.85, 0.72, 0.80), (2.4, 0.5)))

    # Open Foggy Courtyard (z in [-14, -40], x in [-16, +16])
    court_floor = upload_mesh(make_box(32.0, 0.2, 26.0, (0.95, 0.85, 0.95), (12.0, 10.0)))
    pillar_mesh = upload_mesh(make_box(1.1, 5.0, 1.1, (0.82, 0.68, 0.78), (1.0, 2.5)))

    # Torches (dark iron sconce + glowing flame puff)
    sconce_mesh = upload_mesh(make_box(0.16, 0.45, 0.16, (0.18, 0.14, 0.20)))
    flame_mesh = upload_mesh(make_octa_puff(0.18, (1.0, 0.58, 0.35)))

    # Gnarled Temple Tree with Pink Puffy Leaves
    trunk_mesh = upload_mesh(make_lathe([(0.48, 0.0), (0.32, 1.2), (0.26, 2.5), (0.18, 3.4)], segs=8, color=(0.30, 0.20, 0.26)))
    leaf_puff_a = upload_mesh(make_octa_puff(1.15, (0.98, 0.66, 0.82)))
    leaf_puff_b = upload_mesh(make_octa_puff(0.95, (1.00, 0.78, 0.88)))

    # --- Build Curvey Pastel-Pink Link Mr. Teehee (with Shadowy Dark Belts & Shield!) ---
    # Curvey hourglass torso & flared skirt tunic
    teehee_tunic = upload_mesh(make_lathe([
        (0.32, 0.00),   # flared skirt hem
        (0.24, 0.22),   # hips
        (0.14, 0.42),   # pinched waist
        (0.22, 0.58),   # curvey bust
        (0.16, 0.70),   # shoulders
        (0.08, 0.74),   # neck
    ], segs=10, color=(0.98, 0.64, 0.82), rx_scale=1.12, rz_scale=0.88))

    # Dark shadowy waist belt + diagonal chest sword strap
    dark_belt = upload_mesh(make_lathe([
        (0.155, 0.39), (0.155, 0.46)
    ], segs=10, color=(0.12, 0.09, 0.14), rx_scale=1.14, rz_scale=0.90))
    gold_buckle = upload_mesh(make_box(0.10, 0.08, 0.06, (0.95, 0.82, 0.45)))
    chest_strap = upload_mesh(make_box(0.08, 0.44, 0.34, (0.10, 0.08, 0.12)))

    # Head, bangs, eyes, and pointed pastel-pink Link cap
    skin_head = upload_mesh(make_octa_puff(0.20, (0.98, 0.84, 0.78)))
    hair_back = upload_mesh(make_box(0.32, 0.28, 0.14, (0.20, 0.13, 0.16)))
    # Rounded granny-square crochet bucket hat (flared brim + rounded dome, NOT pointy!)
    link_cap = upload_mesh(make_lathe([
        (0.32, -0.03), (0.24, 0.03), (0.23, 0.16), (0.18, 0.25), (0.01, 0.29)
    ], segs=10, color=(1.0, 0.96, 0.98), uv_u_repeat=4.0))

    # Limbs (pastel skin thighs, dark gauntlets & dark boots)
    arm_mesh = upload_mesh(make_lathe([(0.065, 0.0), (0.055, -0.32)], segs=7, color=(0.98, 0.64, 0.82)))
    gauntlet_mesh = upload_mesh(make_lathe([(0.072, -0.18), (0.062, -0.36)], segs=7, color=(0.14, 0.10, 0.16)))
    leg_mesh = upload_mesh(make_lathe([(0.08, 0.0), (0.065, -0.26)], segs=7, color=(0.96, 0.82, 0.76)))
    boot_mesh = upload_mesh(make_lathe([(0.095, -0.24), (0.085, -0.52)], segs=7, color=(0.13, 0.10, 0.15)))

    # Link Shield & Sword on back (matching screenshot!)
    shield_body = upload_mesh(make_box(0.44, 0.52, 0.07, (1.0, 0.96, 0.98)))
    hat_cherry = upload_mesh(make_octa_puff(0.055, (0.94, 0.22, 0.42)))
    hat_stem = upload_mesh(make_box(0.02, 0.10, 0.02, (0.42, 0.78, 0.46)))
    shield_emblem = upload_mesh(make_box(0.22, 0.22, 0.09, (0.92, 0.42, 0.65)))
    scabbard_mesh = upload_mesh(make_box(0.08, 0.68, 0.06, (0.15, 0.12, 0.20)))
    sword_hilt = upload_mesh(make_box(0.18, 0.12, 0.07, (0.85, 0.75, 0.45)))

    # Sculpted Shorter All-Black Black Knight Greatsword!
    gs_blade = upload_mesh(make_black_knight_greatsword())
    gs_guard = upload_mesh(make_box(0.40, 0.08, 0.10, (0.14, 0.12, 0.13)))
    gs_grip = upload_mesh(make_box(0.06, 0.36, 0.06, (0.10, 0.08, 0.10)))
    gs_pommel = upload_mesh(make_octa_puff(0.065, (0.13, 0.11, 0.14)))
    smoke_puff = upload_mesh(make_octa_puff(0.085, (0.36, 0.26, 0.38)))
    blood_puff = upload_mesh(make_octa_puff(0.080, (0.68, 0.07, 0.16)))
    roll_dust = upload_mesh(make_octa_puff(0.16, (0.88, 0.74, 0.86)))
    soul_orb_p = upload_mesh(make_octa_puff(0.11, (0.82, 0.58, 0.98)))
    soul_orb_b = upload_mesh(make_octa_puff(0.09, (0.62, 0.84, 1.00)))

    # Navi Fairy
    navi_core = upload_mesh(make_octa_puff(0.09, (0.98, 0.55, 0.82)))
    navi_wing = upload_mesh(make_box(0.18, 0.09, 0.02, (0.80, 0.92, 1.0)))

    # --- Build Spooky Pastel-Purple Unicorn Enemy (with Rainbow Hair & Blue Bottom!) ---
    # 5-sided (pentagon 3D) cylindrical dome with rounded top & pastel-blue bottom!
    uni_upper_body = upload_mesh(make_lathe([
        (0.46, 0.00), (0.45, 0.16), (0.37, 0.30), (0.20, 0.39), (0.01, 0.42)
    ], segs=5, color=(0.74, 0.56, 0.90), rx_scale=1.0, rz_scale=1.05))
    uni_blue_bottom = upload_mesh(make_lathe([
        (0.01, -0.28), (0.28, -0.24), (0.43, -0.12), (0.46, 0.00)
    ], segs=5, color=(0.58, 0.80, 0.98), rx_scale=1.0, rz_scale=1.05))
    uni_neck = upload_mesh(make_lathe([
        (0.20, 0.0), (0.16, 0.44)
    ], segs=5, color=(0.74, 0.56, 0.90)))
    uni_head = upload_mesh(make_lathe([
        (0.01, -0.18), (0.22, -0.08), (0.22, 0.10), (0.14, 0.20), (0.01, 0.24)
    ], segs=5, color=(0.78, 0.60, 0.94), rx_scale=0.95, rz_scale=1.15))
    uni_horn = upload_mesh(make_lathe([(0.06, 0.0), (0.01, 0.42)], segs=6, color=(0.95, 0.90, 1.0)))
    uni_leg_blue = upload_mesh(make_box(0.14, 0.46, 0.14, (0.56, 0.78, 0.96)))   # pastel blue legs
    uni_eye_spooky = upload_mesh(make_box(0.06, 0.08, 0.04, (1.0, 0.22, 0.45)))  # spooky glowing crimson-pink eyes!
    rainbow_cols = [
        (0.98, 0.58, 0.66),  # pastel red
        (0.98, 0.76, 0.54),  # pastel orange
        (0.98, 0.94, 0.60),  # pastel yellow
        (0.62, 0.94, 0.78),  # pastel mint
        (0.62, 0.80, 0.98),  # pastel blue
        (0.80, 0.64, 0.98),  # pastel violet
    ]
    mane_puffs = [upload_mesh(make_octa_puff(0.12, c)) for c in rainbow_cols]

    # Blob shadow & Z-target lock-on triangle
    shadow_mesh = upload_mesh(make_lathe([(0.36, 0.0), (0.01, 0.0)], segs=12, color=(0.05, 0.03, 0.07)))
    z_target_tri = upload_mesh(make_lathe([(0.24, 0.18), (0.01, -0.18)], segs=3, color=(1.0, 0.85, 0.30)))

    def draw(vao, model_mat, tex=None, emissive=0.0, is_trail=0):
        mvp = proj @ view @ model_mat
        prog["u_mvp"].write(mvp.T.tobytes())
        prog["u_model"].write(model_mat.T.tobytes())
        prog["u_emissive"].value = emissive
        prog["u_is_trail"].value = is_trail
        if tex is not None:
            tex.use(0)
            prog["u_tex"].value = 0
            prog["u_use_tex"].value = 1
        else:
            prog["u_use_tex"].value = 0
        vao.render()

    ffmpeg_log = open("/tmp/ffmpeg_stage17l.log", "wb")
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-i", WAV_PATH,
        "-vf", "vflip",  # OpenGL framebuffer origin is bottom-left!
        "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", OUT_MP4,
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=ffmpeg_log)

    num_frames = int(FPS * DURATION)
    proj = mat4_perspective(52.0, W / H, 0.15, 75.0)
    torch_positions = [
        (-2.0, 2.2, -3.5), (2.0, 2.2, -3.5),
        (-2.0, 2.2, -8.0), (2.0, 2.2, -8.0),
        (-2.0, 2.2, -12.5), (2.0, 2.2, -12.5),
    ]

    trail_history = []  # [(base3, tip3, age), ...]
    blood_puffs = []
    blood_rng = np.random.default_rng(777)
    cam_eye_s = np.array([0.0, 2.0, 1.2], dtype=np.float32)
    cam_tgt_s = np.array([0.0, 1.15, -6.5], dtype=np.float32)
    print(f"Rendering {num_frames} frames (Stage 17L: Full Moveset (Vert/Horiz Slash, Roll, Roll-to-Slash, Jump Dodges L/R/Back) + Pink/Black Sword Trail)...", flush=True)

    for i in range(num_frames):
        t = i / FPS

        # Phase 1 (0..2.3s): Pink fairy bobs gently down the hallway alone!
        # Phase 2 (2.3..4.3s): Mr. Teehee ragdoll rockets out of the sky, slams & bounces twice!
        # Phase 3 (4.3..5.3s): Stands up!
        # Phase 4 (5.3..12.2s): Walks out of the hallway into the foggy courtyard!
        rag_pitch = 0.0
        rag_roll = 0.0
        rag_flail = 0.0
        show_player = True

        sword_swing_ang = 0.0
        sword_yaw_ang = 0.0
        sword_roll_ang = 0.0
        torso_lean = 0.0
        torso_twist = 0.0
        leg_l_ang = 0.0
        leg_r_ang = 0.0
        foot_lunge = False
        sword_in_hand = False
        sword_on_back = True
        show_slash = False

        if t < 4.6:
            # Phase 1: Fairy bobs down the hallway & smoothly slows down to a stop at z=-15.2!
            show_player = False
            u_f = t / 4.6
            u_ease = 1.0 - (1.0 - u_f) ** 2.2
            px, py, pz = 0.0, 0.52, -2.0 - u_ease * 13.2
            walk_phase = 0.0
            yaw = np.pi
            navi_pos = (0.35 + np.sin(t * 2.4) * 0.35, 1.45 + np.sin(t * 4.2) * 0.18, pz)
            des_eye = np.array([0.0, 2.0, pz + 3.2], dtype=np.float32)
            des_tgt = np.array([0.0, 1.15, pz - 4.5], dtype=np.float32)
        elif t < 6.6:
            # Phase 2: Fairy hovers STILL at z=-15.2, camera stays STILL while Mr. Teehee rockets down & bounces!
            u = (t - 4.6) / 2.0
            pz = -15.2
            px = np.sin(u * 4.0) * 0.22
            yaw = np.pi
            walk_phase = 0.0
            if u < 0.40:
                v_u = u / 0.40
                py = 6.4 * (1.0 - v_u * v_u) + 0.28
                rag_pitch = 1.4 + u * 16.0
                rag_roll = u * 11.0
            elif u < 0.72:
                b1 = (u - 0.40) / 0.32
                py = 0.28 + 4.0 * b1 * (1.0 - b1) * 1.15
                rag_pitch = 1.4 + u * 14.0
                rag_roll = u * 9.0
            else:
                b2 = (u - 0.72) / 0.28
                py = 0.28 + 4.0 * b2 * (1.0 - b2) * 0.42
                rag_pitch = 1.57 * (1.0 - b2) + 1.2 * b2
                rag_roll = 0.35 * (1.0 - b2)
            rag_flail = np.sin(t * 26.0) * 1.35
            navi_pos = (0.55 + np.sin(t * 3.0) * 0.12, 1.55 + np.sin(t * 4.2) * 0.14, -15.2)
            des_eye = np.array([0.0, 2.25, -11.2], dtype=np.float32)
            des_tgt = np.array([0.0, 1.10, -16.8], dtype=np.float32)
        elif t < 7.6:
            # Phase 3: Stands up in place!
            su = (t - 6.6) / 1.0
            s_smooth = su * su * (3.0 - 2.0 * su)
            px, pz = 0.0, -15.2
            py = 0.28 + (0.52 - 0.28) * s_smooth
            rag_pitch = 1.2 * (1.0 - s_smooth)
            rag_roll = 0.2 * (1.0 - s_smooth)
            walk_phase = 0.0
            yaw = np.pi
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.55 + np.sin(t * 4.5) * 0.14, pz + 0.15)
            des_eye = np.array([0.0, 2.25, -11.2], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 8.8:
            # Phase 3b: Sword Draw Animation! Reaches over shoulder & pulls greatsword off her back!
            du = (t - 7.6) / 1.2
            px, py, pz = 0.0, 0.52, -15.2
            walk_phase = 0.0
            yaw = np.pi - 0.25 * du
            if du < 0.45:
                # Reach back for hilt
                sword_on_back = True
                sword_in_hand = False
                rag_flail = -1.8 * (du / 0.45)  # right arm reaches back
            else:
                # Pull huge greatsword overhead & down into combat stance!
                pu = (du - 0.45) / 0.55
                sword_on_back = False
                sword_in_hand = True
                sword_swing_ang = -1.85 * (1.0 - pu)
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.55 + np.sin(t * 4.5) * 0.14, pz + 0.15)
            des_eye = np.array([px - 0.8, 2.25, pz + 4.0], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 10.4:
            # Phase 4: Walks briskly into courtyard toward unicorn
            cu = (t - 8.8) / 1.6
            px = -0.6 * cu
            pz = -15.2 + (-19.2 - (-15.2)) * cu
            py = 0.52
            walk_phase = (t - 8.8) * 7.5
            yaw = np.arctan2(2.2 - px, -23.0 - pz)
            sword_in_hand = True
            sword_on_back = False
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.55 + np.sin(t * 4.5) * 0.14, pz + 0.15)
            cam_ang = 0.25 + cu * 0.35
            des_eye = np.array([px - np.sin(cam_ang) * 4.2, 2.35, pz + np.cos(cam_ang) * 4.2], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 11.25:
            # Move 1: VERTICAL SLASH (faster explosive OoT chop + forward foot lunge & heel lift!)
            nu = (t - 10.40) / 0.85
            yaw = np.arctan2(2.2 - (-0.6), -23.0 - (-19.2))
            dir_x, dir_z = np.sin(yaw), np.cos(yaw)
            walk_phase = 0.0
            sword_in_hand = True
            sword_on_back = False
            foot_lunge = True
            if nu < 0.18:
                cu_n = nu / 0.18
                lunge_dist = -0.10 * cu_n
                sword_swing_ang = -1.65 * cu_n
                torso_lean = -0.15 * cu_n
                leg_l_ang = 0.18 * cu_n
                leg_r_ang = -0.18 * cu_n
            elif nu < 0.36:
                # Faster 0.15s snap for real oomph!
                sw_u = (nu - 0.18) / 0.18
                lunge_dist = -0.10 + (1.0 - (1.0 - sw_u) ** 2.4) * 0.65
                sword_swing_ang = -1.65 + (sw_u ** 2.8) * 3.45
                torso_lean = -0.15 + sw_u * 0.55
                leg_l_ang = 0.18 + sw_u * 0.62
                leg_r_ang = -0.18 - sw_u * 0.68
                show_slash = True
            else:
                rec_u = (nu - 0.36) / 0.64
                lunge_dist = 0.55 - rec_u * 0.25
                sword_swing_ang = 1.80 * (1.0 - rec_u)
                torso_lean = 0.40 * (1.0 - rec_u)
                leg_l_ang = 0.80 * (1.0 - rec_u)
                leg_r_ang = -0.86 * (1.0 - rec_u)
            px = -0.6 + dir_x * lunge_dist
            pz = -19.2 + dir_z * lunge_dist
            py = 0.52 - abs(leg_l_ang) * 0.10
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.55 + np.sin(t * 4.5) * 0.14, pz + 0.15)
            des_eye = np.array([px - np.sin(0.60) * 4.2, 2.35, pz + np.cos(0.60) * 4.2], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 11.80:
            # Move 2: JUMP DODGE LEFT (crisp OoT side-hop left!)
            ju = (t - 11.25) / 0.55
            yaw0 = np.arctan2(2.2 - (-0.6), -23.0 - (-19.2))
            dir_x, dir_z = np.sin(yaw0), np.cos(yaw0)
            p0_x, p0_z = -0.6 + dir_x * 0.30, -19.2 + dir_z * 0.30
            left_x, left_z = -dir_z, dir_x
            hop_ease = 1.0 - (1.0 - ju) ** 2.0
            px = p0_x + left_x * 1.55 * hop_ease
            pz = p0_z + left_z * 1.55 * hop_ease
            py = 0.52 + np.sin(ju * np.pi) * 0.62
            walk_phase = 0.0
            yaw = np.arctan2(2.2 - px, -23.0 - pz)
            sword_in_hand = True
            sword_on_back = False
            rag_roll = np.sin(ju * np.pi) * 0.32
            foot_lunge = True
            leg_l_ang = np.sin(ju * np.pi) * 0.55
            leg_r_ang = np.sin(ju * np.pi) * 0.45
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.60, pz + 0.15)
            des_eye = np.array([px - np.sin(0.55) * 4.3, 2.35, pz + np.cos(0.55) * 4.3], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 12.60:
            # Move 3: HORIZONTAL SLASH (standalone fast sweeping cleave + step-in footwork!)
            hu = (t - 11.80) / 0.80
            yaw0 = np.arctan2(2.2 - (-0.6), -23.0 - (-19.2))
            dir_x0, dir_z0 = np.sin(yaw0), np.cos(yaw0)
            p1_x = -0.6 + dir_x0 * 0.30 + (-dir_z0) * 1.55
            p1_z = -19.2 + dir_z0 * 0.30 + (dir_x0) * 1.55
            yaw = np.arctan2(2.2 - p1_x, -23.0 - p1_z)
            dir_x, dir_z = np.sin(yaw), np.cos(yaw)
            walk_phase = 0.0
            sword_in_hand = True
            sword_on_back = False
            sword_roll_ang = 1.45
            foot_lunge = True
            if hu < 0.18:
                cu_h = hu / 0.18
                step_d = 0.08 * cu_h
                sword_yaw_ang = -1.75 * cu_h
                sword_swing_ang = 0.55
                torso_twist = -0.48 * cu_h
                torso_lean = 0.22
                leg_l_ang = 0.42
                leg_r_ang = -0.35
            elif hu < 0.36:
                # Faster 0.14s horizontal snap!
                sw_u = (hu - 0.18) / 0.18
                step_d = 0.08 + sw_u * 0.44
                sword_yaw_ang = -1.75 + (sw_u ** 2.8) * 3.55
                sword_swing_ang = 0.55
                torso_twist = -0.48 + sw_u * 1.18
                torso_lean = 0.28
                leg_l_ang = 0.42 + sw_u * 0.30
                leg_r_ang = -0.35 - sw_u * 0.38
                show_slash = True
            else:
                rec_u = (hu - 0.36) / 0.64
                step_d = 0.52 * (1.0 - rec_u * 0.25)
                sword_yaw_ang = 1.80 * (1.0 - rec_u * 0.6)
                sword_swing_ang = 0.55 * (1.0 - rec_u * 0.6)
                torso_twist = 0.70 * (1.0 - rec_u)
                torso_lean = 0.28 * (1.0 - rec_u)
                leg_l_ang = 0.72 * (1.0 - rec_u)
                leg_r_ang = -0.73 * (1.0 - rec_u)
            px = p1_x + dir_x * step_d
            pz = p1_z + dir_z * step_d
            py = 0.52 - abs(leg_l_ang) * 0.08
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.55 + np.sin(t * 4.5) * 0.14, pz + 0.15)
            des_eye = np.array([px - np.sin(0.65) * 4.3, 2.35, pz + np.cos(0.65) * 4.3], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 13.15:
            # Move 4: JUMP DODGE RIGHT (crisp OoT side-hop right!)
            ju = (t - 12.60) / 0.55
            yaw0 = np.arctan2(2.2 - (-0.6), -23.0 - (-19.2))
            dir_x0, dir_z0 = np.sin(yaw0), np.cos(yaw0)
            p1_x = -0.6 + dir_x0 * 0.30 + (-dir_z0) * 1.55
            p1_z = -19.2 + dir_z0 * 0.30 + (dir_x0) * 1.55
            yaw1 = np.arctan2(2.2 - p1_x, -23.0 - p1_z)
            p2_x = p1_x + np.sin(yaw1) * 0.39
            p2_z = p1_z + np.cos(yaw1) * 0.39
            right_x, right_z = np.cos(yaw1), -np.sin(yaw1)
            hop_ease = 1.0 - (1.0 - ju) ** 2.0
            px = p2_x + right_x * 1.85 * hop_ease
            pz = p2_z + right_z * 1.85 * hop_ease
            py = 0.52 + np.sin(ju * np.pi) * 0.62
            walk_phase = 0.0
            yaw = np.arctan2(2.2 - px, -23.0 - pz)
            sword_in_hand = True
            sword_on_back = False
            rag_roll = -np.sin(ju * np.pi) * 0.32
            foot_lunge = True
            leg_l_ang = np.sin(ju * np.pi) * 0.45
            leg_r_ang = np.sin(ju * np.pi) * 0.55
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.60, pz + 0.15)
            des_eye = np.array([px - np.sin(0.75) * 4.3, 2.35, pz + np.cos(0.75) * 4.3], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 13.80:
            # Move 5: JUMP DODGE BACK (OoT Backflip!)
            bu = (t - 13.15) / 0.65
            yaw0 = np.arctan2(2.2 - (-0.6), -23.0 - (-19.2))
            dir_x0, dir_z0 = np.sin(yaw0), np.cos(yaw0)
            p1_x = -0.6 + dir_x0 * 0.30 + (-dir_z0) * 1.55
            p1_z = -19.2 + dir_z0 * 0.30 + (dir_x0) * 1.55
            yaw1 = np.arctan2(2.2 - p1_x, -23.0 - p1_z)
            p2_x = p1_x + np.sin(yaw1) * 0.39
            p2_z = p1_z + np.cos(yaw1) * 0.39
            p3_x = p2_x + np.cos(yaw1) * 1.85
            p3_z = p2_z - np.sin(yaw1) * 1.85
            yaw3 = np.arctan2(2.2 - p3_x, -23.0 - p3_z)
            b_ease = 1.0 - (1.0 - bu) ** 1.8
            px = p3_x - np.sin(yaw3) * 1.90 * b_ease
            pz = p3_z - np.cos(yaw3) * 1.90 * b_ease
            py = 0.52 + np.sin(bu * np.pi) * 0.78
            rag_pitch = -bu * 2.0 * np.pi  # full crisp backflip!
            rag_flail = 0.65
            walk_phase = 0.0
            yaw = yaw3
            sword_in_hand = True
            sword_on_back = False
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.65, pz + 0.15)
            des_eye = np.array([px - np.sin(0.75) * 4.4, 2.35, pz + np.cos(0.75) * 4.4], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 14.55:
            # Move 6: Standalone ROLL (fast Dark Souls forward roll + brief combat recovery!)
            yaw0 = np.arctan2(2.2 - (-0.6), -23.0 - (-19.2))
            dir_x0, dir_z0 = np.sin(yaw0), np.cos(yaw0)
            p1_x = -0.6 + dir_x0 * 0.30 + (-dir_z0) * 1.55
            p1_z = -19.2 + dir_z0 * 0.30 + (dir_x0) * 1.55
            yaw1 = np.arctan2(2.2 - p1_x, -23.0 - p1_z)
            p2_x = p1_x + np.sin(yaw1) * 0.39
            p2_z = p1_z + np.cos(yaw1) * 0.39
            p3_x = p2_x + np.cos(yaw1) * 1.85
            p3_z = p2_z - np.sin(yaw1) * 1.85
            yaw3 = np.arctan2(2.2 - p3_x, -23.0 - p3_z)
            p4_x = p3_x - np.sin(yaw3) * 1.90
            p4_z = p3_z - np.cos(yaw3) * 1.90
            p5_x, p5_z = -0.45, -20.0
            if t < 14.35:
                ru = (t - 13.80) / 0.55
                r_ease = 1.0 - (1.0 - ru) ** 2.2
                px = p4_x + (p5_x - p4_x) * r_ease
                pz = p4_z + (p5_z - p4_z) * r_ease
                py = 0.42 + np.sin(ru * np.pi) * 0.35
                rag_pitch = ru * 2.0 * np.pi
                rag_flail = 0.95
            else:
                px, pz, py = p5_x, p5_z, 0.52
            walk_phase = 0.0
            yaw = np.arctan2(2.2 - px, -23.0 - pz)
            sword_in_hand = True
            sword_on_back = False
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.60, pz + 0.15)
            des_eye = np.array([px - np.sin(0.80) * 4.3, 2.35, pz + np.cos(0.80) * 4.3], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 15.10:
            # Move 7a: ROLL-TO-SLASH (explosive gap-closing forward roll!)
            ru = (t - 14.55) / 0.55
            r_ease = 1.0 - (1.0 - ru) ** 2.3
            px = -0.45 + (0.85 - (-0.45)) * r_ease
            pz = -20.0 + (-21.4 - (-20.0)) * r_ease
            py = 0.42 + np.sin(ru * np.pi) * 0.35
            rag_pitch = ru * 2.0 * np.pi
            rag_flail = 0.95
            walk_phase = 0.0
            yaw = np.arctan2(2.2 - px, -23.0 - pz)
            sword_in_hand = True
            sword_on_back = False
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.65, pz + 0.15)
            des_eye = np.array([px - np.sin(0.88) * 4.2, 2.35, pz + np.cos(0.88) * 4.2], dtype=np.float32)
            des_tgt = np.array([px, 1.15, pz], dtype=np.float32)
        elif t < 15.95:
            # Move 7b: ROLL-TO-SLASH (explosive horizontal cleave + pivot footwork!)
            hu = (t - 15.10) / 0.85
            yaw = np.arctan2(2.2 - 0.85, -23.0 - (-21.4))
            dir_x, dir_z = np.sin(yaw), np.cos(yaw)
            walk_phase = 0.0
            sword_in_hand = True
            sword_on_back = False
            sword_roll_ang = 1.45
            foot_lunge = True
            if hu < 0.14:
                cu_h = hu / 0.14
                step_d = 0.08 * cu_h
                sword_yaw_ang = -1.75 * cu_h
                sword_swing_ang = 0.55
                torso_twist = -0.48 * cu_h
                torso_lean = 0.22
                leg_l_ang = 0.42
                leg_r_ang = -0.35
            elif hu < 0.32:
                # Ultra-snappy 0.15s finishing cleave!
                sw_u = (hu - 0.14) / 0.18
                step_d = 0.08 + sw_u * 0.44
                sword_yaw_ang = -1.75 + (sw_u ** 2.8) * 3.55
                sword_swing_ang = 0.55
                torso_twist = -0.48 + sw_u * 1.18
                torso_lean = 0.28
                leg_l_ang = 0.42 + sw_u * 0.30
                leg_r_ang = -0.35 - sw_u * 0.38
                show_slash = True
            else:
                rec_u = (hu - 0.32) / 0.68
                step_d = 0.52 * (1.0 - rec_u * 0.3)
                sword_yaw_ang = 1.80 * (1.0 - rec_u * 0.5)
                sword_swing_ang = 0.55 * (1.0 - rec_u * 0.5)
                torso_twist = 0.70 * (1.0 - rec_u)
                torso_lean = 0.28 * (1.0 - rec_u)
                leg_l_ang = 0.72 * (1.0 - rec_u)
                leg_r_ang = -0.73 * (1.0 - rec_u)
            px = 0.85 + dir_x * step_d
            pz = -21.4 + dir_z * step_d
            py = 0.45 + np.clip(hu * 2.5, 0.0, 1.0) * 0.07
            navi_pos = (px + 0.62 + np.sin(t * 3.1) * 0.12, 1.55 + np.sin(t * 4.5) * 0.14, pz + 0.15)
            des_eye = np.array([px - np.sin(0.95) * 4.3, 2.35, pz + np.cos(0.95) * 4.3], dtype=np.float32)
            des_tgt = np.array([px + 0.35, 1.15, pz - 0.4], dtype=np.float32)
        else:
            # Phase 8: Victory stance as unicorn dissolves into soul orbs!
            px, pz, py = 0.85 + np.sin(np.arctan2(2.2 - 0.85, -23.0 - (-21.4))) * 0.36, -21.4 + np.cos(np.arctan2(2.2 - 0.85, -23.0 - (-21.4))) * 0.36, 0.52
            walk_phase = 0.0
            yaw = np.arctan2(2.2 - px, -23.0 - pz)
            sword_in_hand = True
            sword_on_back = False
            sword_swing_ang = 0.25
            navi_pos = (px + 0.55 + np.sin(t * 3.1) * 0.25, 1.70 + np.sin(t * 4.5) * 0.18, pz + 0.2)
            des_eye = np.array([px - np.sin(1.05) * 4.3, 2.35, pz + np.cos(1.05) * 4.3], dtype=np.float32)
            des_tgt = np.array([px + 0.45, 1.15, pz - 0.5], dtype=np.float32)

        # Smooth camera interpolation (never snaps or moves backward!)
        if i == 0:
            cam_eye_s[:] = des_eye
            cam_tgt_s[:] = des_tgt
        else:
            cam_eye_s += (des_eye - cam_eye_s) * 0.10
            cam_tgt_s += (des_tgt - cam_tgt_s) * 0.12
        eye = tuple(cam_eye_s)
        target = tuple(cam_tgt_s)
        view = mat4_look_at(eye, target)

        fog_col = (0.14, 0.09, 0.18) if pz > -14.0 else (0.24, 0.17, 0.28)
        fbo.clear(fog_col[0], fog_col[1], fog_col[2], 1.0)
        prog["u_cam_pos"].write(np.array(eye, dtype=np.float32).tobytes())
        prog["u_fog_col"].write(np.array(fog_col, dtype=np.float32).tobytes())
        prog["u_fog_density"].value = 0.055 if pz > -14.0 else 0.042
        lights = list(torch_positions) + [navi_pos]
        light_cols = []
        for idx_l in range(6):
            flick = 0.85 + 0.25 * np.sin(t * 17.0 + idx_l * 2.3)
            light_cols.append((1.45 * flick, 0.72 * flick, 0.55 * flick))
        light_cols.append((1.10, 0.48, 0.82))  # Pink fairy glow
        prog["u_lights"].write(np.array(lights, dtype=np.float32).tobytes())
        prog["u_light_cols"].write(np.array(light_cols, dtype=np.float32).tobytes())

        # 1. Hallway & Courtyard
        draw(hall_floor, mat4_translate(0, -0.1, -6.0), tex_brick)
        draw(hall_ceil, mat4_translate(0, 3.7, -6.0), tex_brick)
        draw(hall_wall_l, mat4_translate(-2.35, 1.8, -6.0), tex_brick)
        draw(hall_wall_r, mat4_translate(2.35, 1.8, -6.0), tex_brick)
        draw(arch_top, mat4_translate(0, 3.25, -14.0), tex_brick)

        draw(court_floor, mat4_translate(0, -0.1, -27.0), tex_stone)
        for px_pil, pz_pil in [(-5.5, -18.5), (5.5, -18.5), (-6.5, -27.0), (6.5, -27.0)]:
            draw(pillar_mesh, mat4_translate(px_pil, 2.5, pz_pil), tex_brick)

        # Torches
        for idx_t, (tx, ty, tz) in enumerate(torch_positions):
            sign = 1.0 if tx < 0 else -1.0
            draw(sconce_mesh, mat4_translate(tx + sign * 0.1, ty - 0.2, tz))
            sc = 0.85 + 0.25 * np.sin(t * 19.0 + idx_t * 1.7)
            draw(flame_mesh, mat4_translate(tx + sign * 0.1, ty + 0.12, tz) @ mat4_scale(sc, sc * 1.3, sc), emissive=0.95)

        # Pink Puffy Tree in Courtyard
        tree_x, tree_z = -3.8, -22.5
        draw(trunk_mesh, mat4_translate(tree_x, 0.0, tree_z))
        for ox, oy, oz, is_b in [
            (0.0, 3.8, 0.0, False), (-0.9, 3.3, 0.4, True), (0.9, 3.4, -0.3, True),
            (0.2, 3.3, 0.9, False), (-0.3, 3.4, -0.9, True), (0.0, 4.4, 0.1, True),
        ]:
            draw(leaf_puff_b if is_b else leaf_puff_a, mat4_translate(tree_x + ox, oy, tree_z + oz))

        # 2. Spooky Pastel-Purple Unicorn (Jumps, Lunges, Gets Slashed, & Dissolves into Soul Orbs!)
        uni_x, uni_z = 2.2, -23.0
        uni_alive = t < 17.20
        uni_death_roll = 0.0
        uni_emissive = 0.0
        if t < 11.25:
            jump_u = abs(np.sin(t * 3.8))
            uni_y = 0.46 + (jump_u ** 1.3) * 1.15
        elif t < 11.80:
            # Lunges toward Teehee (she jump-dodges LEFT!)
            lu = (t - 11.25) / 0.55
            uni_x = 2.2 - np.sin(lu * np.pi) * 1.3
            uni_z = -23.0 + np.sin(lu * np.pi) * 1.3
            uni_y = 0.50 + np.sin(lu * np.pi) * 0.85
        elif t < 12.60:
            # Recovers & takes horizontal slash!
            uni_y = 0.46 + abs(np.sin(t * 4.5)) * 0.45
        elif t < 13.80:
            # Aggressive charge (Teehee jump-dodges RIGHT then BACKFLIPS!)
            lu = (t - 12.60) / 1.20
            uni_x = 2.2 - np.sin(lu * np.pi) * 1.6
            uni_z = -23.0 + np.sin(lu * np.pi) * 1.6
            uni_y = 0.50 + np.sin(lu * np.pi) * 0.95
        elif t < 15.30:
            # Final standoff before Roll-to-Slash finishing blow!
            uni_y = 0.46 + abs(np.sin(t * 3.8)) * 0.55
        elif t < 17.20:
            # Cleaved by the Roll-to-Slash! Topples over & flashes!
            du = (t - 15.30) / 1.9
            uni_y = max(0.28, 0.46 - du * 0.20)
            uni_death_roll = min(1.57, du * 2.4)
            uni_emissive = 0.85 if int(t * 24) % 2 == 0 else 0.25

        if uni_alive:
            draw(shadow_mesh, mat4_translate(uni_x, 0.02, uni_z) @ mat4_scale(1.6, 1.0, 2.0))
            u_root = (
                mat4_translate(uni_x, uni_y, uni_z)
                @ mat4_rot_y(-0.55)
                @ mat4_rot_z(uni_death_roll)
                @ mat4_rot_x(np.cos(t * 3.8) * 0.12 if t < 12.35 else 0.0)
            )
            draw(uni_upper_body, u_root, emissive=uni_emissive)
            draw(uni_blue_bottom, u_root, emissive=uni_emissive)
            draw(uni_neck, u_root @ mat4_translate(0, 0.24, 0.30) @ mat4_rot_x(0.32), emissive=uni_emissive)
            draw(uni_head, u_root @ mat4_translate(0, 0.66, 0.48) @ mat4_rot_x(0.15), emissive=uni_emissive)
            draw(uni_horn, u_root @ mat4_translate(0, 0.84, 0.58) @ mat4_rot_x(0.45), emissive=0.45 + uni_emissive)
            draw(uni_eye_spooky, u_root @ mat4_translate(-0.13, 0.70, 0.70), emissive=0.95)
            draw(uni_eye_spooky, u_root @ mat4_translate(0.13, 0.70, 0.70), emissive=0.95)

            for m_idx, m_puff in enumerate(mane_puffs):
                draw(m_puff, u_root @ mat4_translate(0, 0.68 - m_idx * 0.09, 0.42 - m_idx * 0.07), emissive=uni_emissive)
                draw(m_puff, u_root @ mat4_translate(0, 0.18 - m_idx * 0.04, -0.58 - m_idx * 0.06), emissive=uni_emissive)

            leg_kick = np.sin(t * 7.6) * 0.35 if t < 12.35 else 0.4
            for lx, lz, lk in [(-0.20, 0.34, leg_kick), (0.20, 0.34, leg_kick), (-0.20, -0.34, -leg_kick), (0.20, -0.34, -leg_kick)]:
                draw(uni_leg_blue, u_root @ mat4_translate(lx, -0.28, lz) @ mat4_rot_x(lk), emissive=uni_emissive)

            if 10.0 < t < 15.35:
                zt_y = uni_y + 1.25 + np.sin(t * 6.0) * 0.08
                draw(z_target_tri, mat4_translate(uni_x, zt_y, uni_z) @ mat4_rot_y(t * 4.0), emissive=0.90)
        else:
            # Enemy felled! Floating pastel-purple & blue soul orbs drift upward!
            dt_d = t - 17.20
            for s_idx in range(14):
                ang_s = s_idx * 0.85 + dt_d * 2.2
                rad_s = 0.35 + dt_d * 0.55 + (s_idx % 3) * 0.25
                sy_orb = 0.4 + dt_d * (0.9 + (s_idx % 4) * 0.25)
                sc_orb = max(0.05, 1.0 - dt_d * 0.22)
                orb_m = soul_orb_p if (s_idx % 2 == 0) else soul_orb_b
                draw(orb_m, mat4_translate(uni_x + np.cos(ang_s) * rad_s, sy_orb, uni_z + np.sin(ang_s) * rad_s) @ mat4_scale(sc_orb, sc_orb, sc_orb), emissive=0.95)

        # 3. Curvey Pastel-Pink Link Mr. Teehee (with Ragdoll Rocket Entry!)
        bob = abs(np.sin(walk_phase)) * 0.06 if walk_phase > 0 else 0.0
        if show_player:
            draw(shadow_mesh, mat4_translate(px, 0.02, pz))
        p_root = (
            mat4_translate(px, py + bob, pz)
            @ mat4_rot_y(yaw + torso_twist)
            @ mat4_rot_x(rag_pitch + torso_lean)
            @ mat4_rot_z(rag_roll)
        )

        if show_player:
            draw(teehee_tunic, p_root)
            draw(dark_belt, p_root)
            draw(gold_buckle, p_root @ mat4_translate(0, 0.42, 0.15))
            draw(chest_strap, p_root @ mat4_translate(0, 0.54, 0) @ mat4_rot_z(0.55))

            # Head + Pointed Pink Link Cap
            h_root = p_root @ mat4_translate(0, 0.88, 0)
            draw(skin_head, h_root)
            draw(hair_back, h_root @ mat4_translate(0, 0.02, -0.14))
            draw(link_cap, h_root @ mat4_translate(0, 0.08, -0.01) @ mat4_rot_x(-0.10), tex_hat)
            # 3D cherries clearly protruding on the back of the rounded crochet hat!
            draw(hat_stem, h_root @ mat4_translate(-0.04, 0.24, -0.25) @ mat4_rot_z(0.28))
            draw(hat_stem, h_root @ mat4_translate(0.04, 0.24, -0.25) @ mat4_rot_z(-0.28))
            draw(hat_cherry, h_root @ mat4_translate(-0.06, 0.18, -0.26), emissive=0.20)
            draw(hat_cherry, h_root @ mat4_translate(0.06, 0.18, -0.26), emissive=0.20)

            # Shield & Sword Scabbard on her back (facing camera!)
            draw(scabbard_mesh, p_root @ mat4_translate(0.05, 0.55, -0.19) @ mat4_rot_z(-0.55))
            draw(sword_hilt, p_root @ mat4_translate(-0.14, 0.86, -0.19) @ mat4_rot_z(-0.55))
            if sword_on_back:
                bs_mat = p_root @ mat4_translate(0.16, 0.90, -0.22) @ mat4_rot_z(np.pi - 0.52)
                draw(gs_pommel, bs_mat @ mat4_translate(0, -0.18, 0))
                draw(gs_grip, bs_mat)
                draw(gs_guard, bs_mat @ mat4_translate(0, 0.19, 0))
                draw(gs_blade, bs_mat @ mat4_translate(0, 0.22, 0))
            draw(shield_body, p_root @ mat4_translate(-0.04, 0.46, -0.24) @ mat4_rot_z(0.12), tex_shield)

        # Articulated Arms + Dark Gauntlets & Legs + Dark Boots
        swing = rag_flail if rag_flail != 0.0 else (np.sin(walk_phase) * 0.55 if walk_phase > 0 else 0.0)
        if show_player:
            if (13.80 <= t < 14.35) or (14.55 <= t < 15.10):
                # Roll dust puffs!
                draw(roll_dust, mat4_translate(px + np.sin(t * 15) * 0.3, 0.18, pz + np.cos(t * 15) * 0.3))
            for side, sw in [(-1, swing), (1, -swing)]:
                if side == 1 and sword_in_hand:
                    # Right arm wields the Huge Black & Pastel-Pink Greatsword!
                    a_mat = p_root @ mat4_translate(0.24, 0.64, 0) @ mat4_rot_y(sword_yaw_ang) @ mat4_rot_x(-0.85 + sword_swing_ang) @ mat4_rot_z(-0.25 + sword_roll_ang)
                    draw(arm_mesh, a_mat)
                    draw(gauntlet_mesh, a_mat)
                    sw_mat = a_mat @ mat4_translate(0.0, -0.34, 0.14) @ mat4_rot_x(1.35)
                    draw(gs_pommel, sw_mat @ mat4_translate(0, -0.18, 0))
                    draw(gs_grip, sw_mat)
                    draw(gs_guard, sw_mat @ mat4_translate(0, 0.19, 0))
                    draw(gs_blade, sw_mat @ mat4_translate(0, 0.22, 0))
                else:
                    arm_x_rot = rag_flail if (side == 1 and 7.6 <= t < 8.2) else (sw * 0.7)
                    a_mat = p_root @ mat4_translate(side * 0.24, 0.64, 0) @ mat4_rot_x(arm_x_rot)
                    draw(arm_mesh, a_mat)
                    draw(gauntlet_mesh, a_mat)

                l_ang = (leg_l_ang if side == -1 else leg_r_ang) if foot_lunge else (-sw)
                l_mat = p_root @ mat4_translate(side * 0.11, 0.04, 0) @ mat4_rot_x(l_ang)
                draw(leg_mesh, l_mat)
                draw(boot_mesh, l_mat)
            if show_slash:
                sw_world = (
                    p_root
                    @ mat4_translate(0.24, 0.64, 0)
                    @ mat4_rot_y(sword_yaw_ang)
                    @ mat4_rot_x(-0.85 + sword_swing_ang)
                    @ mat4_rot_z(-0.25 + sword_roll_ang)
                    @ mat4_translate(0.0, -0.34, 0.14)
                    @ mat4_rot_x(1.35)
                )
                base_w = (sw_world @ np.array([0.0, 0.28, 0.0, 1.0], dtype=np.float32))[:3]
                tip_w = (sw_world @ np.array([0.0, 1.52, 0.0, 1.0], dtype=np.float32))[:3]
                trail_history.append([base_w, tip_w, 0.0])

        # Spawn slight puffs of dark-crimson blood when greatsword hits the unicorn!
        if 15.22 <= t <= 15.85 and i % 2 == 0:
            for _ in range(3):
                blood_puffs.append({
                    "pos": np.array([uni_x + float(blood_rng.uniform(-0.25, 0.25)), uni_y + 0.15 + float(blood_rng.uniform(-0.1, 0.25)), uni_z + float(blood_rng.uniform(-0.25, 0.25))], dtype=np.float32),
                    "vel": np.array([float(blood_rng.uniform(-1.3, 1.3)), float(blood_rng.uniform(0.6, 1.9)), float(blood_rng.uniform(-1.3, 1.3))], dtype=np.float32),
                    "age": 0.0,
                    "life": 0.48,
                })

        # Update & draw OoT-style translucent motion-blur action trail ribbon!
        dt_p = 1.0 / FPS
        trail_life = 0.22
        new_trail = []
        for tr in trail_history:
            tr[2] += dt_p
            if tr[2] < trail_life:
                new_trail.append(tr)
        trail_history = new_trail
        if len(trail_history) >= 2:
            t_verts = []
            for k_t in range(len(trail_history) - 1):
                b0, tp0, a0 = trail_history[k_t]
                b1, tp1, a1 = trail_history[k_t + 1]
                # Only connect contiguous swing frames (gap < 0.08s)
                if abs(a0 - a1) > 0.08:
                    continue
                u0 = max(0.0, 1.0 - a0 / trail_life)
                u1 = max(0.0, 1.0 - a1 / trail_life)
                for pt, uu, vv in (
                    (b0, u0, 0.0), (tp0, u0, 1.0), (tp1, u1, 1.0),
                    (b0, u0, 0.0), (tp1, u1, 1.0), (b1, u1, 0.0),
                    (b0, u0, 0.0), (tp1, u1, 1.0), (tp0, u0, 1.0),
                    (b0, u0, 0.0), (b1, u1, 0.0), (tp1, u1, 1.0),
                ):
                    t_verts.extend([pt[0], pt[1], pt[2], 0.0, 1.0, 0.0, uu, vv, 1.0, 1.0, 1.0])
            if t_verts:
                t_arr = np.array(t_verts, dtype=np.float32)
                t_vao = upload_mesh(t_arr)
                ctx.depth_mask = False
                draw(t_vao, mat4_identity(), is_trail=1)
                ctx.depth_mask = True
                t_vao.release()

        # Update & draw slight blood puffs
        new_blood = []
        for bl in blood_puffs:
            bl["age"] += dt_p
            if bl["age"] < bl["life"]:
                bl["vel"][1] -= 4.2 * dt_p
                bl["pos"] += bl["vel"] * dt_p
                sc = max(0.05, 1.0 - (bl["age"] / bl["life"]) * 0.85)
                draw(blood_puff, mat4_translate(bl["pos"][0], max(0.05, bl["pos"][1]), bl["pos"][2]) @ mat4_scale(sc, sc, sc))
                new_blood.append(bl)
        blood_puffs = new_blood

        # Navi Fairy
        n_mat = mat4_translate(navi_pos[0], navi_pos[1], navi_pos[2])
        draw(navi_core, n_mat, emissive=1.0)
        flap = np.sin(t * 28.0) * 0.5
        draw(navi_wing, n_mat @ mat4_translate(-0.10, 0.04, 0) @ mat4_rot_z(flap), emissive=0.7)
        draw(navi_wing, n_mat @ mat4_translate(0.10, 0.04, 0) @ mat4_rot_z(-flap), emissive=0.7)

        raw = fbo.read(components=3)
        proc.stdin.write(raw)

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        err = open("/tmp/ffmpeg_stage17l.log", "r").read()
        raise RuntimeError(f"FFmpeg failed:\n{err}")
    print(f"Done in {time.time() - t0:.1f}s! Saved {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
