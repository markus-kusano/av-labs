#!/usr/bin/env python3
"""
Stage 5: "Crazy Nightmares" — Combining 3 Evolutionary & Fluid Techniques:
  1. Genetic Triangle Evolution (hill-climbed approximation of bern-smalllest.png,
     animated from chaos -> face -> mutated shards in a vertex shader).
  2. Gray-Scott Reaction-Diffusion + Curl-Noise Fluid Advection (ping-pong float32 FBOs).
  3. Evolving CPPN-style Domain-Warp Mutations & Nightmare Composite Pass.
Synced to stage3_b_full_cut.wav (128 BPM).
"""
import subprocess
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw
import moderngl

WAV_PATH = "/home/antigravity/labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/labs/bern-smalllest.png"
OUT_MP4 = "/home/antigravity/labs/out/stage5_nightmare_evo.mp4"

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
        smooth_norm(low_raw, 0.78, 0.26),
        smooth_norm(mid_raw, 0.45, 0.18),
        smooth_norm(high_raw, 0.85, 0.32),
    )


def evolve_triangles(png_path: str, num_tris: int = NUM_TRIS, steps: int = EVO_STEPS):
    """
    Fast (1+1) Evolutionary Strategy approximating bern-smalllest.png
    with semi-transparent triangles. Returns initial random genome & evolved genome.
    """
    rng = np.random.default_rng(42)
    # Downsample target for ultra-fast fitness evaluation
    tw, th = 68, 78
    target_im = Image.open(png_path).convert("RGBA").resize((tw, th), Image.BILINEAR)
    # Composite onto dark background for fitness matching
    bg = Image.new("RGBA", (tw, th), (8, 10, 22, 255))
    target_comp = Image.alpha_composite(bg, target_im).convert("RGB")
    target_arr = np.asarray(target_comp, dtype=np.float32)

    # Genome: [N, 10] -> (x1, y1, x2, y2, x3, y3, r, g, b, a) in 0..1
    init_genome = rng.uniform(0.0, 1.0, size=(num_tris, 10)).astype(np.float32)
    init_genome[:, 9] = rng.uniform(0.18, 0.55, size=num_tris)

    def render_genome(g):
        canvas = Image.new("RGBA", (tw, th), (8, 10, 22, 255))
        overlay = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay, "RGBA")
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
                int(np.clip(row[9], 0.08, 0.75) * 255),
            )
            draw.polygon(pts, fill=col)
            canvas = Image.alpha_composite(canvas, overlay)
            overlay.paste((0, 0, 0, 0), (0, 0, tw, th))
        return np.asarray(canvas.convert("RGB"), dtype=np.float32)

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
        # Mutate 1 to 3 triangles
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


