'use client'
import { useEffect, useRef } from 'react'
import { usePathname } from 'next/navigation'
import { gsap, ScrollTrigger } from '@/lib/gsap'
import { EnergyCursor } from './energy-cursor'
import { whenHydrated } from './hydration-signal'

export function MotionLayer() {
  const pathname = usePathname()
  const progress = useRef<HTMLDivElement>(null)
  // GSAP writes inline styles; start only after the route's content has
  // hydrated, otherwise React sees attributes it did not render.
  useEffect(() => whenHydrated(pathname, () => {
    const media = gsap.matchMedia()
    media.add('(prefers-reduced-motion: no-preference)', () => {
      if (!progress.current) return
      const set = gsap.quickSetter(progress.current, 'scaleX')
      ScrollTrigger.create({ start: 0, end: () => Math.max(1, ScrollTrigger.maxScroll(window)),
        onUpdate: self => set(self.progress), onRefresh: self => set(self.progress),
      })
    })
    // Scroll storytelling (desktop): chapter headings drift against the page
    // and episode rules draw in as each chapter arrives. Transform-only, scrubbed.
    media.add('(min-width: 900px) and (prefers-reduced-motion: no-preference)', () => {
      gsap.utils.toArray<HTMLElement>('.episode-heading h2').forEach(heading => {
        gsap.fromTo(heading, { yPercent: 12 }, { yPercent: -12, ease: 'none',
          scrollTrigger: { trigger: heading, start: 'top bottom', end: 'bottom top', scrub: 0.4 } })
      })
      gsap.utils.toArray<HTMLElement>('.episode-label').forEach(label => {
        gsap.fromTo(label, { '--rule': 0 }, { '--rule': 1, ease: 'none',
          scrollTrigger: { trigger: label, start: 'top 92%', end: 'top 55%', scrub: true } })
      })
      // Children, not .hero-sub itself: .hero-sub runs a CSS intro fade, and a
      // tween created mid-intro would record opacity 0 as its start value.
      const hero = document.querySelectorAll<HTMLElement>('#hero .hero-sub > *')
      if (hero.length) gsap.fromTo(hero, { yPercent: 0, autoAlpha: 1 }, { yPercent: -14, autoAlpha: 0, ease: 'none',
        scrollTrigger: { trigger: '#hero', start: 'top top', end: 'bottom top', scrub: true } })
      // The anime panel grows from a framed cel to full bleed as it arrives.
      if (document.querySelector('.panel-frame')) {
        gsap.fromTo('.panel-frame', { clipPath: 'inset(9% 11% 9% 11% round 28px)' }, { clipPath: 'inset(0% 0% 0% 0% round 0px)', ease: 'none',
          scrollTrigger: { trigger: '.panel-stage', start: 'top 90%', end: 'top 5%', scrub: 0.4 } })
        gsap.fromTo('.panel-caption', { yPercent: 40, autoAlpha: 0 }, { yPercent: 0, autoAlpha: 1, ease: 'none',
          scrollTrigger: { trigger: '.panel-stage', start: 'top 45%', end: 'top 0%', scrub: 0.4 } })
      }
      // Star-fighters cross their section on scroll, leaving an afterburner trail.
      gsap.utils.toArray<HTMLElement>('.ship-flyby').forEach(ship => {
        const dir = ship.classList.contains('reverse') ? -1 : 1
        gsap.fromTo(ship, { xPercent: dir > 0 ? -30 : 130, y: 60, rotate: dir * -4 }, { xPercent: dir > 0 ? 130 : -30, y: -80, rotate: dir * 3, ease: 'none',
          scrollTrigger: { trigger: ship.parentElement, start: 'top bottom', end: 'bottom top', scrub: 0.6 } })
      })
      // The experience timeline burns downward as it is read.
      gsap.utils.toArray<HTMLElement>('.timeline').forEach(line => {
        gsap.fromTo(line, { '--burn': 0 }, { '--burn': 1, ease: 'none',
          scrollTrigger: { trigger: line, start: 'top 75%', end: 'bottom 60%', scrub: true } })
      })
      // Panels open top-down like a shutter, once.
      gsap.utils.toArray<HTMLElement>('.timeline-item, .certificate-card, .origin-visual, .arsenal-sheet').forEach((panel, i) => {
        if (panel.getBoundingClientRect().top < innerHeight * 0.9) return
        gsap.fromTo(panel,
          { clipPath: 'inset(0 0 100% 0)' },
          { clipPath: 'inset(0 0 0% 0)', duration: 1, delay: (i % 2) * 0.08, ease: 'expo.out',
            clearProps: 'clipPath', scrollTrigger: { trigger: panel, start: 'top 88%', once: true } })
      })
    })
    // Active chapter indication for the in-page chapter navigation.
    const links = gsap.utils.toArray<HTMLAnchorElement>('.chapter-navigation a[href^="#"]')
    const triggers = links.flatMap(link => {
      const section = document.querySelector(link.getAttribute('href') || '')
      return section ? [ScrollTrigger.create({ trigger: section, start: 'top 55%', end: 'bottom 55%',
        onToggle: self => link.toggleAttribute('data-active', self.isActive) })] : []
    })
    // "Ki charge": cards glow from the pointer position (CSS reads --mx/--my).
    const KI = '.certificate-card, .timeline-item, .origin-fact, .skill-group, .event-row, .chapter-row, .pillar, .approach-journey li, .empty-mission, .article-card, .about-community-card, .empty-state, .project-card'
    let kiFrame = 0
    const onMove = (event: PointerEvent) => {
      if (kiFrame || event.pointerType !== 'mouse') return
      kiFrame = requestAnimationFrame(() => {
        kiFrame = 0
        const card = (event.target as Element | null)?.closest?.<HTMLElement>(KI)
        if (!card) return
        const box = card.getBoundingClientRect()
        card.style.setProperty('--mx', `${event.clientX - box.left}px`)
        card.style.setProperty('--my', `${event.clientY - box.top}px`)
      })
    }
    document.addEventListener('pointermove', onMove, { passive: true })
    return () => { media.revert(); triggers.forEach(t => t.kill()); document.removeEventListener('pointermove', onMove); cancelAnimationFrame(kiFrame) }
  }), [pathname])
  return <><div ref={progress} className="scroll-progress" aria-hidden="true" /><EnergyCursor /></>
}
