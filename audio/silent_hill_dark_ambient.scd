(
// Silent Hill 1/2 (Akira Yamaoka) Inspired Pure-Synth Dark Ambient (64s seamless horror bed)
// 100% SuperCollider synthesis (zero external samples):
// - Subterranean boiler/sub-bass thrum (D Phrygian / tritone dread)
// - DynKlank rusted-metal corridor groans & scrapes
// - Tape-warped dissonant horror pads with wow/flutter pitch drift
// - Sparse, lonely detuned music-box / FM chime motif
// - Distant wide-panned industrial iron clangs & muffled heartbeat thuds
//
// Render with: sclang audio/silent_hill_dark_ambient.scd

var scriptPath = File.realpath(thisProcess.nowExecutingPath);
var outDir = PathName(scriptPath).pathOnly.dirname +/+ "out";
var outPath = outDir +/+ "silent_hill_dark_ambient.wav";
var spaceBus = 16;
var durTotal = 64.0;
var score;
("Rendering Silent Hill Dark Ambient to: " ++ outPath).postln;

// Master dark cavernous space + subtle tape-flutter stereo echo
SynthDef(\shSpace, { |inBus=16, out=0|
    var dry = In.ar(inBus, 2);
    var verb = FreeVerb2.ar(dry[0], dry[1], mix: 0.78, room: 0.96, damp: 0.66);
    var wL = LFNoise1.kr(0.27).range(0.31, 0.34);
    var wR = LFNoise1.kr(0.23).range(0.47, 0.50);
    var delL = LPF.ar(DelayC.ar(verb[0], 0.7, wL), 2200) * 0.32;
    var delR = LPF.ar(DelayC.ar(verb[1], 0.7, wR), 2000) * 0.32;
    var mix = (dry * 0.42) + (verb * 0.85) + [delR, delL];
    mix = HPF.ar(mix, 28);
    Out.ar(out, (mix * 0.92).tanh);
}).writeDefFile;

// Layer 1: Subterranean boiler / sub-bass thrum
SynthDef(\shBoilerSub, { |out=0, freq=36.71, sustain=12.0, amp=0.34|
    var env = EnvGen.kr(Env.linen(2.5, sustain, 3.5, 1, \sine), doneAction: 2);
    var drift = LFNoise1.kr(0.14).range(0.994, 1.006);
    var throb = 0.78 + (0.22 * SinOsc.kr(0.22, Rand(0, 6.28)));
    var f = freq * drift;
    var fm = SinOsc.ar(f * 1.5) * (f * 0.35 * LFNoise1.kr(0.19).range(0.2, 1.0));
    var sub = SinOsc.ar(f + fm) + (SinOsc.ar(f * 2.0) * 0.14);
    var rumble = LPF.ar(BrownNoise.ar, 110) * 0.28;
    var sig = (sub + rumble).tanh * env * throb * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

// Layer 2: Rusted-metal corridor groan / industrial scrape (DynKlank modal bank)
SynthDef(\shRustMetal, { |out=16, baseFreq=110.0, sustain=10.0, amp=0.15, pan=0.0|
    var env = EnvGen.kr(Env.linen(2.8, sustain, 3.8, 1, \sine), doneAction: 2);
    var bend = LFNoise1.kr(0.09).range(0.94, 1.06);
    var exc = (PinkNoise.ar * 0.022) + (BPF.ar(Dust.ar(2.8), 900, 0.5) * 0.18);
    var freqs = baseFreq * bend * [1.0, 1.47, 2.31, 3.68, 5.19];
    var amps = [0.45, 0.32, 0.24, 0.16, 0.10];
    var rings = [2.4, 1.9, 1.5, 1.1, 0.8];
    var res = DynKlank.ar(`[freqs, amps, rings], exc);
    var sig = LPF.ar(HPF.ar(res, 95), 2400) * env * amp;
    Out.ar(out, Pan2.ar(sig.tanh, pan + LFNoise1.kr(0.12).range(-0.25, 0.25)));
}).writeDefFile;

// Layer 3: Tape-warped dissonant horror pad (wow/flutter detuned saws)
SynthDef(\shTapePad, { |out=16, f1=73.42, f2=110.0, f3=155.56, f4=207.65, sustain=10.0, amp=0.13|
    var freqs = [f1, f2, f3, f4];
    var env = EnvGen.kr(Env.linen(3.2, sustain, 4.2, 1, \sine), doneAction: 2);
    var wow = 1.0 + (LFNoise1.kr(0.32) * 0.0085) + (SinOsc.kr(0.17) * 0.004);
    var cutoff = LFNoise1.kr(0.13).range(280, 920);
    var voices = freqs.collect { |f|
        var wf = f * wow;
        Splay.ar([
            Saw.ar(wf * 0.994),
            Saw.ar(wf * 1.006),
            SinOsc.ar(wf * 0.5) * 0.45
        ], 0.72) * 0.22;
    };
    var filt = RLPF.ar(HPF.ar(Mix.ar(voices), 65), cutoff, 0.65);
    Out.ar(out, (filt * env * amp).tanh);
}).writeDefFile;

// Layer 4: Lonely detuned Silent Hill music-box / rusted FM chime
SynthDef(\shMusicBox, { |out=16, freq=587.33, decay=3.8, amp=0.11, pan=0.0|
    var env = EnvGen.kr(Env.perc(0.006, decay, 1, -4.5), doneAction: 2);
    var droop = EnvGen.kr(Env([1.004, 0.996, 0.989], [0.08, decay * 0.7], \lin));
    var f = freq * droop;
    var iEnv = EnvGen.kr(Env([2.8, 0.35], [0.28], \exp));
    var mod = SinOsc.ar(f * 2.01) * f * iEnv;
    var tine = SinOsc.ar(f + mod) * 0.75;
    var ping = SinOsc.ar(f * 6.98) * EnvGen.kr(Env.perc(0.002, 0.14)) * 0.18;
    var sig = LPF.ar(tine + ping, 3200) * env * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

// Layer 5: Distant metallic pipe clang (industrial punctuation)
SynthDef(\shIronClang, { |out=16, baseFreq=196.0, decay=4.2, amp=0.12, pan=0.0|
    var env = EnvGen.kr(Env.perc(0.003, decay, 1, -5), doneAction: 2);
    var strike = BPF.ar(WhiteNoise.ar, baseFreq * 3.2, 0.35) * EnvGen.kr(Env.perc(0.001, 0.025));
    var metal = Klank.ar(`[
        baseFreq * [1.0, 1.58, 2.74, 4.12, 6.23],
        [0.45, 0.30, 0.22, 0.14, 0.08],
        [decay, decay * 0.75, decay * 0.55, decay * 0.35, decay * 0.22]
    ], strike);
    var sig = LPF.ar(metal, 2600) * env * amp;
    Out.ar(out, Pan2.ar(sig.tanh, pan));
}).writeDefFile;

// Layer 6: Deep muffled subterranean heartbeat / distant impact thud
SynthDef(\shThud, { |out=0, amp=0.30|
    var pEnv = EnvGen.kr(Env([78, 36, 28], [0.06, 0.38], \exp));
    var aEnv = EnvGen.kr(Env.perc(0.012, 0.55, 1, -5), doneAction: 2);
    var body = SinOsc.ar(pEnv);
    var grit = LPF.ar(BrownNoise.ar, 180) * EnvGen.kr(Env.perc(0.008, 0.18)) * 0.45;
    var sig = ((body + grit) * 1.2).tanh * aEnv * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

score = List.new;
score.add([0.0, [\s_new, \shSpace, 2000, 1, 0, \inBus, spaceBus, \out, 0]]);

// 1. Overlapping subterranean boiler drones across 64s (D1 -> Eb1 -> C1 -> D1 Phrygian dread)
[
    [0.0,  36.71, 14.0, 0.32],  // D1
    [15.0, 38.89, 13.0, 0.34],  // Eb1 (minor 2nd tension!)
    [29.0, 32.70, 14.0, 0.33],  // C1
    [44.0, 36.71, 16.0, 0.35],  // D1 return
].do { |ev|
    score.add([ev[0], [\s_new, \shBoilerSub, -1, 0, 0, \freq, ev[1], \sustain, ev[2], \amp, ev[3]]]);
};

// 2. Rusted-metal corridor groans (slow overlapping stereo washes)
[
    [0.5,  110.0, 13.0, 0.14, -0.45],
    [11.0, 103.8, 12.0, 0.15,  0.50],
    [22.5,  98.0, 14.0, 0.14, -0.35],
    [35.0, 116.5, 13.0, 0.16,  0.42],
    [47.5, 103.8, 13.0, 0.15, -0.48],
].do { |ev|
    score.add([ev[0], [\s_new, \shRustMetal, -1, 0, 0, \out, spaceBus, \baseFreq, ev[1], \sustain, ev[2], \amp, ev[3], \pan, ev[4]]]);
};

// 3. Tape-warped horror pads (slow Phrygian & tritone clusters)
[
    // [t, f1, f2, f3, f4, sustain, amp]
    [0.0,   73.42, 110.00, 155.56, 207.65, 13.0, 0.12],  // D2 A2 Eb3 Ab3
    [15.5,  77.78, 110.00, 146.83, 220.00, 12.5, 0.13],  // Eb2 A2 D3 A3 (tritone grind)
    [30.5,  65.41,  98.00, 138.59, 185.00, 13.0, 0.12],  // C2 G2 Db3 F#3
    [46.0,  73.42, 103.83, 146.83, 174.61, 13.5, 0.13],  // D2 Ab2 D3 F3
].do { |ev|
    score.add([ev[0], [\s_new, \shTapePad, -1, 0, 0, \out, spaceBus,
        \f1, ev[1], \f2, ev[2], \f3, ev[3], \f4, ev[4], \sustain, ev[5], \amp, ev[6]]]);
};

// 4. Lonely detuned Silent Hill music-box phrases (sparse, haunting, room for combat SFX!)
[
    // Phrase A (bars 1-3): D5 -> F5 -> E5 -> Eb5
    [4.2,  587.33, 4.2, 0.11, -0.28],
    [6.1,  698.46, 3.8, 0.09,  0.22],
    [8.3,  659.25, 3.6, 0.08, -0.15],
    [10.2, 622.25, 4.8, 0.11,  0.30],
    // Phrase B (bars 5-7): A4 -> Ab4 -> D5 -> Eb5
    [20.4, 440.00, 4.2, 0.10,  0.26],
    [22.6, 415.30, 4.6, 0.11, -0.32],
    [25.2, 587.33, 3.9, 0.09,  0.18],
    [27.8, 622.25, 4.8, 0.10, -0.22],
    // Phrase C (bars 9-11): G4 -> Db5 -> C5 -> F#4
    [36.5, 392.00, 4.4, 0.10, -0.25],
    [38.9, 554.37, 4.0, 0.11,  0.34],
    [41.1, 523.25, 3.8, 0.09, -0.18],
    [43.6, 369.99, 5.0, 0.10,  0.24],
    // Phrase D (bars 13-15): D5 -> Ab4 -> A4 -> D4
    [51.2, 587.33, 4.5, 0.11,  0.20],
    [53.8, 415.30, 4.6, 0.10, -0.30],
    [56.4, 440.00, 4.2, 0.09,  0.15],
    [59.0, 293.66, 4.8, 0.11, -0.12],
].do { |ev|
    score.add([ev[0], [\s_new, \shMusicBox, -1, 0, 0, \out, spaceBus,
        \freq, ev[1], \decay, ev[2], \amp, ev[3], \pan, ev[4]]]);
};

// 5. Distant industrial iron clangs (wide stereo, irregular horror tension)
[
    [2.8,  185.0, 4.5, 0.11, -0.72],
    [13.6, 233.1, 3.8, 0.09,  0.68],
    [19.2, 155.6, 5.0, 0.12, -0.60],
    [31.8, 207.7, 4.2, 0.10,  0.75],
    [40.4, 174.6, 4.6, 0.11, -0.66],
    [49.6, 246.9, 3.9, 0.09,  0.62],
    [57.8, 146.8, 5.2, 0.12, -0.55],
].do { |ev|
    score.add([ev[0], [\s_new, \shIronClang, -1, 0, 0, \out, spaceBus,
        \baseFreq, ev[1], \decay, ev[2], \amp, ev[3], \pan, ev[4]]]);
};

// 6. Slow irregular muffled subterranean heartbeat thuds
[0.0, 0.65, 8.0, 8.65, 16.0, 16.65, 24.0, 24.65, 32.0, 32.65, 40.0, 40.65, 48.0, 48.65, 56.0, 56.65].do { |tHit, idx|
    var a = if(idx.even, 0.30, 0.19);
    score.add([tHit, [\s_new, \shThud, -1, 0, 0, \amp, a]]);
};

score.add([durTotal, [\c_set, 0, 0]]);

Score(score.asArray).recordNRT(
    outputFilePath: outPath,
    headerFormat: "WAV",
    sampleFormat: "int16",
    options: ServerOptions.new.numOutputBusChannels_(2),
    action: { "SILENT HILL DARK AMBIENT DONE".postln; 0.exit; }
);
)
