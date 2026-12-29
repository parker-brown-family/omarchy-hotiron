// Steel: what a mirror this colour would show of the room (tools/cast-anvil.mjs), looked up where each point of it faces.
// Qt's own way to reflect a room works one out first, and that held a window drawn without a graphics card for 20 s.
void MAIN() {
    vec3 r = reflect(-VIEW_VECTOR, normalize(NORMAL));
    vec2 at = vec2(atan(r.z, r.x) / 6.2831853 + 0.5, 0.5 + asin(clamp(r.y, -1.0, 1.0)) / 3.1415927);
    BASE_COLOR = vec4(tint.rgb, 1.0);
    METALNESS = 1.0;
    ROUGHNESS = rough;
    EMISSIVE_COLOR = textureLod(room, at, 0.0).rgb * tint.rgb;   // the strike's own lights are added to it
}
