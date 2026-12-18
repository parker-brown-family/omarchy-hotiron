// One crack of light: VERTEX = (A, side), UV1 = B, COLOR.r = 0 at A and 1 at B, UV0 = (when it starts, how long it takes to run).
VARYING float vSd;
VARYING float vFresh;
VARYING float vOn;
VARYING vec2 vP;
void MAIN() {
  vec2 A = VERTEX.xy, B = UV1; float sd = VERTEX.z, al = COLOR.r, t0 = UV0.x, du = UV0.y;
  float f = uWeld > 0.0 ? 1.0 : clamp((uTime - t0) / max(du, 1e-3), 0.0, 1.0);
  vec2 d = B - A; vec2 n = normalize(vec2(-d.y, d.x));
  vec2 p = A + d * (al * f);
  vP = p; vSd = sd; vOn = step(t0, uTime) + uWeld;
  vFresh = exp(-max(uTime - (t0 + du * al * f), 0.0) * 7.0);
  POSITION = MODELVIEWPROJECTION_MATRIX * vec4(p + n * sd * uW, 0.004, 1.0);
}
