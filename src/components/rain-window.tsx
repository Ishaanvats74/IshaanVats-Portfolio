'use client'
/**
 * Hero image, rendered on the GPU: night city lights seen out of focus
 * through a rain-covered window. Drops refract a sharper copy of the city.
 *
 * Raw WebGL2 with one full-screen triangle; no three.js. Rendered at a
 * reduced internal resolution (the image is soft by design), paused when
 * offscreen or the tab is hidden, and drawn as a single still frame for
 * reduced-motion users. Without WebGL2 the CSS gradient behind it remains.
 */
import { useEffect, useRef } from 'react'
import { currentFlame } from './flame-themes'

const VERTEX = `#version 300 es
in vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }`

const FRAGMENT = `#version 300 es
precision highp float;
uniform vec2 R; uniform float T; uniform vec2 M;
out vec4 o;
float h(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }

// Out-of-focus city: three depth layers of light discs over a dusk sky.
vec3 city(vec2 p, float y, float blur){
  vec3 c = mix(vec3(.09,.06,.16), vec3(.015,.02,.06), smoothstep(.05, .95, y));
  c += vec3(.35,.12,.18) * pow(1. - y, 3.) * .5;
  for (float l = 0.; l < 3.; l++) {
    float s = 4.5 + l * 4.;
    vec2 g = p * vec2(s, s * .7) + vec2(l * 13.1, l * 3.7) + M * (.15 + l * .12);
    vec2 id = floor(g); vec2 f = fract(g) - .5;
    float n = h(id + l * 7.);
    if (n > .5) {
      vec2 off = vec2(h(id + 1.), h(id + 2.)) - .5;
      float r = .16 + .2 * h(id + 3.);
      float d = length(f - off * .45);
      float a = smoothstep(r, r - blur * (.1 + l * .06) - .01, d) * (.3 + .7 * h(id + 4.));
      float k = h(id + 5.);
      vec3 col = k < .5 ? vec3(1., .62, .32) : k < .82 ? vec3(.42, .62, 1.) : vec3(1., .32, .42);
      a *= smoothstep(1.05, .25, y);
      c += col * a * (.55 / (l + 1.));
    }
  }
  return c;
}

// A sliding layer of falling drops with trails. xy = refraction offset, z = mask.
vec3 falling(vec2 uv, float t, float scale){
  vec2 a = vec2(1., 2.4);
  vec2 g = uv * scale * a;
  float column = floor(g.x);
  g.y += t * (.18 + .22 * h(vec2(column, 3.))) + h(vec2(column, 9.)) * 7.;
  vec2 id = floor(g); vec2 f = fract(g) - .5;
  float n = h(id);
  if (n < .45) return vec3(0.);
  float wiggle = sin(g.y * 9. + n * 20.) * .04;
  vec2 d = (f - vec2((n - .5) * .5 + wiggle, -.2)) / a;
  float m = smoothstep(.075, .035, length(d));
  float trail = smoothstep(.022, .004, abs(d.x)) * smoothstep(-.1, .2, f.y) * (1. - f.y) * .5;
  return vec3(d * m * 10., m + trail * .45);
}

vec3 resting(vec2 uv, float t){
  vec2 g = uv * 22.; vec2 id = floor(g); vec2 f = fract(g) - .5;
  float n = h(id);
  vec2 d = f - (vec2(h(id + 1.), h(id + 2.)) - .5) * .6;
  float life = fract(t * .05 + n);
  float m = smoothstep(.22, .12, length(d)) * step(.72, n) * smoothstep(1., .7, life);
  return vec3(d * m * 1.4, m);
}

void main(){
  vec2 uv = (gl_FragCoord.xy - .5 * R) / R.y;
  vec2 s = gl_FragCoord.xy / R;
  vec3 a = falling(uv, T, 2.6);
  vec3 b = falling(uv * 1.7 + 4.3, T * 1.15, 2.6);
  vec3 c = resting(uv, T);
  vec2 offset = (a.xy + b.xy + c.xy) * .12;
  float mask = clamp(a.z + b.z + c.z, 0., 1.);
  vec3 col = city(uv + offset, s.y + offset.y, mix(1., .2, mask));
  col += mask * vec3(.02, .025, .04);
  col *= 1. - .6 * pow(length(s - vec2(.6, .55)), 1.6);
  col = pow(col, vec3(.92));
  o = vec4(col, 1.);
}`

function compile(gl: WebGL2RenderingContext, type: number, source: string) {
  const shader = gl.createShader(type)!
  gl.shaderSource(shader, source)
  gl.compileShader(shader)
  return shader
}

