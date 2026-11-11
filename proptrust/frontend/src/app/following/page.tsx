"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Bell, Check, X } from "lucide-react";
import { api, formatDate, humanize } from "@/lib/api";
import type { InspectionRequest, Notification, Page, Property } from "@/lib/types";
import { useAction, useUser } from "@/components/providers";
import { PropertyCard } from "@/components/property-card";
import { Badge, Button, Empty, ErrorState, PageHeader, RoleGuard, Skeleton } from "@/components/ui";

export default function FollowingPage() {
  const user = useUser();
  const properties = useQuery({ queryKey: ["property-options"], queryFn: () => api<Page<Property>>("/properties?pageSize=100"), enabled: !!user });
  const follows = useQuery({ queryKey: ["follows", user?.id], queryFn: () => api<{ propertyIds: string[] }>("/follows"), enabled: !!user });
  const notes = useQuery({ queryKey: ["notifications", user?.id], queryFn: () => api<Page<Notification>>("/notifications"), enabled: !!user });
  const requests = useQuery({ queryKey: ["requests", user?.id], queryFn: () => api<Page<InspectionRequest>>("/inspection-requests?pageSize=100"), enabled: !!user });
  const read = useAction((id: string) => api(`/notifications/${id}/read`, { method: "POST" }), "Marked as read");
  const cancel = useAction((id: string) => api(`/inspection-requests/${id}/cancel`, { method: "POST" }), "Inspection request cancelled");
  const following = properties.data?.items.filter(p => follows.data?.propertyIds.includes(p.id)) || [];
  return <RoleGuard roles={["buyer", "admin"]}><PageHeader eyebrow="Stay in the loop" title="Your property watchlist." description="Follow the evidence over time, keep track of requests and catch new reports." /><div className="stack"><section><div className="section-heading"><h2>Following</h2><Badge>{follows.data?.propertyIds.length || 0} properties</Badge></div>{follows.isPending || properties.isPending ? <Skeleton rows={2} /> : follows.error || properties.error ? <ErrorState error={follows.error || properties.error} /> : following.length ? <div className="property-grid">{following.map(p => <PropertyCard key={p.id} property={p} />)}</div> : <Empty title="Start your watchlist" description="Follow a property from its report to hear when a new inspection is published." action={<Link href="/properties" className="button primary">Discover properties</Link>} />}</section><section className="card"><div className="section-heading"><h2>Your inspection requests</h2></div>{requests.error ? <ErrorState error={requests.error} /> : requests.isPending ? <Skeleton rows={1} /> : requests.data.items.length ? <div className="table-scroll"><table className="data-table"><thead><tr><th>Property</th><th>Status</th><th>Requested</th><th>Action</th></tr></thead><tbody>{requests.data.items.map(request => <tr key={request.id}><td><Link className="text-link" href={`/properties/${request.propertyId}`}>{properties.data?.items.find(p => p.id === request.propertyId)?.title || request.propertyId}</Link></td><td><Badge tone={request.status === "completed" ? "green" : "neutral"}>{humanize(request.status)}</Badge></td><td>{formatDate(request.createdAt)}</td><td>{["pending", "assigned"].includes(request.status) && <Button tone="ghost" loading={cancel.isPending} onClick={() => cancel.mutate(request.id)}><X size={13} />Cancel</Button>}</td></tr>)}</tbody></table></div> : <Empty compact title="No requests yet" description="Request an inspection from a property report." />}</section><section className="card"><div className="section-heading"><h2>Updates for you</h2><Bell size={18} /></div>{notes.error ? <ErrorState error={notes.error} /> : notes.isPending ? <Skeleton rows={1} /> : notes.data.items.length ? notes.data.items.map(note => <div className="review-item flex-between" key={note.id}><div><Link href={`/properties/${note.propertyId}`}><strong className="small-text">{note.message}</strong></Link><p className="muted tiny-text">{formatDate(note.createdAt)} · {note.read ? "Read" : "Unread"}</p></div>{!note.read && <Button tone="ghost" onClick={() => read.mutate(note.id)}><Check size={13} />Mark read</Button>}</div>) : <Empty compact title="All caught up" description="New report notifications will appear here for properties you follow." />}</section></div></RoleGuard>;
}
