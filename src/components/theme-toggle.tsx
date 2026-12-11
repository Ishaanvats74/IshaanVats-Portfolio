'use client'
import { useSyncExternalStore } from 'react'
import { Flame } from 'lucide-react'
import { FLAMES, applyFlame, currentFlame, type FlameId } from './flame-themes'

const subscribe = (notify: () => void) => {
  window.addEventListener('themechange', notify)
  return () => window.removeEventListener('themechange', notify)
}

/**
 * One button: every click moves to the next flame colour. The colour applies
 * immediately (so fast clicks always advance in order); a ring of the new
 * colour bursts from the button and one full-screen wash fades out on top.
 * Both are single composited elements, so switching stays cheap.
 */
export function ThemeToggle() {
  const active = useSyncExternalStore(subscribe, () => currentFlame().id, () => 'orange' as FlameId)
  const index = Math.max(0, FLAMES.findIndex(flame => flame.id === active))
  const current = FLAMES[index]
  const upcoming = FLAMES[(index + 1) % FLAMES.length]

  const cycle = (event: React.MouseEvent<HTMLButtonElement>) => {
    const now = Math.max(0, FLAMES.findIndex(flame => flame.id === currentFlame().id))
    const next = FLAMES[(now + 1) % FLAMES.length]
    applyFlame(next.id)
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const box = event.currentTarget.getBoundingClientRect()
    for (const kind of ['flame-burst', 'flame-wash']) {
      const layer = document.createElement('span')
      layer.className = kind
      layer.setAttribute('aria-hidden', 'true')
      layer.style.setProperty('--x', `${box.left + box.width / 2}px`)
      layer.style.setProperty('--y', `${box.top + box.height / 2}px`)
      layer.style.setProperty('--swatch', next.swatch)
      document.body.append(layer)
      layer.addEventListener('animationend', () => layer.remove(), { once: true })
    }
  }

  return (
    <button type="button" className="dock-theme" onClick={cycle} aria-label={`Flame colour: ${current.label}. Switch to ${upcoming.label}`} title={`Switch to ${upcoming.label} flames`}
      style={{ '--swatch': current.swatch } as React.CSSProperties}>
      <Flame key={active} size={17} aria-hidden="true" />
    </button>
  )
}
