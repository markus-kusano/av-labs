#!/usr/bin/env python3
"""
Stage 6: "Recursive Glitch Nightmare"
Stacks Stage 5 (Genetic Triangles + Gray-Scott Reaction-Diffusion + Curl-Noise Fluid)
with:
  1. Self-displacing RD gradients (f(f(uv)))
  2. Recursive Ping-Pong Composite Feedback (infinite-mirror visual dub delay)
  3. GLSL Macroblock Tearing, Scanline Slicing & RGB Bitcrushing
  4. NumPy Slit-Scan Temporal Ring-Buffer + Beat-Triggered Row Pixel Sorting
Synced to stage3_b_full_cut.wav (128 BPM).
"""
from collections import deque
import subprocess
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw
import moderngl

WAV_PATH = "/home/antigravity/labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/labs/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/labs/out/stage6_glitch_nightmare.mp4"

WIDTH, HEIGHT = 640, 360
FPS = 30
BPM = 128.0
NUM_TRIS = 130
EVO_STEPS = 1800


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
        smooth_norm(high_raw, 0.88, 0.34),
    )


def evolve_triangles(png_path: str, num_tris: int = NUM_TRIS, steps: int = EVO_STEPS):
    rng = np.random.default_rng(42)
    tw, th = 68, 78
    target_im = Image.open(png_path).convert("RGBA").resize((tw, th), Image.BILINEAR)
    bg = Image.new("RGBA", (tw, th), (8, 10, 22, 255))
    target_comp = Image.alpha_composite(bg, target_im).convert("RGB")
    target_arr = np.asarray(target_comp, dtype=np.float32)

    init_genome = rng.uniform(0.0, 1.0, size=(num_tris, 10)).astype(np.float32)
    init_genome[:, 9] = rng.uniform(0.18, 0.55, size=num_tris)

    def fast_render(g):
        canvas = Image.new("RGB", (tw, th), (8, 10, 22))
        draw = ImageDraw.Draw(canvas, "RGBA")
        for row in g:
            pts = [
                (row[0] * tw, row[1] * th),
                (row[2] * tw, row[3] * th),
                (row[4] * tw, row[5] * th),
            ]
            col = (
                int(np.clip(row[6], 0, 1) * 255),
                int(np.clip(row[7], 0, 1) * 255),
                int(np.clip(row[8], 0, 1) * 255),
                int(np.clip(row[9], 0.1, 0.7) * 255),
            )
            draw.polygon(pts, fill=col)
        return np.asarray(canvas, dtype=np.float32)

    best = init_genome.copy()
    best_err = np.mean((fast_render(best) - target_arr) ** 2)

    print(f"Evolving {num_tris} triangles over {steps} generations...")
    for s in range(steps):
        cand = best.copy()
        k = 1 if s > steps // 2 else 2
        for _ in range(k):
            idx = rng.integers(0, num_tris)
            gene = rng.integers(0, 10)
            if rng.random() < 0.2:
                cand[idx, gene] = rng.uniform(0.0, 1.0)
            else:
                cand[idx, gene] = np.clip(cand[idx, gene] + rng.normal(0.0, 0.16), 0.0, 1.0)
            cand[idx, 9] = np.clip(cand[idx, 9], 0.12, 0.72)
        err = np.mean((fast_render(cand) - target_arr) ** 2)
        if err < best_err:
            best = cand
            best_err = err

    print(f"Evolution complete (final MSE={best_err:.1f}).")
    return init_genome, best


