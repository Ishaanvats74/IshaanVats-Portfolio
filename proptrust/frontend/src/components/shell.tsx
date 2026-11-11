"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, ArrowUpRight, Bell, ClipboardList, GitCompare, Home, LogOut, Menu, MessageSquare, ShieldCheck, SlidersHorizontal, SunMoon, X } from "lucide-react";
import { api, authStore, formatDate, humanize } from "@/lib/api";
import type { Meta, Notification, Page, User } from "@/lib/types";
import { useAction, useTheme, useUser } from "./providers";

const buyerLinks = [{ href: "/properties", label: "Discover properties", icon: Home }, { href: "/compare", label: "Compare", icon: GitCompare }, { href: "/rank", label: "Your priorities", icon: SlidersHorizontal }, { href: "/assistant", label: "Ask PropTrust", icon: MessageSquare }, { href: "/following", label: "Following & updates", icon: Bell }];
const adminLinks = [{ href: "/admin/requests", label: "Inspection requests", icon: ClipboardList }, { href: "/admin/research", label: "Research monitor", icon: Activity }, { href: "/admin/qc", label: "Quality control", icon: ShieldCheck }, { href: "/properties", label: "Property library", icon: Home }];
const inspectorLinks = [{ href: "/inspector/assignments", label: "My assignments", icon: ClipboardList }, { href: "/admin/research", label: "Research monitor", icon: Activity }, { href: "/properties", label: "Property library", icon: Home }];

export function Brand() { return <Link href="/properties" className="brand" aria-label="PropTrust home"><span className="brand-mark"><ShieldCheck size={22} strokeWidth={1.7} /></span><span>Prop<span className="brand-light">Trust</span><span className="brand-period">.</span></span></Link>; }

export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const user = useUser();
  const { toggle } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);
  const meta = useQuery({ queryKey: ["meta"], queryFn: () => api<Meta>("/meta", { public: true }), refetchInterval: 30000 });
  useQuery({ queryKey: ["me", user?.id], queryFn: () => api<User>("/auth/me"), enabled: !!user, refetchInterval: 60000 });
  const notes = useQuery({ queryKey: ["notifications", user?.id], queryFn: () => api<Page<Notification>>("/notifications"), enabled: !!user, refetchInterval: 15000 });
  const read = useAction((id: string) => api(`/notifications/${id}/read`, { method: "POST" }), "Marked as read");
  const publicView = pathname === "/login" || pathname.startsWith("/resident/");
  const links = user?.role === "admin" ? adminLinks : user?.role === "inspector" ? inspectorLinks : buyerLinks;
  const active = links.find(link => pathname.startsWith(link.href));
  function logout() { queryClient.clear(); authStore.set(null); router.push("/login"); }
  const sample = <div className="sample-banner"><span className="sample-label">DEMO ENVIRONMENT</span><span>Sample data · Fictional properties and resident experiences.</span><a href={`${process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000"}/docs`} target="_blank" rel="noreferrer">API reference <ArrowUpRight size={12} /></a></div>;
  return <>{meta.data?.sampleData && sample}{publicView ? <><header className="public-header"><Brand /><div className="inline-actions"><span className="muted small-text">Evidence before decisions.</span><button className="icon-button" aria-label="Toggle color theme" onClick={toggle}><SunMoon size={19} /></button>{user && <Link className="button secondary" href="/properties">Workspace <ArrowUpRight size={15} /></Link>}</div></header><main id="main-content" className="public-main">{children}</main></> : <div className="app-frame"><aside className={`sidebar ${mobileOpen ? "is-open" : ""}`}><div className="sidebar-brand"><Brand /><button className="icon-button mobile-only" aria-label="Close navigation" onClick={() => setMobileOpen(false)}><X size={20} /></button></div><div className="sidebar-section-label">{user ? `${humanize(user.role)} workspace` : "Explore PropTrust"}</div><nav aria-label="Main navigation">{links.map(link => { const Icon = link.icon; const selected = pathname.startsWith(link.href); return <Link key={link.href} href={link.href} onClick={() => setMobileOpen(false)} aria-current={selected ? "page" : undefined} className={`nav-link ${selected ? "active" : ""}`}><Icon size={18} />{link.label}{selected && <span className="nav-dot" />}</Link>; })}</nav><div className="sidebar-note"><ShieldCheck size={23} strokeWidth={1.4} /><strong>Accountable by design.</strong><p>AI researches. Code scores.<br />An inspector has the final say.</p><div className="sidebar-note-rule" /><span>Built for a more informed home search.</span></div><div className="sidebar-footer"><span className="status-dot" />{user?.role !== "buyer" && user ? <span>{meta.data?.mekoHealthy === false ? "Meko unavailable · Local fallback" : meta.data?.memoryBackend === "meko" ? "Meko connected" : "Local shared memory"}</span> : <span>Human review required</span>}</div></aside>{mobileOpen && <button className="mobile-scrim" aria-label="Close navigation overlay" onClick={() => setMobileOpen(false)} />}
    <div className="workspace"><header className="topbar"><div className="inline-actions"><button className="icon-button mobile-only" aria-label="Open navigation" onClick={() => setMobileOpen(true)}><Menu size={20} /></button><span className="breadcrumb">Workspace <span>/</span> <strong>{active?.label || "Property intelligence"}</strong></span></div><div className="topbar-actions"><button className="icon-button" aria-label="Toggle color theme" onClick={toggle}><SunMoon size={18} /></button>{user && <details className="notification-popover"><summary aria-label="Notifications"><Bell size={18} />{notes.data?.items.some(n => !n.read) && <i />}</summary><div className="notification-menu"><strong>Notifications</strong>{notes.data?.items.length ? notes.data.items.slice(0, 6).map(note => <button key={note.id} className={`notification-item ${note.read ? "read" : ""}`} onClick={() => { read.mutate(note.id); router.push(`/properties/${note.propertyId}`); }}><span>{note.message}</span><small>{formatDate(note.createdAt)}</small></button>) : <p className="muted small-text">You’re all caught up.</p>}<Link href="/following">View all updates →</Link></div></details>}<span className="topbar-divider" />{user ? <details className="account-popover"><summary><span className="avatar">{user.name.split(" ").map(n => n[0]).slice(0, 2).join("")}</span><span><strong>{user.name}</strong><small>{humanize(user.role)}</small></span></summary><div className="account-menu"><button onClick={logout}><LogOut size={16} />Switch demo role</button></div></details> : <Link className="button primary" href="/login">Sign in</Link>}</div></header><main id="main-content" className="main-content">{children}</main><footer className="workspace-footer"><span>PropTrust · Property evidence, with perspective.</span><span>All scores out of 5. Sources stay separate.</span></footer></div></div>}</>;
}
