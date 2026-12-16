(
// Stage 3: Complete Minimal Detroit / "Surkit" & B12 Cut
// Stage 1 (Drums + Bass) + Stage 2 (Glassy Pad) + Stage 3 (FM & Resonant Blurbs + Dub Delay)
// Render with: QT_QPA_PLATFORM=offscreen timeout 20 sclang lab_detroit_stage3.scd

var bpm = 128;
var sixteenth = 60.0 / bpm / 4.0; // 0.1171875 s
var barDur = 16 * sixteenth;      // 1.875 s
var swing = 0.012;
var outDir = "/home/antigravity/labs/out";
var fxBus = 10;
var scoreA, scoreB;
var addDrumBar, addBassBar, addPadChord, addBlurbBar;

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

SynthDef(\surkitBass, { |out=0, freq=46.25, glide=0.03, cutoff=950, res=0.35, sustain=0.14, amp=0.40|
    var f = Lag.kr(freq, glide);
    var aEnv = EnvGen.kr(Env.linen(0.005, sustain, 0.06, 1, -4), doneAction: 2);
    var fEnv = EnvGen.kr(Env([cutoff * 2.2, cutoff, 150], [0.015, 0.12], \exp));
    var sub = SinOsc.ar(f) * 0.7;
    var grit = RLPF.ar(VarSaw.ar(f, 0, 0.25), fEnv.clip(80, 8000), res) * 0.55;
    var sig = ((sub + grit) * 1.15).tanh * aEnv * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

// --- Stage 2 Glassy Pad ---
SynthDef(\detroitPad, { |out=0, f1=185, f2=220, f3=277.18, f4=329.63, sustain=3.5, maxCut=2400, amp=0.15|
    var freqs = [f1, f2, f3, f4];
    var aEnv = EnvGen.kr(Env.linen(0.9, (sustain - 0.9).max(0.2), 1.4, 1, \sin), doneAction: 2);
    var fEnv = EnvGen.kr(Env([340, maxCut, 480], [1.4, sustain.max(1.0)], \sin));
    var lfo = SinOsc.kr(0.22).range(0.88, 1.15);

    var voices = freqs.collect { |f, i|
        var detune = (i - 1.5) * 0.0025;
        var saw = Saw.ar(f * (1 + detune)) * 0.45;
        var pls = Pulse.ar(f * (1 - detune), 0.35) * 0.3;
        var glass = SinOsc.ar(f * 2.0) * 0.16;
        saw + pls + glass;
    };

    var stereo = Splay.ar(voices, 0.75);
    var filtered = RLPF.ar(stereo, (fEnv * lfo).clip(150, 7500), 0.42);
    var chorused = filtered + DelayC.ar(filtered, 0.03, SinOsc.kr([0.31, 0.37], [0, 1.5]).range(0.004, 0.011)) * 0.45;
    var clean = HPF.ar(chorused, 190);
    var wet = FreeVerb2.ar(clean[0], clean[1], mix: 0.45, room: 0.86, damp: 0.35);

    Out.ar(out, wet * aEnv * amp);
}).writeDefFile;

// --- Stage 3A: 2-Op FM "Rubber/Liquid Blurb" (DX100 / Ocean to Ocean style) ---
SynthDef(\fmBlurb, { |out=10, freq=440, ratio=2.0, bendRatio=1.22, bendTime=0.055, idxPeak=5.5, decay=0.22, pan=0.0, amp=0.24|
    var pEnv = EnvGen.kr(Env([freq * bendRatio, freq], [bendTime], \exp));
    var iEnv = EnvGen.kr(Env([idxPeak, 0.35], [decay * 0.7], \exp));
    var aEnv = EnvGen.kr(Env.perc(0.003, decay, 1, -5), doneAction: 2);
    var mod = SinOsc.ar(pEnv * ratio) * pEnv * iEnv;
    var car = SinOsc.ar(pEnv + mod);
    var sig = HPF.ar(car, 180) * aEnv * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

// --- Stage 3B: Resonant Filter-Sweep "Squelch Blurb" (B12 / Surkit style) ---
SynthDef(\resBlurb, { |out=10, freq=329.63, bendRatio=0.84, bendTime=0.06, cutHigh=3600, cutLow=240, rq=0.18, decay=0.20, pan=0.0, amp=0.22|
    var pEnv = EnvGen.kr(Env([freq * bendRatio, freq], [bendTime], \exp));
    var fEnv = EnvGen.kr(Env([cutHigh, cutLow], [decay * 0.85], \exp));
    var aEnv = EnvGen.kr(Env.perc(0.004, decay, 1, -4), doneAction: 2);
    var osc = Saw.ar(pEnv) + (Pulse.ar(pEnv * 0.5, 0.4) * 0.4);
    var filt = RLPF.ar(osc, fEnv.clip(120, 9000), rq);
    var sig = (filt * 1.1).tanh * aEnv * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

// --- Stage 3 FX: Ping-Pong Stereo Dub Delay with Low-Pass Feedback ---
SynthDef(\dubDelay, { |inBus=10, out=0, dLeft=0.3515625, dRight=0.46875, fb=0.46, wet=0.48|
    var dry = In.ar(inBus, 2);
    var fbSig = LocalIn.ar(2);
    // Cross-feed L->R and R->L for ping-pong echo, warmed by 2.2 kHz LPF
    var delL = DelayC.ar(dry[0] + (fbSig[1] * fb), 1.0, dLeft);
    var delR = DelayC.ar(dry[1] + (fbSig[0] * fb), 1.0, dRight);
    var damped = LPF.ar([delL, delR], 2200);
    LocalOut.ar(damped);
    Out.ar(out, dry + (damped * wet));
}).writeDefFile;

// --- Pattern Helpers ---
addDrumBar = { |scoreList, barStart, barIdx|
    16.do { |step|
        var t = barStart + (step * sixteenth) + (if(step.odd, swing, 0));
        if([0, 4, 8, 12].includes(step)) {
            scoreList.add([t, [\s_new, \detroitKick, -1, 0, 0, \amp, 0.54]]);
        };
        if((barIdx.odd) && (step == 14)) {
            scoreList.add([t, [\s_new, \detroitKick, -1, 0, 0, \amp, 0.28]]);
        };
        if([2, 10].includes(step)) {
            scoreList.add([t, [\s_new, \detroitHat, -1, 0, 0, \amp, 0.19, \decay, 0.13, \pan, 0.15]]);
        } {
            if(step.even || [3, 7, 11, 15].includes(step)) {
                var hatAmp = if(step.even, 0.10, 0.06);
                scoreList.add([t, [\s_new, \detroitHat, -1, 0, 0, \amp, hatAmp, \decay, 0.038, \pan, 0.1]]);
            };
        };
        if([4, 12].includes(step)) {
            scoreList.add([t, [\s_new, \detroitRim, -1, 0, 0, \amp, 0.21, \pan, -0.18]]);
        };
        if([6, 15].includes(step) && barIdx.odd) {
            scoreList.add([t, [\s_new, \detroitRim, -1, 0, 0, \amp, 0.12, \pan, 0.22]]);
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
        scoreList.add([t, [\s_new, \surkitBass, -1, 0, 0, \freq, freq, \sustain, sus, \cutoff, cut, \amp, 0.38]]);
    };
};

addPadChord = { |scoreList, t, midiNotes, sus, maxCut, amp|
    var hz = midiNotes.midicps;
    scoreList.add([t, [\s_new, \detroitPad, -1, 0, 0,
        \f1, hz[0], \f2, hz[1], \f3, hz[2], \f4, hz[3],
        \sustain, sus, \maxCut, maxCut, \amp, amp
    ]]);
};

// Sparse call-and-response blurbs in F# Dorian
addBlurbBar = { |scoreList, barStart, barIdx|
    var m = barIdx % 4;
    if(m == 0) {
        // FM rubbery downward-bend call
        scoreList.add([barStart + (3 * sixteenth) + swing, [\s_new, \fmBlurb, -1, 0, 0, \out, fxBus, \freq, 73.midicps, \ratio, 2.0, \bendRatio, 1.24, \idxPeak, 5.2, \decay, 0.24, \pan, -0.32, \amp, 0.25]]); // C#5
        scoreList.add([barStart + (6 * sixteenth),         [\s_new, \fmBlurb, -1, 0, 0, \out, fxBus, \freq, 76.midicps, \ratio, 1.5, \bendRatio, 0.85, \idxPeak, 4.0, \decay, 0.28, \pan, 0.28,  \amp, 0.22]]); // E5
    };
    if(m == 1) {
        // Resonant filter-sweep response
        scoreList.add([barStart + (10 * sixteenth),         [\s_new, \resBlurb, -1, 0, 0, \out, fxBus, \freq, 66.midicps, \bendRatio, 0.82, \cutHigh, 3800, \rq, 0.18, \decay, 0.22, \pan, 0.35, \amp, 0.21]]); // F#4
        scoreList.add([barStart + (13 * sixteenth) + swing, [\s_new, \resBlurb, -1, 0, 0, \out, fxBus, \freq, 69.midicps, \bendRatio, 1.18, \cutHigh, 3200, \rq, 0.22, \decay, 0.16, \pan, -0.25, \amp, 0.19]]); // A4
    };
    if(m == 2) {
        // Syncopated FM double-blurb
        scoreList.add([barStart + (5 * sixteenth) + swing, [\s_new, \fmBlurb, -1, 0, 0, \out, fxBus, \freq, 80.midicps, \ratio, 3.0, \bendRatio, 1.15, \idxPeak, 6.0, \decay, 0.18, \pan, 0.30,  \amp, 0.22]]); // G#5
        scoreList.add([barStart + (11 * sixteenth) + swing,[\s_new, \fmBlurb, -1, 0, 0, \out, fxBus, \freq, 71.midicps, \ratio, 2.0, \bendRatio, 0.86, \idxPeak, 4.5, \decay, 0.26, \pan, -0.35, \amp, 0.23]]); // B4
    };
    if(m == 3) {
        // Resonant upward-bend turnaround
        scoreList.add([barStart + (7 * sixteenth) + swing, [\s_new, \resBlurb, -1, 0, 0, \out, fxBus, \freq, 64.midicps, \bendRatio, 0.78, \cutHigh, 4200, \rq, 0.16, \decay, 0.28, \pan, 0.0, \amp, 0.22]]); // E4
    };
};

// --- Score A: 4 bars Blurbs + Dub Delay Isolated ---
scoreA = List.new;
scoreA.add([0.0, [\s_new, \dubDelay, 2000, 1, 0, \inBus, fxBus, \out, 0]]);
4.do { |b| addBlurbBar.value(scoreA, b * barDur, b); };
scoreA.add([barDur * 4 + 1.8, [\c_set, 0, 0]]);

// --- Score B: 8 bars Complete Minimal Detroit Cut ---
scoreB = List.new;
scoreB.add([0.0, [\s_new, \dubDelay, 2000, 1, 0, \inBus, fxBus, \out, 0]]);
8.do { |b|
    var start = b * barDur;
    addDrumBar.value(scoreB, start, b);
    addBassBar.value(scoreB, start, b);
    addBlurbBar.value(scoreB, start, b);
};
addPadChord.value(scoreB, barDur * 0, [54, 57, 64, 68], barDur * 2, 1900, 0.15); // F#m9
addPadChord.value(scoreB, barDur * 2, [57, 61, 64, 68], barDur * 2, 2400, 0.15); // Amaj7
addPadChord.value(scoreB, barDur * 4, [54, 57, 64, 68], barDur * 2, 2200, 0.16); // F#m9
addPadChord.value(scoreB, barDur * 6, [56, 59, 64, 68], barDur * 2, 2800, 0.16); // C#m7/E
scoreB.add([barDur * 8 + 1.8, [\c_set, 0, 0]]);

Score(scoreA.asArray).recordNRT(
    outputFilePath: outDir +/+ "stage3_a_blurbs_isolated.wav",
    headerFormat: "WAV",
    sampleFormat: "int16",
    options: ServerOptions.new.numOutputBusChannels_(2),
    action: {
        "STAGE 3A DONE".postln;
        Score(scoreB.asArray).recordNRT(
            outputFilePath: outDir +/+ "stage3_b_full_cut.wav",
            headerFormat: "WAV",
            sampleFormat: "int16",
            options: ServerOptions.new.numOutputBusChannels_(2),
            action: { "STAGE 3B DONE".postln; 0.exit; }
        );
    }
);
)
