'use client'
import { useEffect } from 'react'
import { usePathname } from 'next/navigation'

/**
 * Rendered after the route content (in template.tsx). Its effect runs once
 * that content has hydrated, so layout-level animation code can wait for it
 * before touching page DOM.
 */
const EVENT = 'app:hydrated'
let hydratedPath: string | null = null

export function HydrationSignal() {
  const pathname = usePathname()
  useEffect(() => {
    hydratedPath = pathname
    window.dispatchEvent(new CustomEvent(EVENT, { detail: pathname }))
  }, [pathname])
  return null
}

/** True once React has attached to the first and last element of the route content. */
function contentHydrated() {
  const main = document.getElementById('main')
  if (!main) return true
  const nodes = main.querySelectorAll('*')
  const owned = (el: Element | undefined) => !el || Object.keys(el).some(key => key.startsWith('__reactFiber'))
  return owned(nodes[0]) && owned(nodes[nodes.length - 1])
}

/** Runs `setup` once `path` has hydrated; returns a cleanup for useEffect. */
export function whenHydrated(path: string, setup: () => (() => void) | void) {
  let cleanup: (() => void) | void
  let frame = 0
  const begun = performance.now()
  // Streamed segments can hydrate after the signal; wait until React owns the
  // content (or 4s pass) so inline animation styles never precede hydration.
  const start = () => {
    frame = requestAnimationFrame(() => {
      if (!contentHydrated() && performance.now() - begun < 4000) start()
      else cleanup = setup()
    })
  }
  const onSignal = (event: Event) => {
    if ((event as CustomEvent<string>).detail !== path) return
    window.removeEventListener(EVENT, onSignal)
    start()
  }
  if (hydratedPath === path) start()
  else window.addEventListener(EVENT, onSignal)
  return () => {
    window.removeEventListener(EVENT, onSignal)
    cancelAnimationFrame(frame)
    cleanup?.()
  }
}
