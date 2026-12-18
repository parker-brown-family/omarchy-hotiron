// The whole window, exactly as it is: the first and last frames of the strike.
VARYING vec2 vUv;
void MAIN() { FRAGCOLOR = vec4(texture(map, vec2(vUv.x, 1.0 - vUv.y)).rgb * uDim, 1.0); }
