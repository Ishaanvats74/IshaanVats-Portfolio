'use client'
/**
 * Anime power-up aura behind the hero name: domain-warped flames rising from
 * the bottom of the frame, a blue "ki" streak layer and drifting embers.
 * The pointer acts as wind and bends the flame tips. Same GPU budget rules
 * as the rain panel (ShaderCanvas: reduced resolution, offscreen pause,
 * still frame for reduced motion).
 */
import { ShaderCanvas } from './rain-window'

const FLAMES = `#version 300 es
precision highp float;
uniform vec2 R; uniform float T; uniform vec2 M; uniform float L; uniform float H; uniform float S;
out vec4 o;
vec3 hue(vec3 c, float a){ const vec3 k = vec3(.57735); float co = cos(a); return c * co + cross(k, c) * sin(a) + k * dot(k, c) * (1. - co); }
float h(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float n(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + 1.), f.x), f.y);
}
float fbm(vec2 p){ float v = 0., a = .5; for (int i = 0; i < 5; i++) { v += a * n(p); p = p * 2.03 + vec2(1.7, 9.2); a *= .5; } return v; }
void main(){
  vec2 uv = gl_FragCoord.xy / R;
  vec2 p = (gl_FragCoord.xy - .5 * R) / R.y;
  float t = T;
  p.x += M.x * .9 * uv.y;
  vec2 q = vec2(p.x * 2.4, p.y * 1.5 - t * .85);
  float w = fbm(q + fbm(q * 1.4 + vec2(0., -t * .35)));
  float f = clamp(w * 1.3 + (.95 - uv.y * 1.9) - .62, 0., 1.);
  vec3 col = vec3(.55, .03, .05) * smoothstep(.0, .3, f);
  col += vec3(1., .3, .04) * smoothstep(.22, .58, f);
  col += vec3(1., .8, .5) * smoothstep(.7, 1., f) * .7;
  float k = fbm(vec2(p.x * 1.3 + t * .12, p.y * 3.2 - t * 1.5));
  col += vec3(.28, .32, 1.) * pow(smoothstep(.55, .86, k), 3.) * smoothstep(1., .15, uv.y) * .7;
  vec2 g = vec2(p.x * 16., p.y * 16. - t * 2.4); vec2 id = floor(g); vec2 fr = fract(g) - .5;
  float e = h(id);
  float ember = smoothstep(.09, .0, length(fr - (vec2(h(id + 3.), h(id + 7.)) - .5) * .6)) * step(.94, e);
  col += vec3(1., .55, .2) * ember * smoothstep(1., .25, uv.y) * (.6 + .4 * sin(t * 6. + e * 40.));
  col *= .72 * (1. - .4 * length(uv - vec2(.5, .3)));
  // Light theme: invert, so orange fire on black becomes blue fire on white.
  // Theme: rotate the orange fire to the chosen hue, optionally grey, optionally inverted for a white page.
  col = max(hue(col, H), 0.);
  col = mix(vec3(dot(col, vec3(.299, .587, .114))), col, S);
  o = vec4(mix(col, 1. - col, L), 1.);
}`

export function AuraFlames() {
  return <ShaderCanvas fragment={FLAMES} className="aura-flames" quality={0.4} />
}
