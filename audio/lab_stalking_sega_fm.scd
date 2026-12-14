(
// Stage 14: Sega Genesis / Mega Drive (YM2612 FM + DAC) Style Remix of
// Suburban Knight's "The Art of Stalking" for the Sonic 2 Half-Pipe (136 BPM)
// Render with: QT_QPA_PLATFORM=offscreen timeout 20 sclang lab_stalking_sega_fm.scd

var bpm = 136;
var sixteenth = 60.0 / bpm / 4.0; // 0.110294 s
var barDur = 16 * sixteenth;      // 1.764706 s
var outDir = "/home/antigravity/av-labs/out";
var fxBus = 12;
var scoreA, scoreB;
var addDrumBar, addBassBar, addStabBar, addLeadBar;

// 1. Genesis DAC-style Punchy Kick (tight pitch drop + subtle 8-bit sample-rate/bit grit)
SynthDef(\segaKick, { |out=0, amp=0.58|
    var pEnv = EnvGen.kr(Env([185, 54, 42], [0.020, 0.11], \exp));
    var aEnv = EnvGen.kr(Env.perc(0.001, 0.22, 1, -6), doneAction: 2);
    var click = HPF.ar(Latch.ar(WhiteNoise.ar, Impulse.ar(14000)), 1400) * EnvGen.kr(Env.perc(0.001, 0.014)) * 0.35;
    var body = (SinOsc.ar(pEnv) * 1.25).tanh + click;
    var dac = Latch.ar(body, Impulse.ar(22050)).round(1/64);
    Out.ar(out, (dac * aEnv * amp).dup);
}).writeDefFile;

// 2. Genesis DAC Snare / Clap (pitched body + sample-held noise burst)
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

// 4. YM2612 Slap / Synth FM Bass (SinOscFB self-feedback modulator -> carrier)
SynthDef(\segaFMBass, { |out=0, freq=41.2, ratio=1.0, idxPeak=5.8, sustain=0.12, amp=0.44|
    var aEnv = EnvGen.kr(Env.linen(0.002, sustain, 0.045, 1, -5), doneAction: 2);
    var iEnv = EnvGen.kr(Env([idxPeak, 0.65], [0.085], \exp));
    var mod = SinOscFB.ar(freq * ratio, 0.65) * freq * iEnv;
    var car = SinOsc.ar(freq + mod);
    var sub = SinOsc.ar(freq) * 0.35;
    var sig = ((car + sub) * 1.2).tanh.round(1/256) * aEnv * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

// 5. Eerie "Art of Stalking" FM Brass/String Stab (detuned 2-op FM chord voice)
SynthDef(\segaStalkerStab, { |out=12, f1=164.81, f2=196.0, f3=246.94, sustain=0.22, pan=(-0.15), amp=0.18|
    var freqs = [f1, f2, f3];
    var aEnv = EnvGen.kr(Env.linen(0.015, sustain, 0.18, 1, -4), doneAction: 2);
    var iEnv = EnvGen.kr(Env([4.2, 1.2], [0.16], \exp));
    var voices = freqs.collect { |f, idx|
        var det = (idx - 1) * 0.003;
        var mod = SinOscFB.ar(f * 2.0 * (1 + det), 0.45) * f * iEnv;
        SinOsc.ar(f * (1 - det) + mod);
    };
    var mix = Splay.ar(voices, 0.55);
    var filt = RLPF.ar(mix, EnvGen.kr(Env([4200, 1400], [0.22], \exp)), 0.45);
    Out.ar(out, Balance2.ar(filt[0], filt[1], pan) * aEnv * amp);
}).writeDefFile;

// 6. Sonic 2 Special Stage FM Lead (bright 3:1 FM + vibrato + Lag glide)
SynthDef(\segaFMLead, { |out=12, freq=659.25, glide=0.025, sustain=0.14, pan=0.18, amp=0.20|
    var f = Lag.kr(freq, glide);
    var vib = SinOsc.kr(6.2).range(0.994, 1.006);
    var fv = f * vib;
    var aEnv = EnvGen.kr(Env.linen(0.004, sustain, 0.09, 1, -4), doneAction: 2);
    var iEnv = EnvGen.kr(Env([3.8, 0.9], [0.12], \exp));
    var mod = SinOscFB.ar(fv * 3.0, 0.35) * fv * iEnv;
    var car = SinOsc.ar(fv + mod);
    Out.ar(out, Pan2.ar(car * aEnv * amp, pan));
}).writeDefFile;

// 7. Crisp Stereo Genesis Echo Bus
SynthDef(\segaEcho, { |inBus=12, out=0, dL=0.220588, dR=0.330882, fb=0.38, wet=0.40|
    var dry = In.ar(inBus, 2);
    var fbSig = LocalIn.ar(2);
    var delL = DelayN.ar(dry[0] + (fbSig[1] * fb), 0.6, dL);
    var delR = DelayN.ar(dry[1] + (fbSig[0] * fb), 0.6, dR);
    var damped = LPF.ar([delL, delR], 3600);
    LocalOut.ar(damped);
    Out.ar(out, dry + (damped * wet));
}).writeDefFile;

// --- Pattern Helpers ---
addDrumBar = { |scoreList, barStart, barIdx|
    16.do { |step|
        var t = barStart + (step * sixteenth);
        // Driving 4-on-the-floor kick + syncopated Sega turnaround
        if([0, 4, 8, 12].includes(step)) {
            scoreList.add([t, [\s_new, \segaKick, -1, 0, 0, \amp, 0.58]]);
        };
        if(barIdx.odd && [14].includes(step)) {
            scoreList.add([t, [\s_new, \segaKick, -1, 0, 0, \amp, 0.38]]);
        };
        // Snare on 2 & 4 + energetic 16th fill on bar 4/8
        if([4, 12].includes(step)) {
            scoreList.add([t, [\s_new, \segaSnare, -1, 0, 0, \amp, 0.36]]);
        };
        if((barIdx % 4 == 3) && [13, 14, 15].includes(step)) {
            scoreList.add([t, [\s_new, \segaSnare, -1, 0, 0, \amp, 0.22 + (step - 13) * 0.06]]);
        };
        // Relentless 909/Genesis 16th hats with open accent on offbeats
        if([2, 6, 10, 14].includes(step)) {
            scoreList.add([t, [\s_new, \segaHat, -1, 0, 0, \amp, 0.20, \decay, 0.095, \pan, 0.18]]);
        } {
            scoreList.add([t, [\s_new, \segaHat, -1, 0, 0, \amp, 0.11, \decay, 0.032, \pan, -0.12]]);
        };
    };
};

addBassBar = { |scoreList, barStart, barIdx|
    // Driving E Phrygian / Minor "Art of Stalking" FM slap bassline
    var notes = [
        41.20, 82.41, 41.20, 41.20,  // E1, E2, E1, E1
        49.00, 98.00, 43.65, 87.31,  // G1, G2, F1, F2 (Phrygian stalker tension!)
        41.20, 82.41, 41.20, 55.00,  // E1, E2, E1, A1
        61.74, 49.00, 43.65, 82.41   // B1, G1, F1, E2
    ];
    if(barIdx.odd) {
        notes[12] = 65.41; // C2
        notes[14] = 58.27; // Bb1 / tritone tension
    };
    16.do { |step|
        var t = barStart + (step * sixteenth);
        var sus = if(step.even, 0.08, 0.06);
        scoreList.add([t, [\s_new, \segaFMBass, -1, 0, 0, \freq, notes[step], \ratio, 1.0, \idxPeak, 5.8, \sustain, sus, \amp, 0.42]]);
    };
};

addStabBar = { |scoreList, barStart, barIdx|
    // Syncopated minor/diminished "Art of Stalking" FM brass stabs
    var m = barIdx % 4;
    if(m == 0) {
        scoreList.add([barStart + (0 * sixteenth),  [\s_new, \segaStalkerStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.25, \pan, -0.2]]); // Em
        scoreList.add([barStart + (6 * sixteenth),  [\s_new, \segaStalkerStab, -1, 0, 0, \out, fxBus, \f1, 65.midicps, \f2, 69.midicps, \f3, 72.midicps, \sustain, 0.18, \pan,  0.2]]); // Fmaj (Phrygian!)
        scoreList.add([barStart + (11 * sixteenth), [\s_new, \segaStalkerStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.20, \pan, -0.15]]); // Em
    };
    if(m == 1) {
        scoreList.add([barStart + (3 * sixteenth),  [\s_new, \segaStalkerStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 70.midicps, \f3, 73.midicps, \sustain, 0.22, \pan,  0.25]]); // Edim7 stalker chord
        scoreList.add([barStart + (10 * sixteenth), [\s_new, \segaStalkerStab, -1, 0, 0, \out, fxBus, \f1, 62.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.26, \pan, -0.25]]); // G/D
    };
    if(m == 2) {
        scoreList.add([barStart + (0 * sixteenth),  [\s_new, \segaStalkerStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 67.midicps, \f3, 71.midicps, \sustain, 0.25, \pan, -0.2]]);
        scoreList.add([barStart + (6 * sixteenth),  [\s_new, \segaStalkerStab, -1, 0, 0, \out, fxBus, \f1, 65.midicps, \f2, 69.midicps, \f3, 72.midicps, \sustain, 0.18, \pan,  0.2]]);
        scoreList.add([barStart + (12 * sixteenth), [\s_new, \segaStalkerStab, -1, 0, 0, \out, fxBus, \f1, 67.midicps, \f2, 71.midicps, \f3, 74.midicps, \sustain, 0.20, \pan,  0.0]]);
    };
    if(m == 3) {
        scoreList.add([barStart + (2 * sixteenth),  [\s_new, \segaStalkerStab, -1, 0, 0, \out, fxBus, \f1, 65.midicps, \f2, 69.midicps, \f3, 72.midicps, \sustain, 0.20, \pan,  0.2]]);
        scoreList.add([barStart + (8 * sixteenth),  [\s_new, \segaStalkerStab, -1, 0, 0, \out, fxBus, \f1, 64.midicps, \f2, 70.midicps, \f3, 73.midicps, \sustain, 0.30, \pan, -0.2]]);
    };
};

addLeadBar = { |scoreList, barStart, barIdx|
    // Energetic Sega Special Stage FM arpeggio/melody in E Phrygian/Minor
    var seq = [
        [0,  76, 0.12], [2,  79, 0.10], [3,  83, 0.12],
        [6,  84, 0.12], [8,  83, 0.10], [10, 79, 0.12],
        [12, 77, 0.12], [14, 76, 0.14]
    ];
    if(barIdx.odd) {
        seq = [
            [0,  76, 0.12], [2,  77, 0.10], [4,  79, 0.12],
            [6,  82, 0.14], [9,  79, 0.10], [11, 77, 0.12],
            [14, 76, 0.16]
        ];
    };
    seq.do { |ev|
        var t = barStart + (ev[0] * sixteenth);
        scoreList.add([t, [\s_new, \segaFMLead, -1, 0, 0, \out, fxBus, \freq, ev[1].midicps, \sustain, ev[2], \pan, 0.18, \amp, 0.19]]);
    };
};

// --- Score A: 4 bars Sega Drums + YM2612 FM Slap Bass ---
scoreA = List.new;
4.do { |b|
    var start = b * barDur;
    addDrumBar.value(scoreA, start, b);
    addBassBar.value(scoreA, start, b);
};
scoreA.add([4 * barDur + 0.3, [\c_set, 0, 0]]);

// --- Score B: 8 bars Full Sega "Art of Stalking" Remix (14.12s + echo tail) ---
scoreB = List.new;
scoreB.add([0.0, [\s_new, \segaEcho, 2000, 1, 0, \inBus, fxBus, \out, 0]]);
8.do { |b|
    var start = b * barDur;
    addDrumBar.value(scoreB, start, b);
    addBassBar.value(scoreB, start, b);
    addStabBar.value(scoreB, start, b);
    addLeadBar.value(scoreB, start, b);
};
scoreB.add([8 * barDur + 0.8, [\c_set, 0, 0]]);

Score(scoreA.asArray).recordNRT(
    outputFilePath: outDir +/+ "stage14_a_sega_drums_bass.wav",
    headerFormat: "WAV",
    sampleFormat: "int16",
    options: ServerOptions.new.numOutputBusChannels_(2),
    action: {
        "STAGE 14A DONE".postln;
        Score(scoreB.asArray).recordNRT(
            outputFilePath: outDir +/+ "stage14_b_stalking_sega_full.wav",
            headerFormat: "WAV",
            sampleFormat: "int16",
            options: ServerOptions.new.numOutputBusChannels_(2),
            action: { "STAGE 14B DONE".postln; 0.exit; }
        );
    }
);
)
