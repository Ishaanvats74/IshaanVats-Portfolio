"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Building2, MapPin, ShieldCheck } from "lucide-react";
import { api, humanize } from "@/lib/api";
import type { Property, PropertyDetail } from "@/lib/types";
import { Badge, ConfidenceBand, ScoreRing } from "./ui";

export function PropertyCard({ property }: { property: Property }) {
  const detail = useQuery({ queryKey: ["property", property.id], queryFn: () => api<PropertyDetail>(`/properties/${property.id}`), enabled: property.status === "verified" });
  const hasAgent = (detail.data?.coverageBreakdown.agent || 0) > 0;
  return <article className="card property-card"><div className="property-card-top"><span><Building2 size={13} />{humanize(property.type)} · {property.locality}</span><Badge tone={property.status === "verified" ? "green" : "amber"}>{property.status === "verified" ? <><ShieldCheck size={10} />{hasAgent ? "Human + agent researched" : "Human-verified"}</> : "Not yet inspected"}</Badge></div><div className="property-card-main"><div><Link className="property-title" href={`/properties/${property.id}`}>{property.title}</Link><p className="property-location"><MapPin size={11} />{property.city} · {property.locality}</p><div className="property-tags">{property.bestForTags.slice(0, 2).map(tag => <Badge key={tag.tag}>{humanize(tag.tag).replace("Good for ", "")}</Badge>)}{!property.bestForTags.length && <span className="muted tiny-text">Evidence-led property report</span>}</div></div><ScoreRing score={property.overallScore} small /></div><div className="property-card-bottom"><div className="stack-xs"><ConfidenceBand confidence={detail.data?.confidenceBand} /><span>{property.reviewCount} resident {property.reviewCount === 1 ? "review" : "reviews"}</span></div><Link href={`/properties/${property.id}`}>Explore report <ArrowUpRight size={14} /></Link></div></article>;
}