export function ShaderCanvas({ fragment = FRAGMENT, className = 'rain-window', quality = 0.6 }: { fragment?: string; className?: string; quality?: number }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const node = canvas.current
    const gl = node?.getContext('webgl2', { antialias: false, alpha: false, powerPreference: 'low-power' })
    if (!node || !gl) return
    const program = gl.createProgram()!
    const vs = compile(gl, gl.VERTEX_SHADER, VERTEX)
    const fs = compile(gl, gl.FRAGMENT_SHADER, fragment)
    gl.attachShader(program, vs)
    gl.attachShader(program, fs)
    gl.linkProgram(program)
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return
    gl.useProgram(program)
    const buffer = gl.createBuffer()
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
    const location = gl.getAttribLocation(program, 'p')
    gl.enableVertexAttribArray(location)
    gl.vertexAttribPointer(location, 2, gl.FLOAT, false, 0, 0)
    const uR = gl.getUniformLocation(program, 'R')
    const uT = gl.getUniformLocation(program, 'T')
    const uM = gl.getUniformLocation(program, 'M')
    const uL = gl.getUniformLocation(program, 'L')
    const uH = gl.getUniformLocation(program, 'H')
    const uS = gl.getUniformLocation(program, 'S')
    let flame = currentFlame()
    const onTheme = () => { flame = currentFlame(); if (still || !running) draw(performance.now()) }
    window.addEventListener('themechange', onTheme)

    const still = matchMedia('(prefers-reduced-motion: reduce)').matches
    const fine = matchMedia('(hover: hover) and (pointer: fine)').matches
    // The image is soft; render below native resolution and let CSS upscale.
    const scale = innerWidth < 900 ? quality * 0.7 : quality
    let scaleNow = scale
    const resize = () => {
      node.width = Math.max(1, Math.round(node.clientWidth * scaleNow))
      node.height = Math.max(1, Math.round(node.clientHeight * scaleNow))
      gl.viewport(0, 0, node.width, node.height)
      gl.uniform2f(uR, node.width, node.height)
    }
    const observer = new ResizeObserver(() => { resize(); if (still || !running) draw(performance.now()) })
    observer.observe(node)

    const target = { x: 0, y: 0 }, mouse = { x: 0, y: 0 }
    const move = (event: PointerEvent) => {
      target.x = (event.clientX / innerWidth - 0.5) * 0.6
      target.y = (event.clientY / innerHeight - 0.5) * -0.4
    }
    if (fine && !still) addEventListener('pointermove', move, { passive: true })

    let frame = 0, running = false, visible = true
    const start = performance.now()
    function draw(now: number) {
      mouse.x += (target.x - mouse.x) * 0.04
      mouse.y += (target.y - mouse.y) * 0.04
      gl!.uniform1f(uT, still ? 12 : (now - start) / 1000)
      gl!.uniform2f(uM, mouse.x, mouse.y)
      gl!.uniform1f(uL, flame.invert)
      gl!.uniform1f(uH, flame.hue)
      gl!.uniform1f(uS, flame.sat)
      gl!.drawArrays(gl!.TRIANGLES, 0, 3)
    }
    // Flames read fine at 30fps; halving the frame rate halves GPU work.
    // If frames still run long (weak GPU), drop the render scale once.
    let last = 0, slow = 0, degraded = false
    const loop = (now: number) => {
      frame = requestAnimationFrame(loop)
      const delta = now - last
      if (delta < 32) return
      if (last && delta > 50 && ++slow > 20 && !degraded) { degraded = true; scaleNow = scale * 0.6; resize() }
      last = now
      draw(now)
    }
    const sync = () => {
      const should = !still && visible && !document.hidden
      if (should && !running) { running = true; frame = requestAnimationFrame(loop) }
      if (!should && running) { running = false; cancelAnimationFrame(frame) }
    }
    const io = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; sync() })
    io.observe(node)
    document.addEventListener('visibilitychange', sync)
    resize()
    draw(start)
    node.dataset.ready = 'true'
    sync()
    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
      io.disconnect()
      document.removeEventListener('visibilitychange', sync)
      window.removeEventListener('themechange', onTheme)
      removeEventListener('pointermove', move)
      gl.deleteBuffer(buffer)
      gl.deleteProgram(program)
      gl.deleteShader(vs)
      gl.deleteShader(fs)
    }
  }, [fragment, quality])
  return <canvas ref={canvas} className={className} aria-hidden="true" />
}

export function RainWindow() {
  return <ShaderCanvas />
}
