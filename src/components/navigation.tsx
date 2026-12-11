'use client'
import { useCopy } from '@/components/presentation'
import { Copy } from '@/components/presentation'
import { useEffect, useRef, useState } from 'react'
import { CMSLink as Link } from '@/components/presentation'
import { usePathname } from 'next/navigation'
import { ArrowUpRight } from 'lucide-react'
import type { Settings } from '@/lib/content'
import { EmberField } from './ember-field'
import { LiveClock } from './live-clock'
import { ThemeToggle } from './theme-toggle'

/**
 * Floating dock + full-screen "power" menu. The dock stays small (wordmark,
 * current page, resume, menu); the menu opens over a flame field with large
 * staggered links. Escape closes it and focus returns to the toggle.
 */
export function Navigation({ settings }: { settings: Settings }) {
  const copy = useCopy()
  const [open, setOpen] = useState(false)
  const [closing, setClosing] = useState(false)
  const pathname = usePathname()
  const toggle = useRef<HTMLButtonElement>(null)
  const items = [...settings.navigation, { label: copy('components.navigation.tsx.4'), href: '/resume' }]
  const current = settings.navigation.find(item => item.href !== '/' && pathname.startsWith(item.href))
  // Play the exit animation before unmounting; skip it for reduced motion.
  const close = () => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) setOpen(false)
    else setClosing(true)
  }

  useEffect(() => {
    if (!closing) return
    const timer = setTimeout(() => { setOpen(false); setClosing(false) }, 620)
    return () => clearTimeout(timer)
  }, [closing])

  useEffect(() => {
    if (!open) return
    const root = document.documentElement
    root.classList.add('menu-open')
    document.querySelector<HTMLAnchorElement>('#power-menu a')?.focus()
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { close(); toggle.current?.focus() }
    }
    document.addEventListener('keydown', onKey)
    return () => { root.classList.remove('menu-open'); document.removeEventListener('keydown', onKey) }
  }, [open])

  return (
    <>
      <header className="site-header dock" data-open={(open && !closing) || undefined}>
        <Link className="wordmark" href="/" aria-label={`${settings.name} ${copy('nav.home')}`}>
          <Copy id="components.navigation.tsx.1" /><span className="brand-dot">/</span>
        </Link>
        <span className="dock-page" aria-hidden="true">
          <i />{current ? current.label : copy('nav.home') || 'Home'}
        </span>
        <Link className="dock-resume" href="/resume">
          <Copy id="components.navigation.tsx.4" /> <ArrowUpRight size={14} aria-hidden="true" />
        </Link>
        <ThemeToggle />
        <button
          ref={toggle}
          className="dock-toggle"
          onClick={() => (open && !closing ? close() : setOpen(true))}
          aria-expanded={open && !closing}
          aria-controls="power-menu"
          aria-label={copy(open ? 'nav.close' : 'nav.open')}
        >
          <span className="dock-burger" aria-hidden="true"><i /><i /></span>
          <span className="dock-toggle-label" aria-hidden="true">{open ? 'Close' : 'Menu'}</span>
        </button>
      </header>
      {open && (
        <div id="power-menu" className="power-menu" data-closing={closing || undefined} role="dialog" aria-modal="true" aria-label={copy('components.navigation.tsx.prop.2')}>
          <EmberField />
          <nav aria-label={copy('components.navigation.tsx.prop.1')}>
            <ol>
              {items.map((item, index) => (
                <li key={item.href} style={{ '--i': index } as React.CSSProperties}>
                  <Link
                    href={item.href}
                    aria-current={pathname === item.href ? 'page' : undefined}
                    onClick={close}
                  >
                    <span className="power-index">{String(index + 1).padStart(2, '0')}</span>
                    <span className="power-label" data-text={item.label}>{item.label}</span>
                    <ArrowUpRight className="power-arrow" aria-hidden="true" />
                  </Link>
                </li>
              ))}
            </ol>
          </nav>
          <div className="power-menu-foot">
            <span>{settings.location}</span>
            <LiveClock />
            {settings.email && <a href={`mailto:${settings.email}`}>{settings.email}</a>}
          </div>
        </div>
      )}
    </>
  )
}
