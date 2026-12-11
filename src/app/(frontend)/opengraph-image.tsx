import { ImageResponse } from 'next/og'
import { getSettings } from '@/lib/data'

// Link preview card (WhatsApp, LinkedIn, X, Slack...). Used when no SEO image
// is set in the CMS. Name and headline come from Site settings.
export const alt = 'Ishaan Vats, Full-Stack Developer and AI Engineer'
export const size = { width: 1200, height: 630 }
export const contentType = 'image/png'
export const revalidate = 3600

export default async function OpenGraphImage() {
  const settings = await getSettings()
  const name = settings.name || 'Ishaan Vats'
  return new ImageResponse(
    (
      <div style={{ width: '100%', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'space-between', padding: '64px 72px', background: '#030304', color: '#ece6dc', position: 'relative' }}>
        <div style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: 380, display: 'flex', background: 'radial-gradient(80% 100% at 50% 100%, #ffb347 0%, #ff6a2b 28%, #b3220f 55%, rgba(3,3,4,0) 80%)' }} />
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, fontSize: 26, letterSpacing: 6, textTransform: 'uppercase', color: '#9a958d' }}>
          <div style={{ width: 14, height: 14, borderRadius: 7, background: '#ff6a2b' }} />
          {settings.location || 'Portfolio'}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 18, position: 'relative' }}>
          <div style={{ fontSize: 150, fontWeight: 800, lineHeight: 0.9, letterSpacing: -4, textTransform: 'uppercase' }}>{name}</div>
          <div style={{ fontSize: 38, color: '#fff3e6' }}>Full-Stack Developer · AI Engineer · Building intelligent systems</div>
        </div>
      </div>
    ),
    size,
  )
}
