VARYING vec2 vUv;
VARYING vec3 vE;
vec2 wave(vec4 w, vec2 uv, inout float ring) {
  float age = uTime - w.z; if (age < 0.0 || w.w <= 0.0) return uv;
  vec2 d = (uv - w.xy) * vec2(1.6, 1.0); float dist = length(d); float x = dist - age * 2.4;
  float env = exp(-x * x * 140.0) * exp(-age * 3.2) * w.w; ring += env;
  return uv - d / (dist + 1e-4) / vec2(1.6, 1.0) * env * 0.014;
}
void MAIN() {
  float ring = 0.0; vec2 uv = vUv;
  uv = wave(uWave0, uv, ring); uv = wave(uWave1, uv, ring); uv = wave(uWave2, uv, ring); uv = wave(uWave3, uv, ring);
  vec2 st = vec2(uv.x, 1.0 - uv.y);
  vec3 col = mix(texture(mapA, st).rgb, texture(mapB, st).rgb, uMix);
  col += uAcc.rgb * ring * 0.45 + uHot.rgb * ring * ring * 0.3;
  float edge = vE.x, flag = vE.y, side = vE.z;
  if (side > 0.5) { vec3 lit = mix(uAcc.rgb, uHot.rgb, 0.55) * 1.7; col = mix(col * 0.2, lit * (1.0 - edge * 0.6), flag * uSide); }
  else { float g = flag * smoothstep(0.1, 0.0, edge) * uGlow; col += uAcc.rgb * g * 1.5 + uHot.rgb * g * g * 1.3; }
  FRAGCOLOR = vec4(col * uDim, 1.0);
}
