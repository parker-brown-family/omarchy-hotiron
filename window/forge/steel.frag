// Steel: what a mirror this colour would show of the room (tools/cast-anvil.mjs), looked up where each point of it faces.
// Qt's own way to reflect a room works one out first, and that held a window drawn without a graphics card for 20 s.
VARYING vec3 part;
void MAIN() {
    vec3 r = reflect(-VIEW_VECTOR, normalize(NORMAL));
    vec2 at = vec2(atan(r.z, r.x) / 6.2831853 + 0.5, 0.5 + asin(clamp(r.y, -1.0, 1.0)) / 3.1415927);
    BASE_COLOR = vec4(tint.rgb, 1.0);
    METALNESS = 1.0;
    ROUGHNESS = rough;
    EMISSIVE_COLOR = textureLod(room, at, 0.0).rgb * tint.rgb;   // the strike's own lights are added to it
    // the hammer, when it is heated: white at the face that strikes, dull red-hot behind it
    float k = heat * smoothstep(-0.20, 0.17, part.x);
    EMISSIVE_COLOR = mix(EMISSIVE_COLOR, uAcc.rgb * uAcc.rgb * 0.9, min(1.0, heat * 0.45 + k * 0.5)) + uWhite.rgb * 1.5 * k * k * k;
}
