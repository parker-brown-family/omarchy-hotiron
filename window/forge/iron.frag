// Hot iron: grey steel at the cold end the tongs hold, then the theme's colour, and bright enough to glow at the hot end.
// at: how much light this side of it shows, and how near the hot end it is.
VARYING vec2 at;
void MAIN() {
    vec3 hot = mix(uAcc.rgb * uAcc.rgb * 0.5, uAcc.rgb * 1.15, smoothstep(0.25, 0.6, at.y));
    hot = mix(hot, uHot.rgb * 1.5, smoothstep(0.5, 1.0, at.y));
    FRAGCOLOR = vec4(mix(uSteel.rgb, hot * (0.75 + 0.25 * uHeat), min(uHeat, 1.0) * smoothstep(0.12, 0.45, at.y)) * at.x, 1.0);
}