# --- SHADER 1: Genetic Triangle Evolution Vertex + Fragment ---
POLY_VERT = """
#version 330
in vec2 in_init_pos;
in vec2 in_evo_pos;
in vec4 in_init_col;
in vec4 in_evo_col;
in float in_id;

uniform float u_time;
uniform float u_beat;
uniform float u_low;
uniform float u_high;
uniform float u_aspect;     // screen width / height
uniform float u_tex_aspect; // face width / height

out vec4 v_col;

void main() {
    // Evolve from chaos -> face (0..3.5s), then oscillate/mutate wildly
    float evolveT = smoothstep(0.0, 3.8, u_time);
    float nightmareMelt = smoothstep(4.5, 14.0, u_time) * (0.22 + 0.45 * u_high);

    vec2 p = mix(in_init_pos, in_evo_pos, evolveT);
    vec4 c = mix(in_init_col, in_evo_col, evolveT);

    // Map 0..1 image space to centered NDC (-1..1)
    vec2 centered = (p - 0.5) * vec2(1.0, -1.0) * 1.15;
    // Beat-driven shard jitter & nightmare breathing
    float phase = in_id * 17.3 + u_time * (2.5 + 6.0 * u_high);
    centered += vec2(sin(phase), cos(phase * 1.3)) * (0.015 * u_low + nightmareMelt * 0.25);

    // Scale with kick
    centered *= (1.0 + 0.18 * u_low);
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

# --- SHADER 2: Ping-Pong Gray-Scott Reaction-Diffusion + Curl-Noise Fluid Advection ---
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

// Smooth procedural stream function for curl-noise fluid velocity
float streamFunc(vec2 p, float t) {
    return sin(p.x * 4.5 + t * 1.2) * cos(p.y * 4.5 - t * 0.9)
         + 0.5 * sin(p.x * 9.0 - t * 2.1 + sin(p.y * 6.0));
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

    // Sample Mr. Teehee centered
    vec2 sc = (uv - 0.5) * vec2(screenAspect, 1.0);
    vec2 faceUV = vec2(0.5 + sc.x / (0.72 * u_tex_aspect), 0.5 + sc.y / 0.72);
    vec4 face = (faceUV.x > 0.0 && faceUV.x < 1.0 && faceUV.y > 0.0 && faceUV.y < 1.0)
              ? texture(u_face, faceUV) : vec4(0.0);
    float faceLum = dot(face.rgb, vec3(0.299, 0.587, 0.114)) * face.a;

    if (u_init == 1) {
        // Seed U=1.0, V=face silhouette/features, B=0, A=1
        float vSeed = smoothstep(0.1, 0.6, faceLum) * 0.55;
        fragColor = vec4(1.0 - vSeed * 0.5, vSeed, 0.0, 1.0);
        return;
    }

    // Curl-noise fluid advection (makes the face melt & swirl like ink in water)
    vec2 vel = curlVel(uv * 2.2, u_time) * (0.00045 + 0.0014 * u_high + 0.0007 * u_low);
    vec2 advUV = clamp(uv - vel, texel * 2.0, 1.0 - texel * 2.0);

    // 3x3 weighted Laplacian for Gray-Scott Reaction-Diffusion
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

    // Modulate feed/kill rates with audio so coral/mitosis patterns mutate on beat
    float feed = 0.036 + 0.016 * u_low;
    float kill = 0.061 - 0.008 * u_high;
    float dU = 0.20;
    float dV = 0.10;
    float uvv = U * V * V;

    float nextU = U + (dU * lap.x - uvv + feed * (1.0 - U)) * 1.0;
    float nextV = V + (dV * lap.y + uvv - (feed + kill) * V) * 1.0;

    // Continuously inject subtle ghost of face + evolving polygons into V & trail B
    vec4 poly = texture(u_poly, uv);
    nextV = clamp(nextV + faceLum * (0.018 + 0.03 * u_low) + poly.a * 0.012, 0.0, 1.0);
    nextU = clamp(nextU, 0.0, 1.0);

    // Store fluid ink trail intensity in .b
    float trail = clamp(c.b * 0.94 + poly.a * 0.35 + nextV * 0.15, 0.0, 1.0);

    fragColor = vec4(nextU, nextV, trail, 1.0);
}
"""

