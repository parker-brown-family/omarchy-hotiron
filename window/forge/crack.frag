VARYING float vSd;
VARYING float vFresh;
VARYING float vOn;
VARYING vec2 vP;
void MAIN() {
  if (vOn < 0.5) discard;
  float core = exp(-vSd * vSd * 60.0), halo = exp(-vSd * vSd * 5.0);
  float brk = uBreak * (0.75 + 1.6 * vFresh);
  vec2 q = vP - uC.xy; float r = length(q); float phi = atan(q.y, q.x);
  float ord = mod(1.5707963 - phi + 12.566370, 6.2831853) / 6.2831853;
  float home = uBack.x + uBack.y * ord + 0.03 * min(r, 2.0) + uBack.z;
  float seam = uWeld * step(home, uTime) * (r > uWeldR ? 0.8 : 0.8 * exp(-(uWeldR - r) * 7.0));
  float zip = uWeld * exp(-pow((r - uWeldR) / 0.08, 2.0)) * 2.2;
  float I = brk + seam + zip;
  vec3 col = mix(uWhite.rgb, uHot.rgb, 0.25) * core * (0.55 + 0.8 * vFresh + zip * 0.5) + mix(uAcc.rgb, uHot.rgb, 0.35) * halo * 0.55;
  FRAGCOLOR = vec4(col * I, 1.0);
}
