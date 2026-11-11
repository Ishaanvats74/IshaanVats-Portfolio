"use client";

import { useRouter } from "next/navigation";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, ClipboardCheck } from "lucide-react";
import { api, formatDate } from "@/lib/api";
import type { Inspection, InspectionRequest, Page } from "@/lib/types";
import { useAction, useUser } from "@/components/providers";
import { Badge, Button, Empty, ErrorState, PageHeader, RoleGuard, Skeleton } from "@/components/ui";

export default function AssignmentsPage() {
  const user = useUser();
  const router = useRouter();
  const requests = useQuery({ queryKey: ["assignments", user?.id], queryFn: () => api<Page<InspectionRequest>>("/inspector/assignments?pageSize=100"), enabled: user?.role === "inspector" || user?.role === "admin", refetchInterval: 5000 });
  const start = useAction((requestId: string) => api<Inspection>("/inspections", { method: "POST", body: { requestId } }), "Inspection workspace opened", inspection => router.push(`/inspector/inspections/${inspection.id}`));
  return <RoleGuard roles={["inspector", "admin"]}><PageHeader eyebrow="Your fieldwork / Inspector" title="Observation starts with you." description="Review the independent brief, record what you observe, then reconcile and approve the report." /><section className="card" style={{ marginBottom: 24 }}><div className="inline-actions"><ClipboardCheck size={22} strokeWidth={1.4} /><div><h3>{requests.data?.total ?? "â€”"} assigned visits</h3><p className="muted small-text" style={{ marginTop: 5 }}>Your scores stay hidden from the research agents. You remain accountable for the final report.</p></div></div></section>{requests.isPending ? <Skeleton rows={3} /> : requests.error ? <ErrorState error={requests.error} retry={() => requests.refetch()} /> : requests.data.items.length ? <div className="stack-sm">{requests.data.items.map(request => <article className="card" key={request.id}><div className="flex-between"><div><Badge tone="amber">Assigned visit</Badge><h2 style={{ marginTop: 12 }}>{request.propertyTitle || request.propertyId}</h2><p className="muted tiny-text">{request.propertyId}{request.propertyAddress ? ` · ${request.propertyAddress}` : ""}</p><p className="muted small-text" style={{ marginTop: 6 }}>Target: {formatDate(request.targetDate)} Â· Requested by {request.requestedBy}</p></div><Button loading={start.isPending} onClick={() => start.mutate(request.id)}>Open workspace<ArrowRight size={15} /></Button></div>{request.researchRunId && <Link className="text-link tiny-text" style={{ display: "inline-block", marginTop: 16 }} href={`/admin/research?run=${request.researchRunId}`}>View research run â†—</Link>}</article>)}</div> : <Empty title="Youâ€™re ready for the next visit" description="An administrator will assign an inspection request here when itâ€™s ready for you." />}</RoleGuard>;
}
