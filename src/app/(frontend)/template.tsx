import { HydrationSignal } from '@/components/hydration-signal'
// Re-mounts on every navigation: a black curtain with a flame seam lifts off
// the new page (CSS in premium.css; hidden for reduced motion).
export default function Template({ children }: { children: React.ReactNode }) {
  return (
    <>
      <div className="route-curtain" aria-hidden="true">
        <span className="route-curtain-name">ISHAAN VATS</span>
        <span className="route-curtain-meta">Transitioning</span>
      </div>
      {children}
      <HydrationSignal />
    </>
  )
}
