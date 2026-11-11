"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Building2, Search, ShieldCheck, Users } from "lucide-react";
import { api } from "@/lib/api";
import type { Page, Property } from "@/lib/types";
import { AddProperty } from "@/components/property-actions";
import { PropertyCard } from "@/components/property-card";
import { Button, Empty, ErrorState, PageHeader, Skeleton, SourceChip } from "@/components/ui";

export default function Properties() {
  const [search, setSearch] = useState("");
  const [city, setCity] = useState("");
  const [locality, setLocality] = useState("");
  const [sort, setSort] = useState("title");
  const [page, setPage] = useState(1);
  const all = useQuery({ queryKey: ["property-options"], queryFn: () => api<Page<Property>>("/properties?pageSize=100") });
  const params = new URLSearchParams({ search, city, locality, sort, page: String(page), pageSize: "8" });
  const query = useQuery({ queryKey: ["properties", search, city, locality, sort, page], queryFn: () => api<Page<Property>>(`/properties?${params}`) });
  const options = all.data?.items || [];
  return <div><PageHeader eyebrow="A home, understood" title="Look beyond the listing." description="Explore what it’s actually like to live here. Every score has evidence. Every source has a place." action={<AddProperty />} />
    <div className="metric-strip"><div className="metric-cell"><div><small>Properties in your library</small><strong>{all.data?.total ?? "—"}</strong><span>Independent evidence, in one place</span></div><Building2 size={22} strokeWidth={1.4} /></div><div className="metric-cell"><div><small>Published property reports</small><strong>{all.data ? options.filter(p => p.status === "verified").length : "—"}</strong><span>Reviewed and approved by a human</span></div><ShieldCheck size={22} strokeWidth={1.4} /></div><div className="metric-cell"><div><small>Resident experiences</small><strong>{all.data ? options.reduce((sum, p) => sum + p.reviewCount, 0) : "—"}</strong><span>A separate perspective, never blended</span></div><Users size={22} strokeWidth={1.4} /></div></div>
    <div className="filter-bar"><label className="search-field"><Search size={16} /><input aria-label="Search properties" placeholder="Search a property, address or locality..." value={search} onChange={e => { setSearch(e.target.value); setPage(1); }} /></label><select className="filter-select" aria-label="Filter by city" value={city} onChange={e => { setCity(e.target.value); setPage(1); }}><option value="">All cities</option>{Array.from(new Set(options.map(p => p.city))).map(value => <option key={value}>{value}</option>)}</select><select className="filter-select" aria-label="Filter by locality" value={locality} onChange={e => { setLocality(e.target.value); setPage(1); }}><option value="">All localities</option>{Array.from(new Set(options.map(p => p.locality))).map(value => <option key={value}>{value}</option>)}</select><select className="filter-select" aria-label="Sort properties" value={sort} onChange={e => { setSort(e.target.value); setPage(1); }}><option value="title">Sort: Property name</option><option value="score">Sort: Highest score</option><option value="newest">Sort: Recently added</option></select></div>
    <div className="section-heading"><p className="results-label">{query.data ? `${query.data.total} ${query.data.total === 1 ? "property" : "properties"} found` : "Finding properties…"}</p><div className="source-legend"><span>Your evidence, separated</span><SourceChip type="observed" /><SourceChip type="resident_reported" /><SourceChip type="web_researched" /></div></div>
    {query.isPending ? <div className="property-grid"><Skeleton rows={2} /><Skeleton rows={2} /></div> : query.error ? <ErrorState error={query.error} retry={() => query.refetch()} /> : query.data.items.length ? <div className="property-grid">{query.data.items.map(property => <PropertyCard key={property.id} property={property} />)}</div> : <Empty title="No properties match just yet" description="Try another locality or search. If your property isn’t listed, add it and request an inspection." action={<AddProperty />} />}
    {query.data && query.data.total > 8 && <div className="pagination"><Button tone="secondary" disabled={page === 1} onClick={() => setPage(page-1)}>Previous</Button><span>Page {page}</span><Button tone="secondary" disabled={page*8 >= query.data.total} onClick={() => setPage(page+1)}>Next</Button></div>}
    <div className="trust-note"><ShieldCheck size={20} strokeWidth={1.4} /><p>Inspector observations, resident experiences and web research are distinct evidence tracks. AI helps organize the evidence. An accountable human approves the report.</p></div>
  </div>;
}
