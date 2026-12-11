/**
 * An original low-poly star-fighter silhouette (drawn here, not taken from any
 * series) with an afterburner trail. MotionLayer flies it across its section
 * on scroll; with reduced motion it is hidden by CSS.
 */
export function ShipFlyby({ reverse = false }: { reverse?: boolean }) {
  return (
    <div className={`ship-flyby${reverse ? ' reverse' : ''}`} aria-hidden="true">
      <span className="ship-trail" />
      <svg viewBox="0 0 160 60" className="ship-body">
        <path d="M156 30 L112 22 L86 6 L74 8 L84 22 L40 24 L18 14 L10 16 L16 27 L4 30 L16 33 L10 44 L18 46 L40 36 L84 38 L74 52 L86 54 L112 38 Z" fill="#0b0b10" stroke="#ece6dc" strokeWidth="1.4" strokeLinejoin="round" />
        <path d="M118 26 L138 29 L138 31 L118 34 Z" fill="#9db8ff" />
        <path d="M40 24 L84 22 M40 36 L84 38" stroke="#ff6a2b" strokeWidth="1.2" />
      </svg>
    </div>
  )
}
