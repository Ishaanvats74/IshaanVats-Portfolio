import { EmberField } from '@/components/ember-field'
import { Copy } from '@/components/presentation'
import { ArrowUpRight } from 'lucide-react'
import { CMSLink as Link } from '@/components/presentation'
export default function NotFound() { return <div className="container inner-page"><div className="page-heading power-banner"><EmberField /><span className="lost-code" aria-hidden="true">404</span><span className="eyebrow"><Copy id="app.frontend.not.found.tsx.1" /></span><h1><Copy id="app.frontend.not.found.tsx.2" /><span className="blue">.</span></h1><p><Copy id="app.frontend.not.found.tsx.3" /></p></div><Link className="button" href="/"><Copy id="app.frontend.not.found.tsx.4" /> <ArrowUpRight size={16} aria-hidden="true" /></Link></div> }