# --- SHADER 3: Evolving CPPN Domain-Warp + Nightmare Composite ---
COMP_FRAG = """
#version 330
uniform sampler2D u_rd;
uniform sampler2D u_poly;
uniform sampler2D u_face;
uniform vec2 u_resolution;
uniform float u_time;
uniform float u_beat;
uniform float u_low;
uniform float u_mid;
uniform float u_high;
uniform float u_tex_aspect;

out vec4 fragColor;

mat2 rot(float a) {
    float c = cos(a), s = sin(a);
    return mat2(c, -s, s, c);
}

// Evolving CPPN-style math warp mutating across 4 nightmare "species" over time
vec2 cppnWarp(vec2 uv, float t, float highE, float lowE) {
    vec2 p = uv - 0.5;
    float r = length(p);
    float a = atan(p.y, p.x);

    // Species blend across the 16s track
    float s1 = sin(r * 14.0 - t * 3.0) * 0.025 * (0.4 + lowE);
    float s2 = sin(a * 6.0 + t * 1.5) * 0.03 * highE;
    // Kaleidoscope fold intensity increases in second half
    float foldMix = smoothstep(6.0, 13.0, t) * (0.35 + 0.5 * highE);
    float kA = abs(mod(a + t * 0.2, 3.14159 / 3.0) - 3.14159 / 6.0);
    vec2 kP = vec2(cos(kA), sin(kA)) * r;

    vec2 warped = p + normalize(p + 1e-5) * s1 + vec2(-p.y, p.x) * s2;
    warped = mix(warped, kP, foldMix * 0.45);
    return warped + 0.5;
}

void main() {
    vec2 uv = gl_FragCoord.xy / u_resolution;
    float screenAspect = u_resolution.x / u_resolution.y;

    // Apply evolving CPPN domain warp
    vec2 wUV = cppnWarp(uv, u_time, u_high, u_low);

    // Chromatic aberration on Reaction-Diffusion + Fluid layer
    float ca = 0.004 + 0.022 * u_high;
    float rdR = texture(u_rd, clamp(wUV + vec2(ca, 0.0), 0.0, 1.0)).g;
    float rdG = texture(u_rd, clamp(wUV, 0.0, 1.0)).g;
    float rdB = texture(u_rd, clamp(wUV - vec2(ca, 0.0), 0.0, 1.0)).g;
    float trail = texture(u_rd, clamp(wUV, 0.0, 1.0)).b;

    // Sample evolved genetic triangles
    vec4 poly = texture(u_poly, clamp(wUV, 0.0, 1.0));

    // Sample original face with fluid-warped UVs for uncanny nightmare apparition
    vec2 sc = (wUV - 0.5) * vec2(screenAspect, 1.0);
    sc *= rot(sin(u_beat * 0.8) * 0.12);
    sc += vec2(sin(sc.y * 18.0 + u_time * 9.0), cos(sc.x * 15.0 - u_time * 7.0)) * (0.015 + 0.04 * u_high);
    vec2 faceUV = vec2(0.5 + sc.x / (0.70 * u_tex_aspect), 0.5 + sc.y / 0.70);
    vec4 face = (faceUV.x > 0.0 && faceUV.x < 1.0 && faceUV.y > 0.0 && faceUV.y < 1.0)
              ? texture(u_face, faceUV) : vec4(0.0);

    // Nightmare Color Palette: obsidian void + toxic cyan + bruised violet + arterial magenta
    vec3 colVoid    = vec3(0.015, 0.01, 0.04);
    vec3 colCyan    = vec3(0.05, 0.95, 0.85);
    vec3 colViolet  = vec3(0.45, 0.08, 0.75);
    vec3 colCrimson = vec3(1.0, 0.12, 0.42);

    vec3 rdCol = vec3(
        rdR * colCrimson.r + rdB * colViolet.r,
        rdG * colCyan.g,
        rdB * colCyan.b + rdR * colViolet.b
    ) * (1.35 + 0.9 * u_low);

    vec3 col = colVoid + rdCol + colViolet * trail * 0.45;

    // Blend evolving genetic triangles
    col = mix(col, poly.rgb * (1.1 + 0.4 * u_mid), poly.a * 0.75);

    // Blend uncanny warped Mr. Teehee apparition (ghostly & inverted on sharp FM blurbs!)
    vec3 ghostFace = mix(face.rgb, 1.0 - face.rgb, smoothstep(0.55, 0.92, u_high));
    col = mix(col, ghostFace, face.a * (0.42 + 0.35 * u_low));

    // CRT scanlines + vignette
    float scan = 0.90 + 0.10 * sin(gl_FragCoord.y * 1.8);
    vec2 cUV = uv - 0.5;
    float vig = 1.0 - 0.45 * dot(cUV, cUV);
    col *= scan * vig;

    // Tone-map & gamma
    col = col / (1.0 + col);
    col = pow(col, vec3(0.4545));

    fragColor = vec4(col, 1.0);
}
"""


def main():
    num_frames, env_low, env_mid, env_high = analyze_audio(WAV_PATH, FPS)
    init_g, evo_g = evolve_triangles(PNG_PATH)

    # Expand [N, 10] triangle genome into [N*3, ...] vertex attributes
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

    # Interleave: init_pos(2), evo_pos(2), init_col(4), evo_col(4), id(1) = 13 floats/vert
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

    # Textures & FBOs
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

    fbo_out = ctx.simple_framebuffer((WIDTH, HEIGHT))

    # Set static uniforms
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

    # Initialize RD state into fbo_rd_a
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

    for i in range(num_frames):
        t = i / FPS
        beat = t * (BPM / 60.0)
        low, mid, high = float(env_low[i]), float(env_mid[i]), float(env_high[i])

        # 1. Render evolved genetic triangles with alpha blending
        fbo_poly.use()
        ctx.clear(0.0, 0.0, 0.0, 0.0)
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        prog_poly["u_time"].value = float(t)
        prog_poly["u_low"].value = low
        prog_poly["u_high"].value = high
        poly_vao.render(moderngl.TRIANGLES)
        ctx.disable(moderngl.BLEND)

        # 2. Step Reaction-Diffusion + Curl-Noise Fluid Advection (3 substeps/frame)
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

        # 3. Composite with Evolving CPPN Domain-Warp
        fbo_out.use()
        ctx.clear(0.0, 0.0, 0.0)
        rd_src.use(location=0)
        tex_poly.use(location=1)
        tex_face.use(location=2)
        prog_comp["u_time"].value = float(t)
        prog_comp["u_beat"].value = float(beat)
        prog_comp["u_low"].value = low
        prog_comp["u_mid"].value = mid
        prog_comp["u_high"].value = high
        comp_vao.render(moderngl.TRIANGLE_STRIP)

        proc.stdin.write(fbo_out.read(components=3))

    proc.stdin.close()
    ret = proc.wait()
    err = proc.stderr.read()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed:\n{err.decode()}")
    print(f"Done! Saved {OUT_MP4}")


if __name__ == "__main__":
    main()
