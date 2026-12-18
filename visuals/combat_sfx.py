"""Procedural N64/Dark Souls combat foley synthesizer & audio mixer for av-labs.

Synthesizes event-triggered combat SFX (parry chimes, metallic block clanks,
greatsword whooshes, heavy/light impacts, guard breaks, ground bounces, slams,
grabs, and elastic slinky-spine creaks) directly in NumPy and mixes them onto
the background music WAV for muxing into the final MP4.
"""

import wave
import numpy as np


SR = 44100


def _read_wav_stereo(path: str) -> tuple:
    with wave.open(path, "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        n = wf.getnframes()
        raw = wf.readframes(n)
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    else:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    if ch == 1:
        data = np.stack([data, data], axis=1)
    else:
        data = data.reshape(-1, ch)[:, :2]
    return data, sr


def _write_wav_stereo(path: str, data: np.ndarray, sr: int = SR) -> None:
    clipped = np.clip(np.tanh(data * 0.95) / 0.95, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _synth_event(kind: str, rng: np.random.Generator, sr: int = SR) -> np.ndarray:
    """Returns a mono float32 waveform for a single combat foley event."""
    if kind == "parry":
        # Iconic Dark Souls / Sekiro ringing metallic parry chime + sharp steel transient!
        dur = 0.72
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        ping = (
            0.55 * np.sin(2.0 * np.pi * 1180.0 * t) * np.exp(-6.5 * t)
            + 0.40 * np.sin(2.0 * np.pi * 1775.0 * t + 0.4 * np.sin(2.0 * np.pi * 240.0 * t)) * np.exp(-8.0 * t)
            + 0.30 * np.sin(2.0 * np.pi * 2650.0 * t) * np.exp(-12.0 * t)
        )
        snap = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-95.0 * t) * 0.65
        sub = 0.45 * np.sin(2.0 * np.pi * (160.0 * np.exp(-8.0 * t) + 55.0) * t) * np.exp(-11.0 * t)
        return (ping + snap + sub) * 0.95

    if kind == "block":
        # Metallic 2H greatsword clank + gritty scrape
        dur = 0.28
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        clank = (
            0.50 * np.sin(2.0 * np.pi * 780.0 * t) * np.exp(-18.0 * t)
            + 0.42 * np.sin(2.0 * np.pi * 1490.0 * t) * np.exp(-24.0 * t)
            + 0.25 * np.sin(2.0 * np.pi * 2310.0 * t) * np.exp(-32.0 * t)
        )
        grit = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-42.0 * t) * 0.45
        return (clank + grit) * 0.80

    if kind == "guard_break":
        # Shattering hollow clang + heavy bass drop
        dur = 0.55
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        freq = 150.0 * np.exp(-5.0 * t) + 42.0
        drop = 0.70 * np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.exp(-5.5 * t)
        shatter = (
            0.35 * np.sin(2.0 * np.pi * 620.0 * t)
            + 0.30 * np.sin(2.0 * np.pi * 915.0 * t)
            + 0.45 * rng.standard_normal(len(t)).astype(np.float32)
        ) * np.exp(-14.0 * t)
        return (drop + shatter) * 0.90

    if kind == "hit_heavy":
        # Meatier sub-bass impact thud + crisp gore/armor crunch
        dur = 0.32
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        freq = 135.0 * np.exp(-14.0 * t) + 38.0
        thump = 0.85 * np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.exp(-10.0 * t)
        crunch = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-36.0 * t) * 0.55
        return (thump + crunch) * 0.90

    if kind == "hit_light":
        dur = 0.18
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        freq = 165.0 * np.exp(-18.0 * t) + 60.0
        thump = 0.65 * np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.exp(-16.0 * t)
        snap = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-55.0 * t) * 0.42
        return (thump + snap) * 0.72

    if kind in ("slam", "bounce"):
        # Seismic low earth-thud + gravel burst
        dur = 0.36
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        freq = 95.0 * np.exp(-10.0 * t) + 30.0
        boom = 0.85 * np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.exp(-8.5 * t)
        dirt = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-22.0 * t) * 0.38
        return (boom + dirt) * (0.85 if kind == "slam" else 0.75)

    if kind == "slinky_stretch":
        # Surreal elastic rubber-bone pitch-bend creak!
        dur = 0.45
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        freq = 150.0 + 260.0 * np.sin(np.pi * t / dur) + 35.0 * np.sin(2.0 * np.pi * 24.0 * t)
        creak = 0.45 * np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.sin(np.pi * t / dur)
        rattle = 0.20 * np.sin(2.0 * np.pi * 520.0 * t) * (np.sin(2.0 * np.pi * 18.0 * t) > 0).astype(np.float32) * np.sin(np.pi * t / dur)
        return (creak + rattle) * 0.68

    if kind == "mole_hmph":
        # Sassy smug muscular Monty Mole "Hmph!" nasal grunt + pastel-pink sparkle chime!
        dur = 0.48
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        # 1. Breathy nasal "H-" onset puff
        breath = rng.standard_normal(len(t)).astype(np.float32)
        kb = np.ones(14, dtype=np.float32) / 14.0
        breath = np.convolve(breath, kb, mode="same") * np.exp(-42.0 * t) * 0.42
        # 2. Deep smug chesty vocal pitch-drop ("-mmph!") with nasal formant resonance
        env_v = np.where((t >= 0.025) & (t <= 0.25), np.maximum(0.0, np.sin(np.pi * np.clip((t - 0.025) / 0.225, 0.0, 1.0))) ** 0.75, 0.0).astype(np.float32)
        f0 = 152.0 - 46.0 * np.clip((t - 0.025) / 0.225, 0.0, 1.0)
        ph = 2.0 * np.pi * np.cumsum(f0) / sr
        glottal = np.tanh(2.4 * (0.65 * np.sin(ph) + 0.35 * np.sin(2.0 * ph) + 0.22 * np.sin(3.0 * ph)))
        formant = 0.55 * np.sin(2.0 * np.pi * 340.0 * t) * (0.5 + 0.5 * glottal) + 0.30 * np.sin(2.0 * np.pi * 890.0 * t) * glottal
        grunt = (0.58 * glottal + 0.42 * formant) * env_v
        # 3. Sparkling pastel-pink chime right on the flex pop!
        t_ch = np.maximum(0.0, t - 0.14)
        env_ch = np.where(t >= 0.14, np.exp(-11.0 * t_ch), 0.0).astype(np.float32)
        chime = (0.38 * np.sin(2.0 * np.pi * 1180.0 * t_ch) + 0.28 * np.sin(2.0 * np.pi * 1760.0 * t_ch) + 0.20 * np.sin(2.0 * np.pi * 2350.0 * t_ch)) * env_ch
        return (breath + grunt * 0.92 + chime * 0.48) * 0.95

    if kind == "grab":
        # Gnarly wet snatch + low monstrous growl
        dur = 0.30
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        growl = 0.55 * np.tanh(2.5 * np.sin(2.0 * np.pi * (88.0 + 22.0 * np.sin(2.0 * np.pi * 16.0 * t)) * t)) * np.exp(-7.0 * t)
        snatch = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-35.0 * t) * 0.45
        return (growl + snatch) * 0.80

    # Default: "whoosh" (filtered air-slash sweep)
    dur = 0.24
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    noise = rng.standard_normal(len(t)).astype(np.float32)
    # Simple moving-average lowpass for warm wind whoosh
    k = np.ones(18, dtype=np.float32) / 18.0
    whoosh = np.convolve(noise, k, mode="same") * (np.sin(np.pi * t / dur) ** 1.4)
    return whoosh * 0.52


