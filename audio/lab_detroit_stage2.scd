(
// Stage 2: Futuristic Detroit / "Surkit" & B12 Vibe — Stage 1 Groove + Glassy Minor-9th Pad
// Render with: QT_QPA_PLATFORM=offscreen timeout 20 sclang lab_detroit_stage2.scd

var bpm = 128;
var sixteenth = 60.0 / bpm / 4.0; // 0.1171875 s
var barDur = 16 * sixteenth;      // 1.875 s
var swing = 0.012;
var outDir = "/home/antigravity/labs/out";
var scoreA, scoreB;
var addDrumBar, addBassBar, addPadChord;

// --- Stage 1 Percussion & Bass ---
SynthDef(\detroitKick, { |out=0, amp=0.55|
    var pEnv = EnvGen.kr(Env([160, 52, 42], [0.025, 0.14], \exp));
    var aEnv = EnvGen.kr(Env.perc(0.002, 0.28, 1, -5), doneAction: 2);
    var click = HPF.ar(WhiteNoise.ar, 1800) * EnvGen.kr(Env.perc(0.001, 0.012)) * 0.25;
    var body = SinOsc.ar(pEnv) + click;
    var sig = (body * 1.2).tanh * aEnv * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

SynthDef(\detroitHat, { |out=0, amp=0.18, decay=0.045, pan=0.12|
    var env = EnvGen.kr(Env.perc(0.001, decay, 1, -6), doneAction: 2);
    var noise = HPF.ar(WhiteNoise.ar, 7200);
    var metal = Mix.ar(Pulse.ar([3100, 4650, 6200], 0.5)) * 0.15;
    var sig = HPF.ar(noise + metal, 6500) * env * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

SynthDef(\detroitRim, { |out=0, amp=0.26, pan=(-0.18)|
    var env = EnvGen.kr(Env.perc(0.001, 0.065, 1, -7), doneAction: 2);
    var body = SinOsc.ar(390) + (SinOsc.ar(1680) * 0.45);
    var snap = BPF.ar(WhiteNoise.ar, 2300, 0.35) * 0.8;
    var sig = (body + snap) * env * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

SynthDef(\surkitBass, { |out=0, freq=46.25, glide=0.03, cutoff=950, res=0.35, sustain=0.14, amp=0.42|
    var f = Lag.kr(freq, glide);
    var aEnv = EnvGen.kr(Env.linen(0.005, sustain, 0.06, 1, -4), doneAction: 2);
    var fEnv = EnvGen.kr(Env([cutoff * 2.2, cutoff, 150], [0.015, 0.12], \exp));
    var sub = SinOsc.ar(f) * 0.7;
    var grit = RLPF.ar(VarSaw.ar(f, 0, 0.25), fEnv.clip(80, 8000), res) * 0.55;
    var sig = ((sub + grit) * 1.15).tanh * aEnv * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

// --- Stage 2: Glassy Minor-9th / Maj7 Detroit Pad ---
// Plays a 4-note chord per synth instance with detuned Saw + Pulse + glassy octave SinOsc,
// slow RLPF sweep, stereo chorus delay, and FreeVerb2 space.
SynthDef(\detroitPad, { |out=0, f1=185, f2=220, f3=277.18, f4=329.63, sustain=3.5, maxCut=2400, amp=0.16|
    var freqs = [f1, f2, f3, f4];
    var aEnv = EnvGen.kr(Env.linen(0.9, (sustain - 0.9).max(0.2), 1.4, 1, \sin), doneAction: 2);
    var fEnv = EnvGen.kr(Env([340, maxCut, 480], [1.4, sustain.max(1.0)], \sin));
    var lfo = SinOsc.kr(0.22).range(0.88, 1.15);

    var voices = freqs.collect { |f, i|
        var detune = (i - 1.5) * 0.0025;
        var saw = Saw.ar(f * (1 + detune)) * 0.45;
        var pls = Pulse.ar(f * (1 - detune), 0.35) * 0.3;
        var glass = SinOsc.ar(f * 2.0) * 0.16; // B12-style glassy upper partial
        saw + pls + glass;
    };

    var stereo = Splay.ar(voices, 0.75);
    var filtered = RLPF.ar(stereo, (fEnv * lfo).clip(150, 7500), 0.42);
    var chorused = filtered + DelayC.ar(filtered, 0.03, SinOsc.kr([0.31, 0.37], [0, 1.5]).range(0.004, 0.011)) * 0.45;
    var clean = HPF.ar(chorused, 190); // Keep low-end clear for kick & bass
    var wet = FreeVerb2.ar(clean[0], clean[1], mix: 0.45, room: 0.86, damp: 0.35);

    Out.ar(out, wet * aEnv * amp);
}).writeDefFile;

// --- Pattern Helpers ---
addDrumBar = { |scoreList, barStart, barIdx|
    16.do { |step|
        var t = barStart + (step * sixteenth) + (if(step.odd, swing, 0));
        if([0, 4, 8, 12].includes(step)) {
            scoreList.add([t, [\s_new, \detroitKick, -1, 0, 0, \amp, 0.56]]);
        };
        if((barIdx.odd) && (step == 14)) {
            scoreList.add([t, [\s_new, \detroitKick, -1, 0, 0, \amp, 0.30]]);
        };
        if([2, 10].includes(step)) {
            scoreList.add([t, [\s_new, \detroitHat, -1, 0, 0, \amp, 0.20, \decay, 0.13, \pan, 0.15]]);
        } {
            if(step.even || [3, 7, 11, 15].includes(step)) {
                var hatAmp = if(step.even, 0.11, 0.065);
                scoreList.add([t, [\s_new, \detroitHat, -1, 0, 0, \amp, hatAmp, \decay, 0.038, \pan, 0.1]]);
            };
        };
        if([4, 12].includes(step)) {
            scoreList.add([t, [\s_new, \detroitRim, -1, 0, 0, \amp, 0.22, \pan, -0.18]]);
        };
        if([6, 15].includes(step) && barIdx.odd) {
            scoreList.add([t, [\s_new, \detroitRim, -1, 0, 0, \amp, 0.13, \pan, 0.22]]);
        };
    };
};

addBassBar = { |scoreList, barStart, barIdx|
    var pattern = [
        [0,  46.25, 0.18, 750],
        [3,  46.25, 0.10, 1100],
        [6,  55.00, 0.12, 1300],
        [8,  46.25, 0.16, 800],
        [10, 69.30, 0.10, 1500],
        [11, 61.74, 0.09, 1200],
        [14, 82.41, 0.12, 1650]
    ];
    if(barIdx.odd) {
        pattern[6] = [14, 69.30, 0.14, 1400];
    };
    pattern.do { |ev|
        var step = ev[0], freq = ev[1], sus = ev[2], cut = ev[3];
        var t = barStart + (step * sixteenth) + (if(step.odd, swing, 0));
        scoreList.add([t, [\s_new, \surkitBass, -1, 0, 0, \freq, freq, \sustain, sus, \cutoff, cut, \amp, 0.40]]);
    };
};

addPadChord = { |scoreList, t, midiNotes, sus, maxCut, amp|
    var hz = midiNotes.midicps;
    scoreList.add([t, [\s_new, \detroitPad, -1, 0, 0,
        \f1, hz[0], \f2, hz[1], \f3, hz[2], \f4, hz[3],
        \sustain, sus, \maxCut, maxCut, \amp, amp
    ]]);
};

// --- Score A: 4 bars Pad Isolated (F#m9 -> Amaj7) ---
scoreA = List.new;
addPadChord.value(scoreA, 0.0,        [54, 57, 64, 68], barDur * 2, 2200, 0.22); // F#m9 (F#3, A3, E4, G#4)
addPadChord.value(scoreA, barDur * 2, [57, 61, 64, 68], barDur * 2, 2600, 0.22); // Amaj7 (A3, C#4, E4, G#4)
scoreA.add([barDur * 4 + 1.5, [\c_set, 0, 0]]);

// --- Score B: 8 bars Full Stage 2 Mix (Groove + Pad Progression) ---
scoreB = List.new;
8.do { |b|
    var start = b * barDur;
    addDrumBar.value(scoreB, start, b);
    addBassBar.value(scoreB, start, b);
};
// 2-bar chord changes over the 8-bar loop (all F# Dorian)
addPadChord.value(scoreB, barDur * 0, [54, 57, 64, 68], barDur * 2, 1900, 0.16); // F#m9
addPadChord.value(scoreB, barDur * 2, [57, 61, 64, 68], barDur * 2, 2400, 0.16); // Amaj7
addPadChord.value(scoreB, barDur * 4, [54, 57, 64, 68], barDur * 2, 2200, 0.17); // F#m9
addPadChord.value(scoreB, barDur * 6, [56, 59, 64, 68], barDur * 2, 2800, 0.17); // C#m7/E (G#3, B3, E4, G#4)
scoreB.add([barDur * 8 + 1.5, [\c_set, 0, 0]]);

Score(scoreA.asArray).recordNRT(
    outputFilePath: outDir +/+ "stage2_a_pad_isolated.wav",
    headerFormat: "WAV",
    sampleFormat: "int16",
    options: ServerOptions.new.numOutputBusChannels_(2),
    action: {
        "STAGE 2A DONE".postln;
        Score(scoreB.asArray).recordNRT(
            outputFilePath: outDir +/+ "stage2_b_full_mix.wav",
            headerFormat: "WAV",
            sampleFormat: "int16",
            options: ServerOptions.new.numOutputBusChannels_(2),
            action: { "STAGE 2B DONE".postln; 0.exit; }
        );
    }
);
)
