"use client";

import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { formatDate, formatScore } from "@/lib/api";
import { factorKeys, factorLabels, type FactorKey, type Inspection } from "@/lib/types";
import { Empty } from "./ui";

export default function HistoryChart({ inspections }: { inspections: Inspection[] }) {
  const [factor, setFactor] = useState<FactorKey>("water_supply");
  const data = inspections.map(i => ({ date: formatDate(i.visitedAt), score: i.reconciliation.find(r => r.factor === factor)?.finalScore ?? i.factors[factor]?.score ?? null, season: i.season }));
  const available = data.filter(d => d.score != null);
  const change = available.length > 1 ? (available.at(-1)?.score || 0) - (available[0]?.score || 0) : 0;
  return <><div className="section-heading"><div><h2>A history, not a snapshot.</h2><p>How recorded conditions have changed across visits.</p></div><select className="filter-select" aria-label="History factor" value={factor} onChange={e => setFactor(e.target.value as FactorKey)}>{factorKeys.map(k => <option key={k} value={k}>{factorLabels[k]}</option>)}</select></div>{available.length ? <><div className="inline-actions"><span className="badge teal">{change > 0 ? <ArrowUpRight size={13} /> : change < 0 ? <ArrowDownRight size={13} /> : <Minus size={13} />}{available.length > 1 ? `${change > 0 ? "+" : ""}${change.toFixed(1)} · ${change > 0 ? "Improving" : change < 0 ? "Lower in latest visit" : "Stable"}` : "One visit recorded"}</span><span className="muted tiny-text">Each visit reflects its own season and time.</span></div><div className="history-chart" role="img" aria-label={`${factorLabels[factor]} history: ${data.map(d => `${d.date}, score ${formatScore(d.score)}`).join("; ")}`}><ResponsiveContainer width="100%" height="100%"><LineChart data={data} margin={{ top: 16, right: 18, bottom: 4, left: -26 }}><CartesianGrid stroke="var(--line)" strokeDasharray="3 5" vertical={false} /><XAxis dataKey="date" stroke="var(--muted)" fontSize={10} tickLine={false} axisLine={false} dy={10} /><YAxis domain={[0, 5]} ticks={[0, 1, 2, 3, 4, 5]} stroke="var(--muted)" fontSize={10} tickLine={false} axisLine={false} /><Tooltip contentStyle={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, fontSize: 11 }} /><Line dataKey="score" name={factorLabels[factor]} stroke="var(--accent)" strokeWidth={2} dot={{ r: 4, fill: "var(--surface)", strokeWidth: 2 }} activeDot={{ r: 6 }} isAnimationActive={false} /></LineChart></ResponsiveContainer></div></> : <Empty compact title="No history for this factor" description="Future published visits will add measurements to this chart." />}</>;
}
