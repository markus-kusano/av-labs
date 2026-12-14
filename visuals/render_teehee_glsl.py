#!/usr/bin/env python3
"""
Headless GLSL + FFmpeg renderer combining Mr. Teehee (bern-smalllest.png)
with raymarched kaleidoscope walls, Rutt-Etra scanlines, and chromatic centerpiece.
"""
import subprocess
import numpy as np
from scipy.io import wavfile
from PIL import Image
import moderngl

WAV_PATH = "/home/antigravity/labs/out/stage3_b_full_cut.wav"
PNG_PATH = "/home/antigravity/labs/bern-smalllest.png"
FRAG_PATH = "/home/antigravity/labs/detroit_teehee.frag"
OUT_MP4 = "/home/antigravity/labs/out/stage4_teehee_demoscene.mp4"

WIDTH, HEIGHT = 640, 360
FPS = 30
BPM = 128.0


def analyze_audio(wav_path: str, fps: int):
    sr, data = wavfile.read(wav_path)
    if data.ndim > 1:
        mono = data.mean(axis=1)
    else:
        mono = data.astype(np.float64)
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
        smooth_norm(low_raw, 0.75, 0.25),
        smooth_norm(mid_raw, 0.40, 0.15),
        smooth_norm(high_raw, 0.80, 0.30),
    )


def main():
    num_frames, env_low, env_mid, env_high = analyze_audio(WAV_PATH, FPS)
    print(f"Rendering {num_frames} frames ({WIDTH}x{HEIGHT} @ {FPS}fps)...")

    ctx = moderngl.create_standalone_context(backend="egl")
    with open(FRAG_PATH, "r") as f:
        frag_src = f.read()

    vert_src = """
    #version 330
    in vec2 in_pos;
    void main() {
        gl_Position = vec4(in_pos, 0.0, 1.0);
    }
    """

    prog = ctx.program(vertex_shader=vert_src, fragment_shader=frag_src)
    quad = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0], dtype="f4")
    vbo = ctx.buffer(quad.tobytes())
    vao = ctx.simple_vertex_array(prog, vbo, "in_pos")

    # Load bern-smalllest.png as RGBA texture
    im = Image.open(PNG_PATH).convert("RGBA")
    tex = ctx.texture(im.size, 4, im.tobytes())
    tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex.repeat_x = True
    tex.repeat_y = True
    tex.use(location=0)

    fbo = ctx.simple_framebuffer((WIDTH, HEIGHT))
    fbo.use()

    prog["u_resolution"].value = (float(WIDTH), float(HEIGHT))
    prog["u_tex"].value = 0
    prog["u_tex_aspect"].value = float(im.size[0] / im.size[1])

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}",
        "-r", str(FPS),
        "-i", "-",
        "-i", WAV_PATH,
        "-vf", "vflip",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        OUT_MP4,
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    for i in range(num_frames):
        t = i / FPS
        prog["u_time"].value = float(t)
        prog["u_beat"].value = float(t * (BPM / 60.0))
        prog["u_low"].value = float(env_low[i])
        prog["u_mid"].value = float(env_mid[i])
        prog["u_high"].value = float(env_high[i])

        ctx.clear(0.0, 0.0, 0.0)
        vao.render(moderngl.TRIANGLE_STRIP)
        proc.stdin.write(fbo.read(components=3))

    proc.stdin.close()
    ret = proc.wait()
    err = proc.stderr.read()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed:\n{err.decode()}")
    print(f"Done! Saved {OUT_MP4}")


if __name__ == "__main__":
    main()
