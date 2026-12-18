// The word, torn: eleven bands slid sideways on a tick of 24 a second, the theme's red and accent split either side of a
// white face, slanted, with scanlines and one sheen across. strike.html's glitch(), as a shader.
// Rebuild after a change: /usr/lib/qt6/bin/qsb --glsl "100es,120,150" --hlsl 50 --msl 12 -o glitch.frag.qsb glitch.frag
#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float amp;      // how torn: 0 still, 1 and more on the way in, in a spike, on the way out
    float tick;     // floor(seconds * 24): the bands move only on a tick
    float split;    // the colour split, as a share of the width
    float slide;    // how far a band can slide, as a share of the width
    float skew;     // the slant, as a share of the width per unit of height
    float sheen;    // the sheen's strength, 0 when it is not crossing
    float sheenAt;  // where the sheen is along the diagonal, 0 to 1
    float across;   // the width's share of the diagonal
    float lines;    // scanlines over the height
    vec4 acc;
    vec4 bad;
    vec4 white;
};
layout(binding = 1) uniform sampler2D src;
float hh(float i, float k) { return fract(sin(i * 127.1 + k * 311.7) * 43758.5453); }
void main() {
    vec2 p = qt_TexCoord0;
    float b = floor(p.y * 11.0);
    float off = (hh(tick, b) - 0.5) * 2.0 * slide * amp * (hh(tick + b, 5.0) > 0.45 ? 1.0 : 0.1);
    vec2 uv = vec2(p.x - off + skew * (p.y - 0.5), p.y);
    float r = texture(src, uv + vec2(split, 0.0)).a * 0.85;
    float a = texture(src, uv - vec2(split, 0.0)).a * 0.85;
    float w = texture(src, uv).a;
    vec3 col = min(bad.rgb * r + acc.rgb * a, vec3(1.0));
    float al = min(r + a, 1.0);
    col = col * (1.0 - w) + white.rgb * w; al = al * (1.0 - w) + w;
    float d = p.x * across + p.y * (1.0 - across);
    col += vec3(sheen * w * smoothstep(0.1, 0.0, abs(d - sheenAt)));
    col *= 1.0 - 0.32 * step(0.644, fract(p.y * lines));
    fragColor = vec4(min(col, vec3(al)), al) * qt_Opacity;
}
