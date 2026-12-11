/**
 * Flame colour themes. Each one recolours the whole site (CSS variables in
 * premium.css under [data-flame]) and the GPU flames (hue/saturation/invert
 * uniforms read by ShaderCanvas). The shaders are authored orange; `hue`
 * rotates them in radians, `sat` 0 makes them grey, `invert` 1 flips them for
 * a white page.
 */
export const FLAMES = [
  { id: 'orange', label: 'Orange', swatch: '#ff6a2b', hue: 0, sat: 1, invert: 0 },
  { id: 'black', label: 'Black', swatch: '#111216', hue: 0, sat: 0, invert: 1 },
  { id: 'purple', label: 'Purple', swatch: '#a64dff', hue: 4.45, sat: 1, invert: 0 },
  { id: 'red', label: 'Red', swatch: '#ff2a3d', hue: -0.32, sat: 1, invert: 0 },
  { id: 'yellow', label: 'Yellow', swatch: '#ffd23f', hue: 0.5, sat: 1, invert: 0 },
  { id: 'green', label: 'Green', swatch: '#2bff88', hue: 1.95, sat: 1, invert: 0 },
  { id: 'blue', label: 'Blue', swatch: '#2b7bff', hue: 3.45, sat: 1, invert: 0 },
] as const

export type FlameId = (typeof FLAMES)[number]['id']

export function currentFlame() {
  const id = typeof document === 'undefined' ? 'orange' : document.documentElement.dataset.flame
  return FLAMES.find(flame => flame.id === id) || FLAMES[0]
}

/** Applies and remembers a flame theme, then tells the shaders and picker. */
export function applyFlame(id: FlameId) {
  document.documentElement.dataset.flame = id
  try { localStorage.setItem('flame', id) } catch {}
  window.dispatchEvent(new Event('themechange'))
}