# --- SHADER 1: Genetic Triangle Evolution ---
POLY_VERT = """
#version 330
in vec2 in_init_pos;
in vec2 in_evo_pos;
in vec4 in_init_col;
in vec4 in_evo_col;
in float in_id;

uniform float u_time;
uniform float u_low;
uniform float u_high;
uniform float u_aspect;
uniform float u_tex_aspect;

out vec4 v_col;

void main() {
    float evolveT = smoothstep(0.0, 3.2, u_time);
    float shardMelt = smoothstep(3.5, 13.0, u_time) * (0.25 + 0.55 * u_high);

    vec2 p = mix(in_init_pos, in_evo_pos, evolveT);
    vec4 c = mix(in_init_col, in_evo_col, evolveT);

    vec2 centered = (p - 0.5) * vec2(1.0, -1.0) * 1.18;
    float phase = in_id * 19.7 + u_time * (3.0 + 7.5 * u_high);
    centered += vec2(sin(phase), cos(phase * 1.37)) * (0.018 * u_low + shardMelt * 0.28);

    centered *= (1.0 + 0.22 * u_low);
    centered.x *= (u_tex_aspect / u_aspect);

    gl_Position = vec4(centered, 0.0, 1.0);
    v_col = c;
}
"""

POLY_FRAG = """
#version 330
in vec4 v_col;
out vec4 fragColor;
void main() {
    fragColor = v_col;
}
"""

# --- SHADER 2: Gray-Scott Reaction-Diffusion + Curl-Noise Fluid ---
RD_FRAG = """
#version 330
uniform sampler2D u_prev;
uniform sampler2D u_face;
uniform sampler2D u_poly;
uniform vec2 u_resolution;
uniform float u_time;
uniform float u_low;
uniform float u_high;
uniform float u_tex_aspect;
uniform int u_init;

out vec4 fragColor;

float streamFunc(vec2 p, float t) {
    return sin(p.x * 4.5 + t * 1.3) * cos(p.y * 4.5 - t * 1.0)
         + 0.5 * sin(p.x * 9.5 - t * 2.4 + sin(p.y * 6.5));
}

vec2 curlVel(vec2 uv, float t) {
    float eps = 0.004;
    float p0 = streamFunc(uv, t);
    float px = streamFunc(uv + vec2(eps, 0.0), t);
    float py = streamFunc(uv + vec2(0.0, eps), t);
    return vec2(py - p0, -(px - p0)) / eps;
}

void main() {
    vec2 uv = gl_FragCoord.xy / u_resolution;
    vec2 texel = 1.0 / u_resolution;
    float screenAspect = u_resolution.x / u_resolution.y;

    vec2 sc = (uv - 0.5) * vec2(screenAspect, 1.0);
    vec2 faceUV = vec2(0.5 + sc.x / (0.72 * u_tex_aspect), 0.5 + sc.y / 0.72);
    vec4 face = (faceUV.x > 0.0 && faceUV.x < 1.0 && faceUV.y > 0.0 && faceUV.y < 1.0)
              ? texture(u_face, faceUV) : vec4(0.0);
    float faceLum = dot(face.rgb, vec3(0.299, 0.587, 0.114)) * face.a;

    if (u_init == 1) {
        float vSeed = smoothstep(0.1, 0.6, faceLum) * 0.55;
        fragColor = vec4(1.0 - vSeed * 0.5, vSeed, 0.0, 1.0);
        return;
    }

    vec2 vel = curlVel(uv * 2.4, u_time) * (0.0005 + 0.0018 * u_high + 0.0008 * u_low);
    vec2 advUV = clamp(uv - vel, texel * 2.0, 1.0 - texel * 2.0);

    vec4 c  = texture(u_prev, advUV);
    vec4 l  = texture(u_prev, advUV + vec2(-texel.x, 0.0));
    vec4 r  = texture(u_prev, advUV + vec2( texel.x, 0.0));
    vec4 u  = texture(u_prev, advUV + vec2(0.0,  texel.y));
    vec4 d  = texture(u_prev, advUV + vec2(0.0, -texel.y));
    vec4 ul = texture(u_prev, advUV + vec2(-texel.x,  texel.y));
    vec4 ur = texture(u_prev, advUV + vec2( texel.x,  texel.y));
    vec4 dl = texture(u_prev, advUV + vec2(-texel.x, -texel.y));
    vec4 dr = texture(u_prev, advUV + vec2( texel.x, -texel.y));

    vec2 lap = (l.rg + r.rg + u.rg + d.rg) * 0.2
             + (ul.rg + ur.rg + dl.rg + dr.rg) * 0.05
             - c.rg;

    float U = c.r;
    float V = c.g;
    float feed = 0.036 + 0.017 * u_low;
    float kill = 0.061 - 0.009 * u_high;
    float uvv = U * V * V;

    float nextU = clamp(U + (0.20 * lap.x - uvv + feed * (1.0 - U)), 0.0, 1.0);
    float nextV = clamp(V + (0.10 * lap.y + uvv - (feed + kill) * V), 0.0, 1.0);

    vec4 poly = texture(u_poly, uv);
    nextV = clamp(nextV + faceLum * (0.020 + 0.035 * u_low) + poly.a * 0.014, 0.0, 1.0);
    float trail = clamp(c.b * 0.94 + poly.a * 0.35 + nextV * 0.15, 0.0, 1.0);

    fragColor = vec4(nextU, nextV, trail, 1.0);
}
"""

