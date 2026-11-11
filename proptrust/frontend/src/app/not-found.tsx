import Link from "next/link";
export default function NotFound() { return <div className="empty-state"><h1>Page not found</h1><p>This page may have moved, or the address is incomplete.</p><Link href="/properties" className="button primary">Back to properties</Link></div>; }
