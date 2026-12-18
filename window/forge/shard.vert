// A piece of the window's glass. UV1 = (on the edge, a side wall), COLOR.r = this edge is a crack and not the window's own border.
VARYING vec2 vUv;
VARYING vec3 vE;
void MAIN() { vUv = UV0; vE = vec3(UV1.x, COLOR.r, UV1.y); POSITION = MODELVIEWPROJECTION_MATRIX * vec4(VERTEX, 1.0); }