# --- SHADER 3: Recursive Ping-Pong Composite + Self-Displacing RD Gradients ---
COMP_FRAG = """
#version 330
uniform sampler2D u_rd;
uniform sampler2D u_poly;
uniform sampler2D u_face;
uniform sampler2D u_prev_comp;
uniform vec2 u_resolution;
uniform float u_time;
uniform float u_beat;
uniform float u_low;
uniform float u_mid;
uniform float u_high;
uniform float u_tex_aspect;
uniform int u_first_frame;

out vec4 fragColor;

mat2 rot(float a) {
    float c = cos(a), s = sin(a);
    return mat2(c, -s, s, c);
}

vec2 cppnWarp(vec2 uv, float t, float highE, float lowE) {
    vec2 p = uv - 0.5;
    float r = length(p);
    float a = atan(p.y, p.x);

    float s1 = sin(r * 16.0 - t * 3.5) * 0.028 * (0.4 + lowE);
    float s2 = sin(a * 7.0 + t * 1.8) * 0.035 * highE;
    float foldMix = smoothstep(4.5, 12.0, t) * (0.4 + 0.55 * highE);
    float kA = abs(mod(a + t * 0.25, 3.14159 / 3.0) - 3.14159 / 6.0);
    vec2 kP = vec2(cos(kA), sin(kA)) * r;

    vec2 warped = p + normalize(p + 1e-5) * s1 + vec2(-p.y, p.x) * s2;
    warped = mix(warped, kP, foldMix * 0.45);
    return warped + 0.5;
}

void main() {
    vec2 uv = gl_FragCoord.xy / u_resolution;
    vec2 texel = 1.0 / u_resolution;
    float screenAspect = u_resolution.x / u_resolution.y;

    // Self-displacing RD gradient: f(f(uv))
    float vL = texture(u_rd, clamp(uv - vec2(texel.x * 2.0, 0.0), 0.0, 1.0)).g;
    float vR = texture(u_rd, clamp(uv + vec2(texel.x * 2.0, 0.0), 0.0, 1.0)).g;
    float vD = texture(u_rd, clamp(uv - vec2(0.0, texel.y * 2.0), 0.0, 1.0)).g;
    float vU = texture(u_rd, clamp(uv + vec2(0.0, texel.y * 2.0), 0.0, 1.0)).g;
    vec2 rdGrad = vec2(vR - vL, vU - vD) * (0.18 + 0.42 * u_high);

    vec2 wUV = cppnWarp(uv + rdGrad, u_time, u_high, u_low);

    // Chromatic aberration on RD layer
    float ca = 0.005 + 0.026 * u_high;
    float rdR = texture(u_rd, clamp(wUV + vec2(ca, 0.0), 0.0, 1.0)).g;
    float rdG = texture(u_rd, clamp(wUV, 0.0, 1.0)).g;
    float rdB = texture(u_rd, clamp(wUV - vec2(ca, 0.0), 0.0, 1.0)).g;
    float trail = texture(u_rd, clamp(wUV, 0.0, 1.0)).b;

    vec4 poly = texture(u_poly, clamp(wUV, 0.0, 1.0));

    vec2 sc = (wUV - 0.5) * vec2(screenAspect, 1.0);
    sc *= rot(sin(u_beat * 0.85) * 0.14);
    sc += rdGrad * 0.35;
    vec2 faceUV = vec2(0.5 + sc.x / (0.68 * u_tex_aspect), 0.5 + sc.y / 0.68);
    vec4 face = (faceUV.x > 0.0 && faceUV.x < 1.0 && faceUV.y > 0.0 && faceUV.y < 1.0)
              ? texture(u_face, faceUV) : vec4(0.0);

    vec3 colVoid    = vec3(0.012, 0.008, 0.035);
    vec3 colCyan    = vec3(0.05, 0.95, 0.85);
    vec3 colViolet  = vec3(0.48, 0.08, 0.78);
    vec3 colCrimson = vec3(1.0, 0.12, 0.42);

    vec3 rdCol = vec3(
        rdR * colCrimson.r + rdB * colViolet.r,
        rdG * colCyan.g,
        rdB * colCyan.b + rdR * colViolet.b
    ) * (1.3 + 0.9 * u_low);

    vec3 currCol = colVoid + rdCol + colViolet * trail * 0.45;
    currCol = mix(currCol, poly.rgb * (1.1 + 0.45 * u_mid), poly.a * 0.78);

    vec3 ghostFace = mix(face.rgb, 1.0 - face.rgb, smoothstep(0.45, 0.85, u_high));
    currCol = mix(currCol, ghostFace, face.a * (0.45 + 0.35 * u_low));

    // Recursive Ping-Pong Composite Feedback (infinite-mirror visual dub delay)
    if (u_first_frame == 0) {
        vec2 fbP = (uv - 0.5) * (0.965 - 0.04 * u_low);
        fbP *= rot(0.028 * sin(u_beat * 0.5) + 0.04 * u_high);
        vec2 fbUV = clamp(fbP + 0.5 + rdGrad * 0.25, 0.0, 1.0);
        vec3 prevCol = texture(u_prev_comp, fbUV).rgb;
        float fbMix = 0.58 + 0.20 * u_mid;
        currCol = mix(currCol, max(currCol, prevCol * 0.96), fbMix);
    }

    fragColor = vec4(clamp(currCol, 0.0, 2.5), 1.0);
}
"""