def mix_combat_sfx(
    bgm_wav_path: str,
    out_wav_path: str,
    events: list,
    duration: float,
    bgm_gain: float = 0.62,
    sfx_gain: float = 0.78,
) -> str:
    """Mixes timestamped combat SFX events `[(kind, t_sec), ...]` onto `bgm_wav_path`."""
    bgm, sr = _read_wav_stereo(bgm_wav_path)
    total_samples = int(round(duration * sr))
    if len(bgm) < total_samples:
        reps = (total_samples // max(1, len(bgm))) + 1
        bgm = np.tile(bgm, (reps, 1))
    mix = bgm[:total_samples].copy() * bgm_gain

    rng = np.random.default_rng(4242)
    for kind, t_sec in events:
        idx = int(round(float(t_sec) * sr))
        if idx < 0 or idx >= total_samples:
            continue
        wave_m = _synth_event(kind, rng, sr=sr) * sfx_gain
        end = min(total_samples, idx + len(wave_m))
        seg = wave_m[: end - idx]
        # Slight stereo width jitter so rapid clanks/hits feel spatial
        pan = float(rng.uniform(-0.18, 0.18))
        mix[idx:end, 0] += seg * (1.0 - pan)
        mix[idx:end, 1] += seg * (1.0 + pan)

    _write_wav_stereo(out_wav_path, mix, sr=sr)
    return out_wav_path
