#version 330

uniform vec2 u_resolution;
uniform float u_time;
uniform float u_beat;
uniform float u_low;   // Kick + sub-bass envelope (0..1)
uniform float u_mid;   // Pad + rimshot envelope (0..1)
uniform float u_high;  // FM & resonant blurb envelope (0..1)

out vec4 fragColor;

// 2D rotation matrix
mat2 rot(float a) {
    float c = cos(a), s = sin(a);
    return mat2(c, -s, s, c);
}

// Signed Distance Field: Infinite ribbed sci-fi tunnel + floating central rings
float mapScene(vec3 p, out float ringGlow) {
    // Subtle camera sway synced to beat
    p.x += sin(p.z * 0.25 + u_beat * 0.5) * 0.35;
    p.y += cos(p.z * 0.20 - u_beat * 0.4) * 0.25;

    // Twist tunnel slightly with high-frequency FM blurb energy
    p.xy *= rot(p.z * 0.08 + u_high * 0.45);

    // Octagonal/cylindrical tunnel radius pulsing with kick (u_low)
    float angle = atan(p.y, p.x);
    float ribs = cos(angle * 8.0) * (0.08 + 0.06 * u_low);
    float tunnelR = 1.65 + ribs - 0.18 * u_low;
    float dTunnel = tunnelR - length(p.xy);

    // Domain repetition along Z for repeating energy rings
    vec3 q = p;
    q.z = mod(q.z, 1.8) - 0.9;
    float dRing = length(vec2(length(q.xy) - (1.15 - 0.15 * u_low), q.z)) - 0.035;

    ringGlow = exp(-abs(dRing) * 14.0);
    return min(dTunnel, dRing);
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / u_resolution.y;

    // Camera setup flying forward along +Z
    vec3 ro = vec3(0.0, 0.0, u_time * 3.2 + u_low * 0.25);
    vec3 rd = normalize(vec3(uv, 1.15 - 0.15 * u_low));

    // Raymarch loop (48 steps — fast & crisp for software EGL)
    float t = 0.0;
    float ringAcc = 0.0;
    float d = 0.0;
    vec3 p = ro;

    for (int i = 0; i < 48; i++) {
        p = ro + rd * t;
        float rg = 0.0;
        d = mapScene(p, rg);
        ringAcc += rg * 0.055;
        if (d < 0.005 || t > 24.0) break;
        t += d * 0.75;
    }

    // Visual "FM synthesis" / domain-warped plasma on tunnel surface
    float angle = atan(p.y, p.x);
    float warp = sin(p.z * 1.4 + u_time * 2.0) * (0.5 + 1.8 * u_high);
    float grid = abs(sin(angle * 8.0 + warp)) * abs(sin(p.z * 2.5 - u_beat * 1.5));
    float surfaceLine = smoothstep(0.18, 0.02, grid);

    // Detroit / B12 Color Palette: deep cobalt -> cyan -> electric magenta/amber on blurbs
    vec3 colBg    = vec3(0.02, 0.035, 0.09);
    vec3 colCyan  = vec3(0.05, 0.78, 0.95);
    vec3 colBlurb = vec3(1.0, 0.28, 0.58);
    vec3 colGold  = vec3(1.0, 0.82, 0.35);

    float fog = exp(-t * 0.11);
    vec3 wallCol = mix(colBg, colCyan * (0.5 + u_mid * 0.9), surfaceLine * 0.85);
    wallCol += colBlurb * surfaceLine * u_high * 1.4;

    // Combine tunnel walls + accumulated ring glow + distant horizon core
    vec3 col = mix(colBg, wallCol, fog);
    col += mix(colCyan, colGold, u_high) * ringAcc * (0.6 + 1.1 * u_low);

    // Subtle center core glow pulsing with kick
    float core = exp(-length(uv) * (3.8 - 1.2 * u_low));
    col += mix(colCyan, colBlurb, u_high) * core * 0.45;

    // Classic 90s CRT scanlines + vignette
    float scan = 0.92 + 0.08 * sin(gl_FragCoord.y * 1.5);
    float vig = 1.0 - 0.35 * dot(uv, uv);
    col *= scan * vig;

    // Tone-map & gamma
    col = col / (1.0 + col);
    col = pow(col, vec3(0.4545));

    fragColor = vec4(col, 1.0);
}