# --- SHADER 4: Macroblock Tearing, Scanline Slicing & Bitcrushing Post-Pass ---
GLITCH_FRAG = """
#version 330
uniform sampler2D u_comp;
uniform vec2 u_resolution;
uniform float u_time;
uniform float u_low;
uniform float u_high;

out vec4 fragColor;

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

void main() {
    vec2 uv = gl_FragCoord.xy / u_resolution;
    float tQuant = floor(u_time * 18.0);

    // 1. Horizontal scanline slicing
    float bandY = floor(uv.y * 42.0);
    float bandNoise = hash12(vec2(bandY, tQuant));
    float sliceThresh = 0.78 - 0.45 * u_high;
    float sliceShift = (bandNoise > sliceThresh)
                     ? (hash12(vec2(bandY + 7.1, tQuant)) - 0.5) * (0.08 + 0.22 * u_high)
                     : 0.0;

    // 2. Macroblock tearing (24x14 blocks)
    vec2 blockID = floor(uv * vec2(24.0, 14.0));
    float blockNoise = hash12(blockID + vec2(tQuant * 0.7, tQuant * 1.3));
    float blockActive = step(0.84 - 0.42 * u_high - 0.15 * u_low, blockNoise);
    vec2 blockOffset = (blockActive > 0.5)
                     ? vec2(hash12(blockID + 3.1) - 0.5, hash12(blockID + 9.7) - 0.5) * (0.06 + 0.16 * u_high)
                     : vec2(0.0);

    vec2 gUV = clamp(uv + vec2(sliceShift, 0.0) + blockOffset, 0.0, 1.0);

    // 3. Chromatic RGB desync
    float ca = 0.004 + 0.025 * u_high + 0.012 * blockActive;
    float r = texture(u_comp, clamp(gUV + vec2(ca, 0.0), 0.0, 1.0)).r;
    float g = texture(u_comp, gUV).g;
    float b = texture(u_comp, clamp(gUV - vec2(ca, 0.0), 0.0, 1.0)).b;
    vec3 col = vec3(r, g, b);

    // Channel swap + bitcrushing inside active glitch blocks
    if (blockActive > 0.5) {
        col = col.brg;
        float levels = 5.0;
        col = floor(col * levels) / levels;
    }

    // CRT scanlines + vignette + tone-map
    float scan = 0.88 + 0.12 * sin(gl_FragCoord.y * 1.9);
    vec2 cUV = uv - 0.5;
    float vig = 1.0 - 0.42 * dot(cUV, cUV);
    col *= scan * vig;

    col = col / (1.0 + col);
    col = pow(col, vec3(0.4545));

    fragColor = vec4(col, 1.0);
}
"""


