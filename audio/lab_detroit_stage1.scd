(
// Stage 1: Futuristic Detroit / "Surkit" Vibe — Minimal Percussion + Bass Ostinato
// Render with: QT_QPA_PLATFORM=offscreen timeout 20 sclang lab_detroit_stage1.scd

var bpm = 128;
var sixteenth = 60.0 / bpm / 4.0; // 0.1171875 s
var swing = 0.012;                // subtle 12ms push on odd 16th notes
var outDir = "/home/antigravity/labs/out";
var scoreA, scoreB;
var addDrumBar, addBassBar;

// 1. Tight 909-inspired Kick: fast pitch drop + subtle click + gentle tanh saturation
SynthDef(\detroitKick, { |out=0, amp=0.55|
    var pEnv = EnvGen.kr(Env([160, 52, 42], [0.025, 0.14], \exp));
    var aEnv = EnvGen.kr(Env.perc(0.002, 0.28, 1, -5), doneAction: 2);
    var click = HPF.ar(WhiteNoise.ar, 1800) * EnvGen.kr(Env.perc(0.001, 0.012)) * 0.25;
    var body = SinOsc.ar(pEnv) + click;
    var sig = (body * 1.2).tanh * aEnv * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

// 2. Crisp Metallic/Noise Hi-Hat (closed & open via decay param)
SynthDef(\detroitHat, { |out=0, amp=0.18, decay=0.045, pan=0.12|
    var env = EnvGen.kr(Env.perc(0.001, decay, 1, -6), doneAction: 2);
    var noise = HPF.ar(WhiteNoise.ar, 7200);
    var metal = Mix.ar(Pulse.ar([3100, 4650, 6200], 0.5)) * 0.15;
    var sig = HPF.ar(noise + metal, 6500) * env * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

// 3. Futuristic Rimshot / Dry Syncopated Wood-Click
SynthDef(\detroitRim, { |out=0, amp=0.26, pan=(-0.18)|
    var env = EnvGen.kr(Env.perc(0.001, 0.065, 1, -7), doneAction: 2);
    var body = SinOsc.ar(390) + (SinOsc.ar(1680) * 0.45);
    var snap = BPF.ar(WhiteNoise.ar, 2300, 0.35) * 0.8;
    var sig = (body + snap) * env * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

// 4. Futuristic "Surkit" Bass Ostinato: sub sine + filtered saw with snappy RLPF & Lag glide
SynthDef(\surkitBass, { |out=0, freq=46.25, glide=0.03, cutoff=950, res=0.35, sustain=0.14, amp=0.42|
    var f = Lag.kr(freq, glide);
    var aEnv = EnvGen.kr(Env.linen(0.005, sustain, 0.06, 1, -4), doneAction: 2);
    var fEnv = EnvGen.kr(Env([cutoff * 2.2, cutoff, 150], [0.015, 0.12], \exp));
    var sub = SinOsc.ar(f) * 0.7;
    var grit = RLPF.ar(VarSaw.ar(f, 0, 0.25), fEnv.clip(80, 8000), res) * 0.55;
    var sig = ((sub + grit) * 1.15).tanh * aEnv * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

// Helper: schedule 1 bar (16 steps) of drums starting at barStart
addDrumBar = { |scoreList, barStart, barIdx|
    16.do { |step|
        var t = barStart + (step * sixteenth) + (if(step.odd, swing, 0));

        // 4-on-the-floor kick + subtle ghost kick on step 14 every 2nd bar
        if([0, 4, 8, 12].includes(step)) {
            scoreList.add([t, [\s_new, \detroitKick, -1, 0, 0, \amp, 0.58]]);
        };
        if((barIdx.odd) && (step == 14)) {
            scoreList.add([t, [\s_new, \detroitKick, -1, 0, 0, \amp, 0.32]]);
        };

        // Swung 16th hats with open-hat accents on offbeats (2, 10)
        if([2, 10].includes(step)) {
            scoreList.add([t, [\s_new, \detroitHat, -1, 0, 0, \amp, 0.22, \decay, 0.13, \pan, 0.15]]);
        } {
            if(step.even || [3, 7, 11, 15].includes(step)) {
                var hatAmp = if(step.even, 0.12, 0.07);
                scoreList.add([t, [\s_new, \detroitHat, -1, 0, 0, \amp, hatAmp, \decay, 0.038, \pan, 0.1]]);
            };
        };

        // Syncopated futuristic rimshot
        if([4, 12].includes(step)) {
            scoreList.add([t, [\s_new, \detroitRim, -1, 0, 0, \amp, 0.24, \pan, -0.18]]);
        };
        if([6, 15].includes(step) && barIdx.odd) {
            scoreList.add([t, [\s_new, \detroitRim, -1, 0, 0, \amp, 0.14, \pan, 0.22]]);
        };
    };
};

// Helper: schedule 1 bar of futuristic F# Dorian bass ostinato
addBassBar = { |scoreList, barStart, barIdx|
    // [step, freqHz, sustain, cutoff]
    var pattern = [
        [0,  46.25, 0.18, 750],   // F#1
        [3,  46.25, 0.10, 1100],  // F#1
        [6,  55.00, 0.12, 1300],  // A1
        [8,  46.25, 0.16, 800],   // F#1
        [10, 69.30, 0.10, 1500],  // C#2
        [11, 61.74, 0.09, 1200],  // B1
        [14, 82.41, 0.12, 1650]   // E2 (octave-ish lift)
    ];
    if(barIdx.odd) {
        // Subtle variation on even/odd bars: drop step 14 to C#2
        pattern[6] = [14, 69.30, 0.14, 1400];
    };
    pattern.do { |ev|
        var step = ev[0], freq = ev[1], sus = ev[2], cut = ev[3];
        var t = barStart + (step * sixteenth) + (if(step.odd, swing, 0));
        scoreList.add([t, [\s_new, \surkitBass, -1, 0, 0, \freq, freq, \sustain, sus, \cutoff, cut]]);
    };
};

// Build Score A: 2 bars Drums Only
scoreA = List.new;
2.do { |b| addDrumBar.value(scoreA, b * 16 * sixteenth, b); };
scoreA.add([2 * 16 * sixteenth + 0.3, [\c_set, 0, 0]]);

// Build Score B: 4 bars Drums + Bass Ostinato
scoreB = List.new;
4.do { |b|
    var start = b * 16 * sixteenth;
    addDrumBar.value(scoreB, start, b);
    addBassBar.value(scoreB, start, b);
};
scoreB.add([4 * 16 * sixteenth + 0.4, [\c_set, 0, 0]]);

Score(scoreA.asArray).recordNRT(
    outputFilePath: outDir +/+ "stage1_a_drums.wav",
    headerFormat: "WAV",
    sampleFormat: "int16",
    options: ServerOptions.new.numOutputBusChannels_(2),
    action: {
        "RENDER A DONE".postln;
        Score(scoreB.asArray).recordNRT(
            outputFilePath: outDir +/+ "stage1_b_groove.wav",
            headerFormat: "WAV",
            sampleFormat: "int16",
            options: ServerOptions.new.numOutputBusChannels_(2),
            action: { "RENDER B DONE".postln; 0.exit; }
        );
    }
);
)
