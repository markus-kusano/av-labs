(
// Stage 15A: Atmospheric Drum & Bass (LTJ Bukem "Demon's Theme" Style, 168 BPM)
// - Rolling chopped jungle breakbeat (kick + snappy snare + ghost snares + jazz ride)
// - Deep warm 808-style sine sub-bass with smooth Lag glides
// - Lush, shimmering stereo atmospheric pads & FM Rhodes chords in cavernous reverb
// Render with: QT_QPA_PLATFORM=offscreen timeout 25 sclang lab_bukem_demons_dnb.scd

var bpm = 168;
var sixteenth = 60.0 / bpm / 4.0; // 0.0892857 s
var barDur = 16 * sixteenth;      // 1.4285714 s
var outDir = "/home/antigravity/av-labs/out";
var verbBus = 16;
var score;
var addBreakBar, addSubBar, addAtmoBar;

// 1. Woody Jungle Breakbeat Kick
SynthDef(\dnbKick, { |out=0, amp=0.52|
    var pEnv = EnvGen.kr(Env([155, 54, 45], [0.016, 0.085], \exp));
    var aEnv = EnvGen.kr(Env.perc(0.001, 0.16, 1, -6), doneAction: 2);
    var thump = HPF.ar(WhiteNoise.ar, 900) * EnvGen.kr(Env.perc(0.001, 0.012)) * 0.22;
    var sig = ((SinOsc.ar(pEnv) * 1.15).tanh + thump) * aEnv * amp;
    Out.ar(out, sig.dup);
}).writeDefFile;

// 2. Crisp Jungle Snare (with ghost-note support via amp/decay)
SynthDef(\dnbSnare, { |out=0, amp=0.36, decay=0.13, pan=(-0.05)|
    var aEnv = EnvGen.kr(Env.perc(0.001, decay, 1, -5), doneAction: 2);
    var body = SinOsc.ar(EnvGen.kr(Env([230, 165], [0.032], \exp))) * 0.45;
    var crack = BPF.ar(WhiteNoise.ar, 2400, 0.55) * 1.15 + (HPF.ar(WhiteNoise.ar, 4500) * 0.35);
    var sig = (body + crack).tanh * aEnv * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

// 3. Rolling Jungle Ride & Ghost Hat
SynthDef(\dnbRide, { |out=0, amp=0.14, decay=0.12, pan=0.22|
    var env = EnvGen.kr(Env.perc(0.002, decay, 1, -5), doneAction: 2);
    var metal = Mix.ar(Pulse.ar([3120, 4680, 6240, 7910], 0.5)) * 0.20;
    var air = HPF.ar(WhiteNoise.ar, 7200) * 0.65;
    var sig = HPF.ar(metal + air, 5200) * env * amp;
    Out.ar(out, Pan2.ar(sig, pan));
}).writeDefFile;

// 4. Deep Round 808 Sub-Bass
SynthDef(\bukemSub, { |out=0, freq=43.65, sustain=0.65, amp=0.46|
    var f = Lag.kr(freq, 0.035);
    var env = EnvGen.kr(Env.linen(0.015, sustain, 0.14, 1, -3), doneAction: 2);
    var sig = SinOsc.ar(f) + (SinOsc.ar(f * 2.0) * 0.10);
    Out.ar(out, (sig * env * amp).dup);
}).writeDefFile;

// 5. Shimmering Atmospheric Pad (detuned minor-9th / maj7th string wash)
SynthDef(\bukemPad, { |out=16, f1=174.61, f2=207.65, f3=261.63, f4=311.13, f5=392.00, sustain=2.4, amp=0.14|
    var freqs = [f1, f2, f3, f4, f5];
    var env = EnvGen.kr(Env.linen(0.45, sustain, 1.1, 1, -2), doneAction: 2);
    var cutoff = LFTri.kr(0.18).range(1100, 2600);
    var voices = freqs.collect { |f|
        Splay.ar([
            Saw.ar(f * 0.995),
            Saw.ar(f * 1.005),
            SinOsc.ar(f) * 0.6
        ], 0.75) * 0.22;
    };
    var filt = LPF.ar(HPF.ar(Mix.ar(voices), 160), cutoff);
    Out.ar(out, filt * env * amp);
}).writeDefFile;

// 6. Dreamy FM Rhodes Chime (Good Looking Records signature!)
SynthDef(\bukemRhodes, { |out=16, f1=349.23, f2=415.30, f3=523.25, f4=622.25, sustain=0.65, amp=0.13|
    var freqs = [f1, f2, f3, f4];
    var env = EnvGen.kr(Env.perc(0.008, sustain + 0.9, 1, -3), doneAction: 2);
    var iEnv = EnvGen.kr(Env([2.4, 0.25], [0.22], \exp));
    var voices = freqs.collect { |f|
        var mod = SinOsc.ar(f * 1.0) * f * iEnv;
        var tine = SinOsc.ar(f * 7.0) * EnvGen.kr(Env.perc(0.001, 0.045)) * 0.14;
        SinOsc.ar(f + mod) + tine;
    };
    var pan = Splay.ar(voices, 0.65);
    Out.ar(out, LPF.ar(pan, 3800) * env * amp);
}).writeDefFile;

// 7. Cavernous Atmospheric Reverb + Stereo Echo Bus
SynthDef(\bukemVerb, { |inBus=16, out=0, dL=0.267857, dR=0.401786|
    var dry = In.ar(inBus, 2);
    var verb = FreeVerb2.ar(dry[0], dry[1], mix: 0.72, room: 0.94, damp: 0.42);
    var delL = DelayN.ar(verb[0], 0.6, dL) * 0.30;
    var delR = DelayN.ar(verb[1], 0.6, dR) * 0.30;
    Out.ar(out, dry * 0.45 + verb + [delR, delL]);
}).writeDefFile;

// --- Pattern Helpers ---
addBreakBar = { |scoreList, barStart, barIdx|
    // Classic rolling 2-step / Amen-inspired jungle break
    var kicks = if(barIdx.even, [0, 10], [0, 6, 10]);
    var mainSnares = [4, 12];
    var ghostSnares = [7, 9, 15];
    if(barIdx % 4 == 3) {
        ghostSnares = [7, 9, 14, 15];
    };

    16.do { |step|
        var t = barStart + (step * sixteenth);
        if(kicks.includes(step)) {
            scoreList.add([t, [\s_new, \dnbKick, -1, 0, 0, \amp, 0.54]]);
        };
        if(mainSnares.includes(step)) {
            scoreList.add([t, [\s_new, \dnbSnare, -1, 0, 0, \amp, 0.36, \decay, 0.14]]);
        };
        if(ghostSnares.includes(step)) {
            scoreList.add([t, [\s_new, \dnbSnare, -1, 0, 0, \amp, 0.13, \decay, 0.065, \pan, 0.08]]);
        };
        // Rolling jazz ride on 8ths + light 16th shuffle
        if(step.even) {
            scoreList.add([t, [\s_new, \dnbRide, -1, 0, 0, \amp, 0.14, \decay, 0.14, \pan, 0.22]]);
        } {
            scoreList.add([t, [\s_new, \dnbRide, -1, 0, 0, \amp, 0.06, \decay, 0.045, \pan, -0.18]]);
        };
    };
};

addSubBar = { |scoreList, barStart, barIdx|
    var m = barIdx % 4;
    if(m == 0) {
        // Fm9 root (F1 -> Ab1)
        scoreList.add([barStart, [\s_new, \bukemSub, -1, 0, 0, \freq, 43.65, \sustain, barDur * 0.60]]);
        scoreList.add([barStart + (10 * sixteenth), [\s_new, \bukemSub, -1, 0, 0, \freq, 51.91, \sustain, barDur * 0.32]]);
    };
    if(m == 1) {
        // Dbmaj7 (Db1 / Db2)
        scoreList.add([barStart, [\s_new, \bukemSub, -1, 0, 0, \freq, 69.30, \sustain, barDur * 0.55]]);
        scoreList.add([barStart + (10 * sixteenth), [\s_new, \bukemSub, -1, 0, 0, \freq, 34.65, \sustain, barDur * 0.34]]);
    };
    if(m == 2) {
        // Bbm9 (Bb1 -> F1)
        scoreList.add([barStart, [\s_new, \bukemSub, -1, 0, 0, \freq, 58.27, \sustain, barDur * 0.60]]);
        scoreList.add([barStart + (10 * sixteenth), [\s_new, \bukemSub, -1, 0, 0, \freq, 43.65, \sustain, barDur * 0.32]]);
    };
    if(m == 3) {
        // C7sus4 -> Eb1 turnaround
        scoreList.add([barStart, [\s_new, \bukemSub, -1, 0, 0, \freq, 65.41, \sustain, barDur * 0.55]]);
        scoreList.add([barStart + (10 * sixteenth), [\s_new, \bukemSub, -1, 0, 0, \freq, 38.89, \sustain, barDur * 0.34]]);
    };
};

addAtmoBar = { |scoreList, barStart, barIdx|
    var m = barIdx % 4;
    if(m == 0) {
        // Fm9 pad + Rhodes chime
        scoreList.add([barStart, [\s_new, \bukemPad, -1, 0, 0, \out, verbBus, \f1, 174.61, \f2, 207.65, \f3, 261.63, \f4, 311.13, \f5, 392.00, \sustain, barDur * 1.6]]);
        scoreList.add([barStart + (0 * sixteenth), [\s_new, \bukemRhodes, -1, 0, 0, \out, verbBus, \f1, 349.23, \f2, 415.30, \f3, 523.25, \f4, 622.25, \sustain, 0.7]]);
        scoreList.add([barStart + (6 * sixteenth), [\s_new, \bukemRhodes, -1, 0, 0, \out, verbBus, \f1, 392.00, \f2, 466.16, \f3, 622.25, \f4, 698.46, \sustain, 0.5]]);
    };
    if(m == 1) {
        scoreList.add([barStart + (10 * sixteenth), [\s_new, \bukemRhodes, -1, 0, 0, \out, verbBus, \f1, 277.18, \f2, 349.23, \f3, 415.30, \f4, 523.25, \sustain, 0.8]]);
    };
    if(m == 2) {
        // Bbm9 pad + Rhodes
        scoreList.add([barStart, [\s_new, \bukemPad, -1, 0, 0, \out, verbBus, \f1, 155.56, \f2, 207.65, \f3, 233.08, \f4, 277.18, \f5, 349.23, \sustain, barDur * 1.6]]);
        scoreList.add([barStart + (2 * sixteenth), [\s_new, \bukemRhodes, -1, 0, 0, \out, verbBus, \f1, 311.13, \f2, 415.30, \f3, 466.16, \f4, 554.37, \sustain, 0.7]]);
    };
    if(m == 3) {
        scoreList.add([barStart + (8 * sixteenth), [\s_new, \bukemRhodes, -1, 0, 0, \out, verbBus, \f1, 261.63, \f2, 349.23, \f3, 392.00, \f4, 466.16, \sustain, 0.8]]);
    };
};

score = List.new;
score.add([0.0, [\s_new, \bukemVerb, 2000, 1, 0, \inBus, verbBus, \out, 0]]);
10.do { |b|
    var start = b * barDur;
    addBreakBar.value(score, start, b);
    addSubBar.value(score, start, b);
    addAtmoBar.value(score, start, b);
};
score.add([10 * barDur + 1.1, [\c_set, 0, 0]]);

Score(score.asArray).recordNRT(
    outputFilePath: outDir +/+ "stage15_a_bukem_dnb.wav",
    headerFormat: "WAV",
    sampleFormat: "int16",
    options: ServerOptions.new.numOutputBusChannels_(2),
    action: { "STAGE 15A BUKEM DNB DONE".postln; 0.exit; }
);
)
