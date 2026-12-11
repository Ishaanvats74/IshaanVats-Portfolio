'use client'
/**
 * Projects as a table of contents: one chapter row per project, with a
 * preview plate that follows the cursor on desktop (pattern from the 21st.dev
 * "Project Showcase" reference). On touch screens the image sits in the row.
 */
import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight } from 'lucide-react'
import { CMSLink as Link } from '@/components/presentation'
import { MediaImage } from '@/components/content'
import { gsap } from '@/lib/gsap'
import type { Entry } from '@/lib/content'

export function ProjectIndex({ entries }: { entries: Entry[] }) {
  const list = useRef<HTMLOListElement>(null)
  const plate = useRef<HTMLDivElement>(null)
  const [active, setActive] = useState<number | null>(null)

  useEffect(() => {
    const media = gsap.matchMedia()
    media.add('(min-width: 900px) and (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)', () => {
      const node = list.current, card = plate.current
      if (!node || !card) return
      const x = gsap.quickTo(card, 'x', { duration: 0.6, ease: 'power3.out' })
      const y = gsap.quickTo(card, 'y', { duration: 0.6, ease: 'power3.out' })
      const r = gsap.quickTo(card, 'rotation', { duration: 0.8, ease: 'power3.out' })
      let last = 0
      const move = (event: PointerEvent) => {
        const bounds = node.getBoundingClientRect()
        x(event.clientX - bounds.left)
        y(event.clientY - bounds.top)
        r(gsap.utils.clamp(-6, 6, (event.clientX - last) * 0.4))
        last = event.clientX
      }
      node.addEventListener('pointermove', move)
      return () => node.removeEventListener('pointermove', move)
    })
    return () => media.revert()
  }, [])

  return (
    <div className="project-index">
      <ol ref={list} onPointerLeave={() => setActive(null)}>
        {entries.map((entry, index) => (
          <li key={entry.id} data-active={active === index || undefined}
            onPointerEnter={() => setActive(index)} onFocus={() => setActive(index)} onBlur={() => setActive(null)}>
            <Link href={`/projects/${entry.slug}`} className="chapter-row">
              <span className="chapter-no">{String(index + 1).padStart(2, '0')}</span>
              <span className="chapter-title">
                <strong>{entry.title}</strong>
                {entry.tagline && <em>{entry.tagline}</em>}
              </span>
              <span className="chapter-meta">
                {entry.technologies?.slice(0, 3).map((t) => <span key={t.name}>{t.name}</span>)}
              </span>
              <ArrowUpRight className="chapter-arrow" aria-hidden="true" />
              {entry.coverImage?.url && <span className="chapter-thumb"><MediaImage media={entry.coverImage} sizes="100vw" /></span>}
            </Link>
          </li>
        ))}
      </ol>
      <div ref={plate} className="chapter-plate" data-visible={active !== null && Boolean(entries[active]?.coverImage?.url)} aria-hidden="true">
        {entries.map((entry, index) => entry.coverImage?.url ? (
          <div key={entry.id} className="chapter-plate-image" data-current={active === index || undefined}>
            <MediaImage media={entry.coverImage} sizes="420px" />
          </div>
        ) : null)}
      </div>
    </div>
  )
}
