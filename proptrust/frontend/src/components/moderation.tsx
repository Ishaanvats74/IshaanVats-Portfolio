"use client";

import { useQuery } from "@tanstack/react-query";
import { EyeOff } from "lucide-react";
import { api, formatDate, humanize } from "@/lib/api";
import type { Page, Review } from "@/lib/types";
import { useAction } from "./providers";
import { Badge, Button, Empty, ErrorState, Skeleton } from "./ui";

export function Moderation({ propertyId }: { propertyId: string }) {
  const reviews = useQuery({ queryKey: ["moderation", propertyId], queryFn: () => api<Page<Review>>(`/properties/${propertyId}/reviews?moderation=true`), enabled: !!propertyId });
  const hide = useAction((id: string) => api(`/reviews/${id}/hide`, { method: "POST" }), "Review hidden; public counts updated");
  return <section className="card"><div className="section-heading"><div><h2>Resident review moderation</h2><p>Privacy-held text stays out of public reports. Content is never silently stripped.</p></div><EyeOff size={17} /></div>{reviews.isPending ? <Skeleton rows={2} /> : reviews.error ? <ErrorState error={reviews.error} /> : reviews.data.items.length ? reviews.data.items.map(review => <article className="review-item" key={review.id}><div className="flex-between"><div className="inline-actions"><Badge tone={review.status === "pending" ? "amber" : review.status === "published" ? "green" : "neutral"}>{humanize(review.status)}</Badge><small className="muted">{formatDate(review.createdAt)}</small></div>{review.status !== "hidden" && <Button tone="ghost" loading={hide.isPending} onClick={() => hide.mutate(review.id)}><EyeOff size={13} />Hide</Button>}</div><p>{review.text || "Ratings only"}</p><div className="inline-actions">{review.flags.map(flag => <Badge tone="amber" key={flag}>{humanize(flag)}</Badge>)}</div></article>) : <Empty compact title="No resident reviews to moderate" description="Share a resident link to collect experiences." />}</section>;
}
