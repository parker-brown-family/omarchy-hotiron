// Hot iron: dull where the tongs hold it, the theme's colour along it, and bright enough to glow at the end being worked.
// at: how much light this side of it shows, and how far along it is.
VARYING vec2 at;
void MAIN() {
    vec3 hot = mix(uAcc.rgb * uAcc.rgb * 0.35, uAcc.rgb * 1.15, smoothstep(0.05, 0.5, at.y));
    hot = mix(hot, uHot.rgb * 1.5, smoothstep(0.4, 1.0, at.y));
    FRAGCOLOR = vec4(mix(uSteel.rgb, hot * (0.75 + 0.25 * uHeat), min(uHeat, 1.0)) * at.x, 1.0);
}
