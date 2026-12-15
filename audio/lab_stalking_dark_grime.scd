(
// Stage 14D: Dark Grime "Art of Stalking" Remix (136 BPM)
// - More buzzy, saturated detuned minor saw stabs
// - Haunting, cavernous reverb droney piano chords (\stalkerDronePiano + \darkVerb)
//   for dark Detroit grime texture underneath the Sega/trance groove
// - Warp portal riser at the end (t=13.85s) synced to Stage 13O's portal jump
// Render with: QT_QPA_PLATFORM=offscreen timeout 25 sclang lab_stalking_dark_grime.scd

var bpm = 136;
var sixteenth = 60.0 / bpm / 4.0; // 0.110294 s
var barDur = 16 * sixteenth;      // 1.764706 s
var outDir = "/home/antigravity/av-labs/out";
var fxBus = 12;
var verbBus = 14;
var score;
var addDrumBar, addBassBar, addSawStabBar, addSawPluckBar, addDronePianoBar;

// 1. Genesis DAC-style Punchy Kick
SynthDef(\segaKick, { |out=0, amp=0.58|
    var pEnv = EnvGen.kr(Env([185, 54, 42], [0.020, 0.11], \exp));
    var aEnv = EnvGen.kr(Env.perc(0.001, 0.22, 1, -6), doneAction: 2);
    var click = HPF.ar(Latch.ar(WhiteNoise.ar, Impulse.ar(14000)), 1400) * EnvGen.kr(Env.perc(0.001, 0.014)) * 0.35;
    var body = (SinOsc.ar(pEnv) * 1.32).tanh + click;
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
SynthDef(\segaHat, { |out=0, amp=0.17, decay=0.04, pan=0.15|
    var env = EnvGen.kr(Env.perc(0.001, decay, 1, -6), doneAction: 2);
    var noise = HPF.ar(Latch.ar(WhiteNoise.ar, Impulse.ar(20000)), 6800);
    var metal = Mix.ar(Pulse.ar([3400, 5100], 0.5)) * 0.18;
    var sig = (noise + metal).round(1/64) * env * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

// 4. YM2612 Slap / Synth FM Bass
SynthDef(\segaFMBass, { |out=0, freq=41.2, ratio=1.0, idxPeak=6.0, sustain=0.12, amp=0.43|
    var aEnv = EnvGen.kr(Env.linen(0.002, sustain, 0.045, 1, -5), doneAction: 2);
    var iEnv = EnvGen.kr(Env([idxPeak, 0.65], [0.085], \exp));
    var mod = SinOscFB.ar(freq * ratio, 0.68) * freq * iEnv;
    var car = SinOsc.ar(freq + mod);
    var sub = SinOsc.ar(freq) * 0.38;
    var sig = ((car + sub) * 1.25).tanh.round(1/256) * aEnv * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

// 5. Extra-Buzzy Detuned Minor Saw Trance Stab (wider detune + sub-saw + tanh/bit-grit)
SynthDef(\tranceSawStab, { |out=12, f1=164.81, f2=196.0, f3=246.94, sustain=0.17, pan=(-0.10), amp=0.20|
    var freqs = [f1, f2, f3];
    var detunes = [-0.015, -0.0055, 0.0055, 0.015];
    var aEnv = EnvGen.kr(Env.perc(0.003, sustain + 0.19, 1, -4), doneAction: 2);
    var fEnv = EnvGen.kr(Env([7800, 1250], [0.16], \exp));
    var voices = freqs.collect { |f|
        var mainSaws = Splay.ar(detunes.collect { |d| Saw.ar(f * (1.0 + d)) }, 0.70) * 0.28;
        var subSaw = Saw.ar(f * 0.5) * 0.14;
        mainSaws + subSaw.dup;
    };
    var mix = Mix.ar(voices);
    var filt = RLPF.ar(HPF.ar(mix, 165), fEnv, 0.44);
    var buzz = (filt * 1.65).tanh.round(1/96);
    Out.ar(out, Balance2.ar(buzz[0], buzz[1], pan) * aEnv * amp);
}).writeDefFile;

// 6. Buzzy Trance Saw Pluck (steady pitch, lightly saturated)
SynthDef(\tranceSawPluck, { |out=12, freq=659.25, sustain=0.12, pan=0.14, amp=0.13|
    var detunes = [-0.010, 0.0, 0.010];
    var aEnv = EnvGen.kr(Env.perc(0.003, sustain + 0.11, 1, -5), doneAction: 2);
    var fEnv = EnvGen.kr(Env([6800, 1450], [0.11], \exp));
    var saw = Splay.ar(detunes.collect { |d| Saw.ar(freq * (1.0 + d)) }, 0.45);
    var filt = (RLPF.ar(HPF.ar(saw, 220), fEnv, 0.52) * 1.35).tanh;
    Out.ar(out, Balance2.ar(filt[0], filt[1], pan) * aEnv * amp);
}).writeDefFile;

// 7. Dark Grime "Art of Stalking" Reverb Droney Piano Chord
SynthDef(\stalkerDronePiano, { |out=14, f1=164.81, f2=196.0, f3=233.08, sustain=1.2, amp=0.22|
    var freqs = [f1, f2, f3];
    var aEnv = EnvGen.kr(Env.linen(0.008, sustain, 1.4, 1, -3), doneAction: 2);
    var hammerEnv = EnvGen.kr(Env.perc(0.002, 0.16, 1, -5));
    var voices = freqs.collect { |f, idx|
        // Piano hammer ping + dark detuned string-body + moody sub-octave
        var hammer = Mix.ar(SinOsc.ar(f * [1.0, 2.005, 3.01, 4.02]) * [0.5, 0.35, 0.2, 0.12]) * hammerEnv;
        var drone = Mix.ar([
            Pulse.ar(f * 0.996, 0.42),
            Saw.ar(f * 1.004),
            SinOsc.ar(f * 0.5) * 0.45
        ]) * 0.35;
        LPF.ar(hammer + drone, 1180);
    };
    var spread = Splay.ar(voices, 0.65);
    var grime = (spread * 1.35).tanh;
    Out.ar(out, grime * aEnv * amp);
}).writeDefFile;

// 8. Warp Portal Transition Riser (plays at end when Mr. Teehee leaps into portal)
SynthDef(\warpRiser, { |out=0, dur=1.05, amp=0.24|
    var env = EnvGen.kr(Env([0.001, 1.0, 0.001], [dur * 0.88, dur * 0.12], [\exp, \lin]), doneAction: 2);
    var freq = EnvGen.kr(Env([220, 1760], [dur], \exp));
    var sig = Splay.ar(Saw.ar(freq * [0.99, 1.0, 1.01, 1.5]), 0.8);
    var noise = BPF.ar(WhiteNoise.ar, freq * 1.2, 0.35) * 0.6;
    Out.ar(out, LPF.ar(sig + noise.dup, 5500) * env * amp);
}).writeDefFile;

// 9. Stereo Echo Bus (for stabs & pluck)
SynthDef(\segaEcho, { |inBus=12, out=0, dL=0.220588, dR=0.330882, fb=0.40, wet=0.40|
    var dry = In.ar(inBus, 2);
    var fbSig = LocalIn.ar(2);
    var delL = DelayN.ar(dry[0] + (fbSig[1] * fb), 0.6, dL);
    var delR = DelayN.ar(dry[1] + (fbSig[0] * fb), 0.6, dR);
    var damped = LPF.ar([delL, delR], 4000);
    LocalOut.ar(damped);
    Out.ar(out, dry + (damped * wet));
}).writeDefFile;

// 10. Cavernous Dark Reverb Drone Bus (for droney piano)
SynthDef(\darkVerb, { |inBus=14, out=0|
    var dry = In.ar(inBus, 2);
    var verb = FreeVerb2.ar(dry[0], dry[1], mix: 0.78, room: 0.93, damp: 0.65);
    Out.ar(out, LPF.ar(HPF.ar(verb, 95), 2200));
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
            scoreList.add([t, [\s_new, \segaHat, -1, 0, 0, \amp, 0.18, \decay, 0.095, \pan, 0.18]]);
        } {
            scoreList.add([t, [\s_new, \segaHat, -1, 0, 0, \amp, 0.10, \decay, 0.032, \pan, -0.12]]);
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
        scoreList.add([t, [\s_new, \segaFMBass, -1, 0, 0, \freq, notes[step], \ratio, 1.0, \idxPeak, 6.0, \sustain, sus, \amp, 0.42]]);
    };
};

addSawStabBar = { |scoreList, barStart, barIdx|
    var m = barIdx % 4;
    if(m == 0) {
        scoreList.add([barStart + (0 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.18, \pan, -0.15]]);
        scoreList.add([barStart + (6 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.14, \pan,  0.15]]);
        scoreList.add([barStart + (11 * sixteenth), [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 65.midicps, \f2, 69.midicps, \f3, 72.midicps, \sustain, 0.16, \pan, -0.10]]);
    };
    if(m == 1) {
        scoreList.add([barStart + (3 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 70.midicps, \sustain, 0.16, \pan,  0.20]]);
        scoreList.add([barStart + (10 * sixteenth), [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 62.midicps, \f2, 65.midicps, \f3, 69.midicps, \sustain, 0.18, \pan, -0.20]]);
    };
    if(m == 2) {
        scoreList.add([barStart + (0 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.18, \pan, -0.15]]);
        scoreList.add([barStart + (6 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 65.midicps, \f2, 69.midicps, \f3, 72.midicps, \sustain, 0.14, \pan,  0.15]]);
        scoreList.add([barStart + (12 * sixteenth), [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 67.midicps, \f2, 70.midicps, \f3, 74.midicps, \sustain, 0.16, \pan,  0.00]]);
    };
    if(m == 3) {
        scoreList.add([barStart + (2 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 65.midicps, \f2, 69.midicps, \f3, 72.midicps, \sustain, 0.15, \pan,  0.18]]);
        scoreList.add([barStart + (8 * sixteenth),  [\s_new, \tranceSawStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.22, \pan, -0.18]]);
    };
};

addSawPluckBar = { |scoreList, barStart, barIdx|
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
        scoreList.add([t, [\s_new, \tranceSawPluck, -1, 0, 0, \out, fxBus, \freq, ev[1].midicps, \sustain, ev[2], \pan, 0.14, \amp, 0.13]]);
    };
};

addDronePianoBar = { |scoreList, barStart, barIdx|
    // Long, brooding E Phrygian / diminished Detroit piano drones in dark reverb
    var m = barIdx % 2;
    if(m == 0) {
        // E2 + G2 + Bb2 (dark diminished/minor drone)
        scoreList.add([barStart, [\s_new, \stalkerDronePiano, -1, 0, 0, \out, verbBus, \f1, 40.midicps, \f2, 43.midicps, \f3, 46.midicps, \sustain, barDur * 0.9, \amp, 0.24]]);
    } {
        // F2 + A2 + C3 -> E2 + B2 + F3 tension
        scoreList.add([barStart, [\s_new, \stalkerDronePiano, -1, 0, 0, \out, verbBus, \f1, 41.midicps, \f2, 45.midicps, \f3, 48.midicps, \sustain, barDur * 0.45, \amp, 0.23]]);
        scoreList.add([barStart + (8 * sixteenth), [\s_new, \stalkerDronePiano, -1, 0, 0, \out, verbBus, \f1, 40.midicps, \f2, 46.midicps, \f3, 53.midicps, \sustain, barDur * 0.45, \amp, 0.23]]);
    };
};

score = List.new;
score.add([0.0, [\s_new, \segaEcho, 2000, 1, 0, \inBus, fxBus, \out, 0]]);
score.add([0.0, [\s_new, \darkVerb, 2001, 1, 0, \inBus, verbBus, \out, 0]]);
8.do { |b|
    var start = b * barDur;
    addDrumBar.value(score, start, b);
    addBassBar.value(score, start, b);
    addSawStabBar.value(score, start, b);
    addSawPluckBar.value(score, start, b);
    addDronePianoBar.value(score, start, b);
};
// Portal warp riser synced to Mr. Teehee's leap into the Warp Portal!
score.add([13.85, [\s_new, \warpRiser, -1, 0, 0, \dur, 1.05, \amp, 0.24]]);
score.add([8 * barDur + 0.8, [\c_set, 0, 0]]);

Score(score.asArray).recordNRT(
    outputFilePath: outDir +/+ "stage14_d_dark_grime.wav",
    headerFormat: "WAV",
    sampleFormat: "int16",
    options: ServerOptions.new.numOutputBusChannels_(2),
    action: { "STAGE 14D DARK GRIME DONE".postln; 0.exit; }
);
)
