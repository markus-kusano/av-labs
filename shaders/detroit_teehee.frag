#version 330

uniform vec2 u_resolution;
uniform float u_time;
uniform float u_beat;
uniform float u_low;        // Kick + sub-bass envelope (0..1)
uniform float u_mid;        // Pad + rimshot envelope (0..1)
uniform float u_high;       // FM & resonant blurb envelope (0..1)
uniform sampler2D u_tex;    // bern-smalllest.png (RGBA)
uniform float u_tex_aspect; // width / height (135 / 156)

out vec4 fragColor;

mat2 rot(float a) {
    float c = cos(a), s = sin(a);
    return mat2(c, -s, s, c);
}

// Helper: sample texture safely with clamp-to-transparent-border
vec4 sampleFace(vec2 uv) {
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) {
        return vec4(0.0);
    }
    return texture(u_tex, uv);
}

// Signed Distance Field: Ribbed sci-fi tunnel + repeating rings
float mapScene(vec3 p, out float ringGlow) {
    p.x += sin(p.z * 0.25 + u_beat * 0.5) * 0.30;
    p.y += cos(p.z * 0.20 - u_beat * 0.4) * 0.22;
    p.xy *= rot(p.z * 0.07 + u_high * 0.40);

    float angle = atan(p.y, p.x);
    float ribs = cos(angle * 8.0) * (0.07 + 0.05 * u_low);
    float tunnelR = 1.75 + ribs - 0.16 * u_low;
    float dTunnel = tunnelR - length(p.xy);

    vec3 q = p;
    q.z = mod(q.z, 1.8) - 0.9;
    float dRing = length(vec2(length(q.xy) - (1.25 - 0.14 * u_low), q.z)) - 0.032;

    ringGlow = exp(-abs(dRing) * 14.0);
    return min(dTunnel, dRing);
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / u_resolution.y;

    // ---------------------------------------------------------
    // 1. RAYMARCHED TUNNEL + BEAT-SYNCED KALEIDOSCOPE WALLS
    // ---------------------------------------------------------
    vec3 ro = vec3(0.0, 0.0, u_time * 3.0 + u_low * 0.22);
    vec3 rd = normalize(vec3(uv, 1.15 - 0.12 * u_low));

    float t = 0.0;
    float ringAcc = 0.0;
    float d = 0.0;
    vec3 p = ro;

    for (int i = 0; i < 44; i++) {
        p = ro + rd * t;
        float rg = 0.0;
        d = mapScene(p, rg);
        ringAcc += rg * 0.05;
        if (d < 0.006 || t > 22.0) break;
        t += d * 0.78;
    }

    // Kaleidoscope polar fold on tunnel walls (6-fold symmetry spinning with u_beat)
    float angle = atan(p.y, p.x) + u_beat * 0.22;
    float sector = 3.14159265 / 3.0;
    float kAngle = abs(mod(angle, sector) - sector * 0.5);
    vec2 kaleidUV = vec2(kAngle / (sector * 0.5), fract(p.z * 0.35 - u_time * 0.3));
    vec4 kaleidTex = texture(u_tex, kaleidUV);

    vec3 colBg    = vec3(0.02, 0.035, 0.09);
    vec3 colCyan  = vec3(0.05, 0.78, 0.95);
    vec3 colBlurb = vec3(1.0, 0.28, 0.58);
    vec3 colGold  = vec3(1.0, 0.82, 0.35);

    float fog = exp(-t * 0.11);
    vec3 wallTint = mix(colCyan, colBlurb, u_high);
    vec3 wallCol = mix(colBg, kaleidTex.rgb * wallTint * (0.75 + u_mid * 0.9), kaleidTex.a * 0.75);

    // Add procedural grid lines over kaleidoscope walls
    float grid = abs(sin(kAngle * 12.0)) * abs(sin(p.z * 2.4 - u_beat * 1.5));
    float surfaceLine = smoothstep(0.16, 0.02, grid);
    wallCol += wallTint * surfaceLine * (0.45 + 0.8 * u_high);

    vec3 col = mix(colBg, wallCol, fog);
    col += mix(colCyan, colGold, u_high) * ringAcc * (0.55 + 1.0 * u_low);

    // ---------------------------------------------------------
    // 2. RUTT-ETRA SCANLINE DISPLACEMENT (LUMINANCE -> Y-WAVE)
    // ---------------------------------------------------------
    float ruttScale = 0.85;
    vec2 ruttUV = vec2(0.5 + uv.x / (ruttScale * u_tex_aspect), 0.5 - uv.y / ruttScale);
    if (ruttUV.x > 0.0 && ruttUV.x < 1.0 && ruttUV.y > 0.0 && ruttUV.y < 1.0) {
        vec4 rTex = texture(u_tex, ruttUV);
        float lum = dot(rTex.rgb, vec3(0.299, 0.587, 0.114)) * rTex.a;
        // Displace horizontal scanlines vertically by luminance + bass ripple
        float disp = lum * (0.06 + 0.09 * u_low) + sin(uv.x * 16.0 + u_time * 5.0) * 0.008 * u_low;
        float lineWave = abs(sin((uv.y + disp) * 140.0));
        float scanGlow = smoothstep(0.35, 0.95, lineWave) * rTex.a;
        col += mix(colCyan, colBlurb, lum) * scanGlow * (0.28 + 0.45 * u_low);
    }

    // ---------------------------------------------------------
    // 3. TUNNEL CENTERPIECE + CHROMATIC ABERRATION & FM WARP
    // ---------------------------------------------------------
    float faceScale = 0.56 + 0.13 * u_low;
    vec2 centered = uv;
    // Gentle beat-locked tilt
    centered *= rot(sin(u_beat * 0.5 * 3.14159265) * 0.08);
    // Sine-wave horizontal warp on FM blurbs (u_high)
    centered.x += sin(centered.y * 24.0 + u_time * 18.0) * 0.018 * u_high;

    vec2 faceUV = vec2(
        0.5 + centered.x / (faceScale * u_tex_aspect),
        0.5 - centered.y / faceScale
    );

    // RGB Chromatic Aberration split driven by FM blurbs (u_high) + subtle kick
    float caShift = 0.006 + 0.032 * u_high;
    vec4 sR = sampleFace(faceUV + vec2(caShift, 0.0));
    vec4 sG = sampleFace(faceUV);
    vec4 sB = sampleFace(faceUV - vec2(caShift, 0.0));

    float faceAlpha = max(sG.a, max(sR.a, sB.a) * 0.65);
    vec3 faceCol = vec3(sR.r, sG.g, sB.b);

    // Subtle holographic rim/glow when blurbs or kick hit
    faceCol += mix(colCyan, colBlurb, u_high) * (0.15 * u_low + 0.25 * u_high) * faceAlpha;

    // Composite centerpiece cleanly over tunnel + Rutt-Etra layer
    col = mix(col, faceCol, faceAlpha * 0.92);

    // Classic 90s CRT scanlines + vignette
    float scan = 0.93 + 0.07 * sin(gl_FragCoord.y * 1.5);
    float vig = 1.0 - 0.32 * dot(uv, uv);
    col *= scan * vig;

    // Tone-map & gamma
    col = col / (1.0 + col);
    col = pow(col, vec3(0.4545));

    fragColor = vec4(col, 1.0);
}
