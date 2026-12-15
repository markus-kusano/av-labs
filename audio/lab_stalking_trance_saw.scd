(
// Stage 14C: Sega/Trance "Art of Stalking" Remix with Detuned Minor Saw Stabs (136 BPM)
// Replaces the pitch-bendy FM lead/stab with a lightly buzzy detuned supersaw stab & crisp saw pluck.
// Render with: QT_QPA_PLATFORM=offscreen timeout 20 sclang lab_stalking_trance_saw.scd

var bpm = 136;
var sixteenth = 60.0 / bpm / 4.0; // 0.110294 s
var barDur = 16 * sixteenth;      // 1.764706 s
var outDir = "/home/antigravity/av-labs/out";
var fxBus = 12;
var score;
var addDrumBar, addBassBar, addSawStabBar, addSawPluckBar;

// 1. Genesis DAC-style Punchy Kick
SynthDef(\segaKick, { |out=0, amp=0.58|
    var pEnv = EnvGen.kr(Env([185, 54, 42], [0.020, 0.11], \exp));
    var aEnv = EnvGen.kr(Env.perc(0.001, 0.22, 1, -6), doneAction: 2);
    var click = HPF.ar(Latch.ar(WhiteNoise.ar, Impulse.ar(14000)), 1400) * EnvGen.kr(Env.perc(0.001, 0.014)) * 0.35;
    var body = (SinOsc.ar(pEnv) * 1.25).tanh + click;
    var dac = Latch.ar(body, Impulse.ar(22050)).round(1/64);
    Out.ar(out, (dac * aEnv * amp).dup);
}).writeDefFile;

// 2. Genesis DAC Snare / Clap
SynthDef(\segaSnare, { |out=0, amp=0.38, pan=0.0|
    var aEnv = EnvGen.kr(Env.perc(0.001, 0.14, 1, -5), doneAction: 2);
    var body = SinOsc.ar(EnvGen.kr(Env([240, 145], [0.04], \exp))) * 0.55;
    var noise = BPF.ar(Latch.ar(WhiteNoise.ar, Impulse.ar(18000)), 2200, 0.55) * 1.2;
    var dac = (body + noise).round(1/64);
    Out.ar(out, Pan2.ar(dac * aEnv * amp, pan));
}).writeDefFile;

// 3. Genesis PSG / DAC Hi-Hat
SynthDef(\segaHat, { |out=0, amp=0.18, decay=0.04, pan=0.15|
    var env = EnvGen.kr(Env.perc(0.001, decay, 1, -6), doneAction: 2);
    var noise = HPF.ar(Latch.ar(WhiteNoise.ar, Impulse.ar(20000)), 6800);
    var metal = Mix.ar(Pulse.ar([3400, 5100], 0.5)) * 0.18;
    var sig = (noise + metal).round(1/64) * env * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

// 4. YM2612 Slap / Synth FM Bass
SynthDef(\segaFMBass, { |out=0, freq=41.2, ratio=1.0, idxPeak=5.8, sustain=0.12, amp=0.44|
    var aEnv = EnvGen.kr(Env.linen(0.002, sustain, 0.045, 1, -5), doneAction: 2);
    var iEnv = EnvGen.kr(Env([idxPeak, 0.65], [0.085], \exp));
    var mod = SinOscFB.ar(freq * ratio, 0.65) * freq * iEnv;
    var car = SinOsc.ar(freq + mod);
    var sub = SinOsc.ar(freq) * 0.35;
    var sig = ((car + sub) * 1.2).tanh.round(1/256) * aEnv * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

// 5. Lightly Buzzy Detuned Minor Saw Trance Stab (4 detuned saws per chord note -> RLPF pluck)
SynthDef(\tranceSawStab, { |out=12, f1=164.81, f2=196.0, f3=246.94, sustain=0.16, pan=(-0.10), amp=0.18|
    var freqs = [f1, f2, f3];
    var detunes = [-0.010, -0.0035, 0.0035, 0.010];
    var aEnv = EnvGen.kr(Env.perc(0.004, sustain + 0.18, 1, -4), doneAction: 2);
    var fEnv = EnvGen.kr(Env([5600, 1050], [0.15], \exp));
    var voices = freqs.collect { |f|
        Splay.ar(detunes.collect { |d| Saw.ar(f * (1.0 + d)) }, 0.65) * 0.28;
    };
    var mix = Mix.ar(voices);
    var filt = RLPF.ar(HPF.ar(mix, 180), fEnv, 0.52);
    var buzz = (filt * 1.15).tanh;
    Out.ar(out, Balance2.ar(buzz[0], buzz[1], pan) * aEnv * amp);
}).writeDefFile;

// 6. Crisp Detuned Trance Saw Pluck (steady pitch, zero vibrato/bend!)
SynthDef(\tranceSawPluck, { |out=12, freq=659.25, sustain=0.12, pan=0.14, amp=0.15|
    var detunes = [-0.008, 0.0, 0.008];
    var aEnv = EnvGen.kr(Env.perc(0.003, sustain + 0.11, 1, -5), doneAction: 2);
    var fEnv = EnvGen.kr(Env([6400, 1400], [0.11], \exp));
    var saw = Splay.ar(detunes.collect { |d| Saw.ar(freq * (1.0 + d)) }, 0.45);
    var filt = RLPF.ar(HPF.ar(saw, 240), fEnv, 0.58);
    Out.ar(out, Balance2.ar(filt[0], filt[1], pan) * aEnv * amp);
}).writeDefFile;

// 7. Stereo Trance/Genesis Echo Bus
SynthDef(\segaEcho, { |inBus=12, out=0, dL=0.220588, dR=0.330882, fb=0.40, wet=0.42|
    var dry = In.ar(inBus, 2);
    var fbSig = LocalIn.ar(2);
    var delL = DelayN.ar(dry[0] + (fbSig[1] * fb), 0.6, dL);
    var delR = DelayN.ar(dry[1] + (fbSig[0] * fb), 0.6, dR);
    var damped = LPF.ar([delL, delR], 4200);
    LocalOut.ar(damped);
    Out.ar(out, dry + (damped * wet));
}).writeDefFile;

// --- Pattern Helpers ---
addDrumBar = { |scoreList, barStart, barIdx|
    16.do { |step|
        var t = barStart + (step * sixteenth);
        if([0, 4, 8, 12].includes(step)) {
            scoreList.add([t, [\s_new, \segaKick, -1, 0, 0, \amp, 0.58]]);
        };
        if(barIdx.odd && [14].includes(step)) {
            scoreList.add([t, [\s_new, \segaKick, -1, 0, 0, \amp, 0.38]]);
        };
        if([4, 12].includes(step)) {
            scoreList.add([t, [\s_new, \segaSnare, -1, 0, 0, \amp, 0.36]]);
        };
        if((barIdx % 4 == 3) && [13, 14, 15].includes(step)) {
            scoreList.add([t, [\s_new, \segaSnare, -1, 0, 0, \amp, 0.22 + (step - 13) * 0.06]]);
        };
        if([2, 6, 10, 14].includes(step)) {
            scoreList.add([t, [\s_new, \segaHat, -1, 0, 0, \amp, 0.20, \decay, 0.095, \pan, 0.18]]);
        } {
            scoreList.add([t, [\s_new, \segaHat, -1, 0, 0, \amp, 0.11, \decay, 0.032, \pan, -0.12]]);
        };
    };
};

addBassBar = { |scoreList, barStart, barIdx|
    var notes = [
        41.20, 82.41, 41.20, 41.20,
        49.00, 98.00, 43.65, 87.31,
        41.20, 82.41, 41.20, 55.00,
        61.74, 49.00, 43.65, 82.41
    ];
    if(barIdx.odd) {
        notes[12] = 65.41;
        notes[14] = 58.27;
    };
    16.do { |step|
        var t = barStart + (step * sixteenth);
        var sus = if(step.even, 0.08, 0.06);
        scoreList.add([t, [\s_new, \segaFMBass, -1, 0, 0, \freq, notes[step], \ratio, 1.0, \idxPeak, 5.8, \sustain, sus, \amp, 0.42]]);
    };
};

addSawStabBar = { |scoreList, barStart, barIdx|
    // Classic offbeat & syncopated minor saw trance stabs (Em, Fmaj/Em, Edim, Am)
    var m = barIdx % 4;
    if(m == 0) {
        scoreList.add([barStart + (0 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.18, \pan, -0.15]]); // Em
        scoreList.add([barStart + (6 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.14, \pan,  0.15]]); // Em
        scoreList.add([barStart + (11 * sixteenth), [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 65.midicps, \f2, 69.midicps, \f3, 72.midicps, \sustain, 0.16, \pan, -0.10]]); // Fmaj
    };
    if(m == 1) {
        scoreList.add([barStart + (3 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 70.midicps, \sustain, 0.16, \pan,  0.20]]); // Edim
        scoreList.add([barStart + (10 * sixteenth), [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 62.midicps, \f2, 65.midicps, \f3, 69.midicps, \sustain, 0.18, \pan, -0.20]]); // Dm
    };
    if(m == 2) {
        scoreList.add([barStart + (0 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.18, \pan, -0.15]]); // Em
        scoreList.add([barStart + (6 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 65.midicps, \f2, 69.midicps, \f3, 72.midicps, \sustain, 0.14, \pan,  0.15]]); // Fmaj
        scoreList.add([barStart + (12 * sixteenth), [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 67.midicps, \f2, 70.midicps, \f3, 74.midicps, \sustain, 0.16, \pan,  0.00]]); // Gm
    };
    if(m == 3) {
        scoreList.add([barStart + (2 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 65.midicps, \f2, 69.midicps, \f3, 72.midicps, \sustain, 0.15, \pan,  0.18]]); // Fmaj
        scoreList.add([barStart + (8 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.22, \pan, -0.18]]); // Em
    };
};

addSawPluckBar = { |scoreList, barStart, barIdx|
    // Crisp E minor / Phrygian trance saw arp (steady pitch, no vibrato)
    var seq = [
        [0,  76, 0.10], [2,  79, 0.09], [3,  83, 0.10],
        [6,  84, 0.10], [8,  83, 0.09], [10, 79, 0.10],
        [12, 77, 0.10], [14, 76, 0.12]
    ];
    if(barIdx.odd) {
        seq = [
            [0,  76, 0.10], [2,  77, 0.09], [4,  79, 0.10],
            [6,  82, 0.11], [9,  79, 0.09], [11, 77, 0.10],
            [14, 76, 0.12]
        ];
    };
    seq.do { |ev|
        var t = barStart + (ev[0] * sixteenth);
        scoreList.add([t, [\s_new, \tranceSawPluck, -1, 0, 0, \out, fxBus, \freq, ev[1].midicps, \sustain, ev[2], \pan, 0.14, \amp, 0.14]]);
    };
};

score = List.new;
score.add([0.0, [\s_new, \segaEcho, 2000, 1, 0, \inBus, fxBus, \out, 0]]);
8.do { |b|
    var start = b * barDur;
    addDrumBar.value(score, start, b);
    addBassBar.value(score, start, b);
    addSawStabBar.value(score, start, b);
    addSawPluckBar.value(score, start, b);
};
score.add([8 * barDur + 0.8, [\c_set, 0, 0]]);

Score(score.asArray).recordNRT(
    outputFilePath: outDir +/+ "stage14_c_trance_saw_stabs.wav",
    headerFormat: "WAV",
    sampleFormat: "int16",
    options: ServerOptions.new.numOutputBusChannels_(2),
    action: { "STAGE 14C TRANCE SAW DONE".postln; 0.exit; }
);
)
