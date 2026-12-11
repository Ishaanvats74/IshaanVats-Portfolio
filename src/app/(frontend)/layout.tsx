import { copyReader } from '@/lib/presentation'
import { CMSAnchor } from '@/components/presentation'
import { PresentationProvider, Visible } from '@/components/presentation'
import { Copy } from '@/components/presentation'
import type { Metadata } from 'next'
import { CMSLink as Link } from '@/components/presentation'
import { ArrowUpRight } from 'lucide-react'
import { getSettings, getPresentation, cmsConfigured } from '@/lib/data'
import { Navigation } from '@/components/navigation'
import { EmberField } from '@/components/ember-field'
import { ScrollStage } from '@/components/scroll-stage'
import { MotionLayer } from '@/components/motion-layer'
import { MagneticLink, Reveal } from '@/components/experience'
import { ExternalLink } from '@/components/content'
import { SpeedInsights } from '@vercel/speed-insights/next'
import { Analytics } from '@vercel/analytics/next'
import './globals.css'
import '@fontsource-variable/space-grotesk'
import '@fontsource/bebas-neue/latin-400.css'
import './theme.css'
import './premium.css'


export async function generateMetadata(): Promise<Metadata> {
  const settings = await getSettings()
  const copy = copyReader(await getPresentation())
  return {
    metadataBase: new URL(
      process.env.NEXT_PUBLIC_SERVER_URL || 'http://127.0.0.1:3000',
    ),
    title: {
      default: `${settings.name} — ${copy('meta.titleSuffix')}`,
      template: `%s — ${settings.name}`,
    },
    description: settings.seo?.description || settings.biography,
    openGraph: {
      title: settings.seo?.title || settings.name,
      description: settings.biography,
      type: 'website',
      // Without a CMS image, the generated opengraph-image.tsx is used.
      ...(settings.seo?.image?.url ? { images: [settings.seo.image.url] } : {}),
    },
    twitter: { card: 'summary_large_image', title: settings.seo?.title || settings.name, description: settings.biography },
  }
}
export default async function Layout({
  children,
}: {
  children: React.ReactNode
}) {
  const [settings, presentation] = await Promise.all([getSettings(), getPresentation()])
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        {/* Apply the saved theme before first paint (no flash). Static string, no user input. */}
        <script dangerouslySetInnerHTML={{ __html: "try{var f=localStorage.getItem('flame');if(/^(orange|red|yellow|green|blue|purple|black)$/.test(f||''))document.documentElement.dataset.flame=f}catch(e){}" }} />
      </head>
      <body><PresentationProvider value={presentation}>
        <CMSAnchor className="skip-link" href="#main"> <Copy id="app.frontend.layout.tsx.1" /> </CMSAnchor>
        <Visible name="navigation"><Navigation settings={settings} /></Visible>
        <ScrollStage><main id="main">{children}</main>
        <Visible name="contact"><Reveal>
          <footer id="contact" className="site-footer"><EmberField className="footer-flames" />
            <div className="footer-title">
              <h2> <Copy id="app.frontend.layout.tsx.5" /> <br />
                <span><Copy id="app.frontend.layout.tsx.6" /></span>
              </h2>
              {settings.email && (
                <MagneticLink
                  className="circle-button"
                  href={`mailto:${settings.email}`}
                  ariaLabel={`Email ${settings.name}`}
                >
                  <ArrowUpRight />
                </MagneticLink>
              )}
            </div>
            <div className="footer-links">
              {settings.email && (
                <CMSAnchor href={`mailto:${settings.email}`}>
                  {settings.email}
                  <ArrowUpRight size={15} />
                </CMSAnchor>
              )}
              {settings.phone && (
                <CMSAnchor href={`tel:${settings.phone}`}>{settings.phone}</CMSAnchor>
              )}
              {settings.socialLinks?.map((link) => (
                <ExternalLink key={link.url} href={link.url}>
                  {link.label}
                </ExternalLink>
              ))}
              <Link href="/resume"> <Copy id="app.frontend.layout.tsx.7" /> <ArrowUpRight size={15} />
              </Link>
            </div>
            <div className="footer-bottom">
              <span>
                © {new Date().getFullYear()} {settings.name}
              </span>
              <span>{settings.footer}</span>
              <CMSAnchor href="#top"><Copy id="app.frontend.layout.tsx.8" /></CMSAnchor>
            </div>
          </footer>
        </Reveal></Visible>
        </ScrollStage>
        <MotionLayer />
        {!cmsConfigured && (
          <div className="preview-note"> <Copy id="app.frontend.layout.tsx.9" /> </div>
        )}
        <SpeedInsights />
        <Analytics />
      </PresentationProvider></body>
    </html>
  )
}