def apply_slitscan_and_pixelsort(frame_rgb: np.ndarray, ring: deque, low: float, high: float, rng: np.random.Generator) -> np.ndarray:
    """
    Applies a temporal slit-scan ring-buffer blend + beat-triggered row pixel sorting.
    """
    out = frame_rgb.copy()
    h, w, _ = out.shape

    # 1. Slit-scan temporal echoes across horizontal bands when kick or blurbs hit
    if len(ring) >= 6 and (low > 0.48 or high > 0.48):
        num_bands = 18
        band_h = h // num_bands
        for b in range(num_bands):
            if rng.random() < (0.25 + 0.45 * high):
                lag = int(rng.integers(1, min(len(ring), 10)))
                y0 = b * band_h
                y1 = h if b == num_bands - 1 else (b + 1) * band_h
                out[y0:y1] = ring[-lag][y0:y1]

    # 2. Vectorized luminance pixel sorting on rows during sharp FM blurbs
    if high > 0.58:
        num_sort_rows = int(h * 0.22 * high)
        rows = rng.choice(h, size=min(num_sort_rows, h), replace=False)
        for y in rows:
            row = out[y]
            lum = 0.299 * row[:, 0] + 0.587 * row[:, 1] + 0.114 * row[:, 2]
            # Sort a random horizontal span of the row
            x0 = int(rng.integers(0, w // 2))
            x1 = int(rng.integers(x0 + 30, w))
            order = np.argsort(lum[x0:x1])
            out[y, x0:x1] = row[x0:x1][order]

    return out


def main():
    num_frames, env_low, env_mid, env_high = analyze_audio(WAV_PATH, FPS)
    init_g, evo_g = evolve_triangles(PNG_PATH)

    def expand_verts(g):
        verts = np.zeros((NUM_TRIS * 3, 6), dtype="f4")
        for i, row in enumerate(g):
            col = row[6:10]
            verts[i * 3 + 0] = [row[0], row[1], *col]
            verts[i * 3 + 1] = [row[2], row[3], *col]
            verts[i * 3 + 2] = [row[4], row[5], *col]
        return verts

    v_init = expand_verts(init_g)
    v_evo = expand_verts(evo_g)
    v_ids = np.repeat(np.linspace(0.0, 1.0, NUM_TRIS, dtype="f4"), 3)
    interleaved = np.column_stack([
        v_init[:, 0:2], v_evo[:, 0:2], v_init[:, 2:6], v_evo[:, 2:6], v_ids
    ]).astype("f4")

    ctx = moderngl.create_standalone_context(backend="egl")
    quad_vert = """
    #version 330
    in vec2 in_pos;
    void main() { gl_Position = vec4(in_pos, 0.0, 1.0); }
    """
    quad = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0], dtype="f4")
    quad_vbo = ctx.buffer(quad.tobytes())

    prog_poly = ctx.program(vertex_shader=POLY_VERT, fragment_shader=POLY_FRAG)
    poly_vbo = ctx.buffer(interleaved.tobytes())
    poly_vao = ctx.vertex_array(
        prog_poly,
        [(poly_vbo, "2f 2f 4f 4f 1f", "in_init_pos", "in_evo_pos", "in_init_col", "in_evo_col", "in_id")],
    )

    prog_rd = ctx.program(vertex_shader=quad_vert, fragment_shader=RD_FRAG)
    rd_vao = ctx.simple_vertex_array(prog_rd, quad_vbo, "in_pos")

    prog_comp = ctx.program(vertex_shader=quad_vert, fragment_shader=COMP_FRAG)
    comp_vao = ctx.simple_vertex_array(prog_comp, quad_vbo, "in_pos")

    prog_glitch = ctx.program(vertex_shader=quad_vert, fragment_shader=GLITCH_FRAG)
    glitch_vao = ctx.simple_vertex_array(prog_glitch, quad_vbo, "in_pos")

    im = Image.open(PNG_PATH).convert("RGBA")
    tex_face = ctx.texture(im.size, 4, im.tobytes())
    tex_face.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex_aspect = float(im.size[0] / im.size[1])

    tex_poly = ctx.texture((WIDTH, HEIGHT), 4)
    fbo_poly = ctx.framebuffer(color_attachments=[tex_poly])

    tex_rd_a = ctx.texture((WIDTH, HEIGHT), 4, dtype="f4")
    tex_rd_b = ctx.texture((WIDTH, HEIGHT), 4, dtype="f4")
    fbo_rd_a = ctx.framebuffer(color_attachments=[tex_rd_a])
    fbo_rd_b = ctx.framebuffer(color_attachments=[tex_rd_b])

    tex_comp_a = ctx.texture((WIDTH, HEIGHT), 4, dtype="f4")
    tex_comp_b = ctx.texture((WIDTH, HEIGHT), 4, dtype="f4")
    fbo_comp_a = ctx.framebuffer(color_attachments=[tex_comp_a])
    fbo_comp_b = ctx.framebuffer(color_attachments=[tex_comp_b])

    fbo_out = ctx.simple_framebuffer((WIDTH, HEIGHT))

    # Static uniforms
    prog_poly["u_aspect"].value = float(WIDTH / HEIGHT)
    prog_poly["u_tex_aspect"].value = tex_aspect

    prog_rd["u_resolution"].value = (float(WIDTH), float(HEIGHT))
    prog_rd["u_tex_aspect"].value = tex_aspect
    prog_rd["u_prev"].value = 0
    prog_rd["u_face"].value = 1
    prog_rd["u_poly"].value = 2

    prog_comp["u_resolution"].value = (float(WIDTH), float(HEIGHT))
    prog_comp["u_tex_aspect"].value = tex_aspect
    prog_comp["u_rd"].value = 0
    prog_comp["u_poly"].value = 1
    prog_comp["u_face"].value = 2
    prog_comp["u_prev_comp"].value = 3

    prog_glitch["u_resolution"].value = (float(WIDTH), float(HEIGHT))
    prog_glitch["u_comp"].value = 0

    # Initialize RD state
    fbo_rd_a.use()
    tex_rd_b.use(location=0)
    tex_face.use(location=1)
    tex_poly.use(location=2)
    prog_rd["u_init"].value = 1
    prog_rd["u_time"].value = 0.0
    prog_rd["u_low"].value = 0.0
    prog_rd["u_high"].value = 0.0
    rd_vao.render(moderngl.TRIANGLE_STRIP)
    prog_rd["u_init"].value = 0

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "-", "-i", WAV_PATH,
        "-vf", "vflip",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", OUT_MP4,
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    print(f"Rendering {num_frames} frames ({WIDTH}x{HEIGHT} @ {FPS}fps)...")
    rd_src, rd_dst = tex_rd_a, fbo_rd_b
    rd_alt_tex, rd_alt_fbo = tex_rd_b, fbo_rd_a

    comp_prev_tex, comp_curr_fbo = tex_comp_a, fbo_comp_b
    comp_curr_tex, comp_alt_fbo = tex_comp_b, fbo_comp_a

    ring = deque(maxlen=12)
    rng = np.random.default_rng(1337)

    for i in range(num_frames):
        t = i / FPS
        beat = t * (BPM / 60.0)
        low, mid, high = float(env_low[i]), float(env_mid[i]), float(env_high[i])

        # 1. Genetic triangles
        fbo_poly.use()
        ctx.clear(0.0, 0.0, 0.0, 0.0)
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        prog_poly["u_time"].value = float(t)
        prog_poly["u_low"].value = low
        prog_poly["u_high"].value = high
        poly_vao.render(moderngl.TRIANGLES)
        ctx.disable(moderngl.BLEND)

        # 2. Reaction-Diffusion + Curl-Noise Fluid (3 substeps)
        prog_rd["u_time"].value = float(t)
        prog_rd["u_low"].value = low
        prog_rd["u_high"].value = high
        tex_face.use(location=1)
        tex_poly.use(location=2)
        for _ in range(3):
            rd_dst.use()
            rd_src.use(location=0)
            rd_vao.render(moderngl.TRIANGLE_STRIP)
            rd_src, rd_alt_tex = rd_alt_tex, rd_src
            rd_dst, rd_alt_fbo = rd_alt_fbo, rd_dst

        # 3. Recursive Ping-Pong Composite + Self-Displacing RD Gradients
        comp_curr_fbo.use()
        ctx.clear(0.0, 0.0, 0.0, 1.0)
        rd_src.use(location=0)
        tex_poly.use(location=1)
        tex_face.use(location=2)
        comp_prev_tex.use(location=3)
        prog_comp["u_time"].value = float(t)
        prog_comp["u_beat"].value = float(beat)
        prog_comp["u_low"].value = low
        prog_comp["u_mid"].value = mid
        prog_comp["u_high"].value = high
        prog_comp["u_first_frame"].value = 1 if i == 0 else 0
        comp_vao.render(moderngl.TRIANGLE_STRIP)

        # 4. Macroblock Tearing, Scanline Slicing & Bitcrushing Pass
        fbo_out.use()
        ctx.clear(0.0, 0.0, 0.0)
        comp_curr_tex.use(location=0)
        prog_glitch["u_time"].value = float(t)
        prog_glitch["u_low"].value = low
        prog_glitch["u_high"].value = high
        glitch_vao.render(moderngl.TRIANGLE_STRIP)

        # Swap composite ping-pong
        comp_prev_tex, comp_curr_tex = comp_curr_tex, comp_prev_tex
        comp_curr_fbo, comp_alt_fbo = comp_alt_fbo, comp_curr_fbo

        # 5. Slit-Scan Ring-Buffer + Row Pixel Sorting in NumPy
        raw = np.frombuffer(fbo_out.read(components=3), dtype=np.uint8).reshape((HEIGHT, WIDTH, 3))
        ring.append(raw)
        glitched = apply_slitscan_and_pixelsort(raw, ring, low, high, rng)
        proc.stdin.write(glitched.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    err = proc.stderr.read()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed:\n{err.decode()}")
    print(f"Done! Saved {OUT_MP4}")


if __name__ == "__main__":
    main()
