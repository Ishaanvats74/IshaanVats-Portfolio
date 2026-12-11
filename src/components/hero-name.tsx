'use client'
/**
 * Full-width name in 3D: characters rise with a skew (reference pattern),
 * then the whole word tilts toward the pointer in perspective, each letter
 * on its own depth so the tilt has parallax. Desktop fine pointers only.
 */
import { useEffect, useRef } from 'react'
import { gsap } from '@/lib/gsap'

export function HeroName({ name }: { name: string }) {
  const node = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    const element = node.current
    if (!element) return
    const media = gsap.matchMedia()
    media.add('(min-width: 900px) and (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)', () => {
      const rx = gsap.quickTo(element, 'rotationX', { duration: 1, ease: 'power3.out' })
      const ry = gsap.quickTo(element, 'rotationY', { duration: 1, ease: 'power3.out' })
      gsap.set(element, { transformPerspective: 1400, transformOrigin: '50% 60%' })
      const move = (event: PointerEvent) => {
        ry((event.clientX / innerWidth - 0.5) * 16)
        rx((0.5 - event.clientY / innerHeight) * 10)
      }
      addEventListener('pointermove', move, { passive: true })
      return () => removeEventListener('pointermove', move)
    })
    return () => media.revert()
  }, [])
  const letters = name.toUpperCase().split('')
  return (
    <h1 ref={node} className="mega-name" aria-label={name}>
      {letters.map((letter, i) => (
        <span key={i} aria-hidden="true" style={{ ['--i' as string]: i, ['--z' as string]: `${(Math.sin(i * 1.7) * 30).toFixed(1)}px` }}>
          {letter === ' ' ? '\u00a0' : letter}
        </span>
      ))}
    </h1>
  )
}
