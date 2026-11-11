"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { AlertCircle, ArrowRight, Check, ChevronDown, Loader2, ShieldCheck, X } from "lucide-react";
import Link from "next/link";
import { cloneElement, isValidElement, useId, type ReactElement } from "react";
import { formatDate, formatScore, humanize } from "@/lib/api";
import { factorLabels, type Confidence, type Factor, type FactorKey, type FactorView, type Trace } from "@/lib/types";
import { useUser } from "./providers";

export function Button({ children, tone = "primary", loading, className = "", ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { tone?: "primary" | "secondary" | "ghost" | "danger"; loading?: boolean }) {
  return <button {...props} disabled={props.disabled || loading} className={`button ${tone} ${className}`}>{loading && <Loader2 size={16} className="spin" />}{children}</button>;
}
export function Badge({ children, tone = "neutral" }: { children: React.ReactNode; tone?: string }) { return <span className={`badge ${tone}`}>{children}</span>; }
export function SourceChip({ type, url, date }: { type: "observed" | "resident_reported" | "web_researched" | "ai_generated"; url?: string; date?: string | null }) {
  const labels = { observed: "Inspector-observed", resident_reported: "Resident-reported", web_researched: "Web-sourced", ai_generated: "AI-inferred" };
  const label = <><span className="source-dot" />{labels[type]}{date && <span> · {formatDate(date)}</span>}</>;
  return url ? <a className={`source-chip ${type}`} href={url} target="_blank" rel="noreferrer">{label} ↗</a> : <span className={`source-chip ${type}`}>{label}</span>;
}
export function ScoreRing({ score, confidence, small = false }: { score: number | null | undefined; confidence?: string; small?: boolean }) {
  const bounded = score == null ? 0 : Math.min(5, Math.max(0, score));
  return <div className={`score-ring ${small ? "small" : ""} ${score == null ? "missing" : ""}`} role="img" aria-label={score == null ? "Not yet scored" : `Score ${formatScore(score)} out of 5${confidence ? `, ${confidence} confidence` : ""}`}>
    <svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="43" className="ring-track" /><circle cx="50" cy="50" r="43" className="ring-value" style={{ strokeDasharray: `${bounded / 5 * 270.18} 270.18` }} /></svg>
    <div><strong>{formatScore(score)}</strong><span>out of 5</span></div>
  </div>;
}
export function ConfidenceBand({ confidence }: { confidence: Confidence | null | undefined }) {
  return <span className={`confidence ${confidence?.level || "low"}`}><span aria-hidden="true">{confidence?.level === "high" ? "●●●" : confidence?.level === "medium" ? "●●○" : "●○○"}</span> {confidence ? humanize(confidence.level) : "Limited"} confidence</span>;
}
export function CoverageMeter({ both = 0, inspector = 0, agent = 0 }: { both?: number; inspector?: number; agent?: number }) {
  return <div className="coverage-meter"><div className="flex-between"><span>Covered by both</span><strong>{Math.round(both * 7)} of 7 factors</strong></div><div className="meter-track" role="meter" aria-label="Factors covered by both inspector and agents" aria-valuemin={0} aria-valuemax={7} aria-valuenow={Math.round(both * 7)}><span style={{ width: `${Math.min(100, both * 100)}%` }} /></div><small>Inspector {Math.round(inspector * 7)}/7 · Agents {Math.round(agent * 7)}/7</small></div>;
}
const statusLabels = { agreement: "Agreement", conflict: "Conflict · action needed", resolved: "Conflict resolved", inspector_only: "Inspector only", agent_only: "Web only" };
export function FactorCard({ factorKey, factor, view, children }: { factorKey: FactorKey; factor?: Factor; view?: FactorView; children?: React.ReactNode }) {
  const score = view ? view.finalScore : factor?.score;
  const status = view?.agreementStatus || "inspector_only";
  return <article className={`card factor-card ${status === "conflict" ? "has-conflict" : ""}`}><div className="flex-between"><h3>{factorLabels[factorKey]}</h3><strong className="factor-score">{formatScore(score)}<small>/5</small></strong></div>
    <Badge tone={status === "conflict" ? "amber" : status === "resolved" || status === "agreement" ? "green" : "neutral"}>{statusLabels[status]}</Badge>
    <div className="three-track"><div><small>Inspector</small><strong>{formatScore(view?.inspectorView.score ?? factor?.score)}</strong></div><div><small>Agents</small><strong>{formatScore(view?.agentView.score)}</strong></div><div><small>Final</small><strong>{formatScore(score)}</strong></div></div>
    {factor?.note && <p className="muted small-text">{factor.note}</p>}{view?.residentAvg != null && <p className="small-text muted">Resident reference: {formatScore(view.residentAvg)} / 5 <SourceChip type="resident_reported" /></p>}
    {view?.resolutionNote && <div className="resolution-note"><Check size={14} /><p>{view.resolutionNote}</p></div>}
    <details className="evidence-drawer"><summary>Evidence & sources <ChevronDown size={14} /></summary><div className="stack-sm"><SourceChip type={factor?.source === "resident_reported" ? "resident_reported" : "observed"} />
      {view?.agentView.evidence.length ? view.agentView.evidence.map(e => <div className="evidence-item" key={e.id}>{e.isSample && <Badge>Sample source</Badge>}<p>{e.claim}</p><SourceChip type="web_researched" url={e.sourceUrl} date={e.publishedAt || e.retrievedAt} /><small className="muted">Critic: {e.criticNote}</small></div>) : <p className="muted small-text">No verified web sources available for this factor.</p>}
    </div></details>{children}
  </article>;
}
export function AgentTrace({ trace, tokensSaved = 0 }: { trace: Trace[]; tokensSaved?: number }) {
  return <div className="agent-trace"><div className="flex-between"><h3>Research activity</h3><Badge tone="teal">~{tokensSaved.toLocaleString()} tokens saved</Badge></div>{trace.length ? <ol className="timeline">{trace.map(step => <li key={step.id}><span className="timeline-node"><Check size={12} /></span><div><div className="flex-between"><strong>{step.agent}</strong><time className="muted tiny-text">{new Date(step.createdAt).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}</time></div><p className="small-text">{humanize(step.action)} <span className="muted">· {step.detail.tool}</span></p><p className="muted small-text trace-detail">{typeof step.detail.resultSummary === "string" ? step.detail.resultSummary : JSON.stringify(step.detail.resultSummary)}</p>{!!step.detail.memoryHits && <Badge tone="teal">{step.detail.memoryHits} reused from shared memory</Badge>}</div></li>)}</ol> : <Empty title="Research is getting started" description="Agent activity will appear here as the run progresses." compact />}</div>;
}
export function Modal({ open, onOpenChange, title, description, children }: { open: boolean; onOpenChange: (value: boolean) => void; title: string; description?: string; children: React.ReactNode }) {
  return <Dialog.Root open={open} onOpenChange={onOpenChange}><Dialog.Portal><Dialog.Overlay className="dialog-overlay" /><Dialog.Content className="dialog-content"><div className="flex-between"><Dialog.Title>{title}</Dialog.Title><Dialog.Close className="icon-button" aria-label="Close dialog"><X size={20} /></Dialog.Close></div><Dialog.Description className="muted small-text">{description || "Review the information below before continuing."}</Dialog.Description>{children}</Dialog.Content></Dialog.Portal></Dialog.Root>;
}
export function ConfirmDialog({ open, onOpenChange, title, description, onConfirm, loading, label = "Confirm" }: { open: boolean; onOpenChange: (value: boolean) => void; title: string; description: string; onConfirm: () => void; loading?: boolean; label?: string }) {
  return <Modal open={open} onOpenChange={onOpenChange} title={title} description={description}><div className="dialog-actions"><Button tone="secondary" onClick={() => onOpenChange(false)}>Cancel</Button><Button loading={loading} onClick={onConfirm}>{label}<ArrowRight size={16} /></Button></div></Modal>;
}
export function Skeleton({ rows = 3 }: { rows?: number }) { return <div className="skeleton-list" role="status" aria-label="Loading">{Array.from({ length: rows }, (_, i) => <div key={i} className="skeleton" />)}<span className="sr-only">Loading data</span></div>; }
export function Empty({ title, description, action, compact = false }: { title: string; description: string; action?: React.ReactNode; compact?: boolean }) { return <div className={`empty-state ${compact ? "compact" : ""}`}><ShieldCheck size={28} strokeWidth={1.3} /><h3>{title}</h3><p>{description}</p>{action}</div>; }
export function ErrorState({ error, retry }: { error: Error | null; retry?: () => void }) { return <div className="error-state" role="alert"><AlertCircle size={20} /><div><strong>We couldn’t load this information</strong><p>{error?.message || "Please try again."}</p>{retry && <Button tone="secondary" onClick={retry}>Try again</Button>}</div></div>; }
export function RoleGuard({ roles, children }: { roles: string[]; children: React.ReactNode }) {
  const user = useUser();
  if (!user) return <Empty title="Sign in to continue" description="Choose a demo role to use your workspace." action={<Link className="button primary" href="/login">Sign in <ArrowRight size={16} /></Link>} />;
  if (!roles.includes(user.role)) return <Empty title="This workspace is for another role" description={`You are signed in as ${user.role}. Switch roles from the account menu to continue.`} />;
  return children;
}
export function PageHeader({ eyebrow, title, description, action }: { eyebrow?: string; title: string; description?: string; action?: React.ReactNode }) { return <div className="page-heading"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{description && <p className="muted">{description}</p>}</div>{action}</div>; }
export function FormField({ label, children, hint }: { label: string; children: React.ReactNode; hint?: string }) {
  const generatedId = useId();
  const control = isValidElement(children) ? children as ReactElement<{ id?: string; "aria-describedby"?: string }> : null;
  const id = control?.props.id || generatedId;
  return <div className="form-field"><label htmlFor={id}>{label}</label>{control ? cloneElement(control, { id, ...(hint ? { "aria-describedby": `${id}-hint` } : {}) }) : children}{hint && <small id={`${id}-hint`}>{hint}</small>}</div>;
}
