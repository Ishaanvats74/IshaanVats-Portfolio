'use client'
/**
 * Lighter sibling of the hero aura: a low flame line along the bottom edge,
 * rising embers and faint horizontal "ki" streaks. Used behind page headings,
 * the menu overlay and the footer. Same ShaderCanvas budget rules
 * (reduced resolution, offscreen pause, still frame for reduced motion).
 */
import { ShaderCanvas } from './rain-window'

const EMBERS = `#version 300 es
precision highp float;
uniform vec2 R; uniform float T; uniform vec2 M; uniform float L; uniform float H; uniform float S;
out vec4 o;
vec3 hue(vec3 c, float a){ const vec3 k = vec3(.57735); float co = cos(a); return c * co + cross(k, c) * sin(a) + k * dot(k, c) * (1. - co); }
float h(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float n(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + 1.), f.x), f.y);
}
float fbm(vec2 p){ float v = 0., a = .5; for (int i = 0; i < 4; i++) { v += a * n(p); p = p * 2.02 + 3.1; a *= .5; } return v; }
void main(){
  vec2 uv = gl_FragCoord.xy / R;
  vec2 p = (gl_FragCoord.xy - .5 * R) / R.y;
  float t = T;
  p.x += M.x * .5 * uv.y;
  vec2 q = vec2(p.x * 3., p.y * 2. - t * .9);
  float w = fbm(q + fbm(q * 1.3 - vec2(0., t * .3)));
  float f = clamp(w * 1.25 + (.55 - uv.y * 2.1) - .55, 0., 1.);
  vec3 col = vec3(.5, .03, .04) * smoothstep(0., .3, f);
  col += vec3(1., .32, .05) * smoothstep(.25, .6, f);
  col += vec3(1., .8, .5) * smoothstep(.75, 1., f) * .6;
  float s = n(vec2(p.x * .8 - t * 1.6, p.y * 40.));
  col += vec3(.3, .35, 1.) * pow(smoothstep(.72, .95, s), 4.) * .22;
  vec2 g = vec2(p.x * 14., p.y * 14. - t * 1.8); vec2 id = floor(g); vec2 fr = fract(g) - .5;
  float e = h(id);
  float ember = smoothstep(.08, 0., length(fr - (vec2(h(id + 3.), h(id + 7.)) - .5) * .6)) * step(.95, e);
  col += vec3(1., .55, .2) * ember * (.5 + .5 * sin(t * 5. + e * 40.)) * smoothstep(1.1, .1, uv.y);
  col *= .8;
  // Theme: rotate the orange fire to the chosen hue, optionally grey, optionally inverted for a white page.
  col = max(hue(col, H), 0.);
  col = mix(vec3(dot(col, vec3(.299, .587, .114))), col, S);
  o = vec4(mix(col, 1. - col, L), 1.);
}`

export function EmberField({ className = '' }: { className?: string }) {
  return <ShaderCanvas fragment={EMBERS} className={`ember-field ${className}`.trim()} quality={0.3} />
}
