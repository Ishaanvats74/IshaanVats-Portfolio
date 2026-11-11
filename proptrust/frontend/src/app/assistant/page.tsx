"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { MessageSquare, Send, Sparkles } from "lucide-react";
import { api, formatDate, humanize, notify } from "@/lib/api";
import type { AssistantResult, Page, Property } from "@/lib/types";
import { Badge, Button, ErrorState, PageHeader, RoleGuard, Skeleton, SourceChip } from "@/components/ui";

type ChatEntry = { role: "user" | "assistant"; content: string; result?: AssistantResult };
export default function AssistantPage() {
  const [messages, setMessages] = useState<ChatEntry[]>([]);
  const [input, setInput] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const properties = useQuery({ queryKey: ["property-options"], queryFn: () => api<Page<Property>>("/properties?pageSize=100") });
  async function send(text = input) {
    if (!text.trim() || pending) return;
    const next: ChatEntry[] = [...messages, { role: "user", content: text.trim() }];
    setMessages(next); setInput(""); setPending(true); setError(null);
    try {
      const result = await api<AssistantResult>("/assistant/chat", { method: "POST", body: { messages: next.slice(-18).map(m => ({ role: m.role, content: m.content })), propertyIds: selected } });
      setMessages([...next, { role: "assistant", content: result.answer, result }]);
    } catch (err) { setError(err as Error); notify((err as Error).message, "error"); }
    finally { setPending(false); }
  }
  return <RoleGuard roles={["buyer", "admin"]}><PageHeader eyebrow="Ask the evidence" title="A conversation, grounded." description="Ask about published reports. See every source and every tool the assistant used." /><div className="chat-container"><section className="card" style={{ marginBottom: 24 }}><div className="section-heading"><h3>Focus on a shortlist</h3><Badge>Optional · Up to 10 properties</Badge></div>{properties.error ? <ErrorState error={properties.error} /> : <div className="selection-list">{properties.data?.items.filter(p => p.status === "verified").map(p => <label key={p.id}><input type="checkbox" checked={selected.includes(p.id)} onChange={e => setSelected(e.target.checked ? [...selected, p.id].slice(0, 10) : selected.filter(id => id !== p.id))} />{p.title}</label>)}</div>}</section>{!messages.length && <div className="chat-intro"><MessageSquare size={35} strokeWidth={1.3} /><h2>Better questions. Clearer answers.</h2><p>Compare recorded conditions, explore trade-offs, or find the next question to ask the seller.</p><div className="suggestions">{["Compare these properties", "Rank these homes for reliable water and power", "What questions should I ask the seller?"].map(prompt => <Button tone="secondary" key={prompt} onClick={() => send(prompt)}>{prompt}<Sparkles size={12} /></Button>)}</div></div>}<div aria-live="polite">{messages.map((message, index) => <article className={`chat-message ${message.role}`} key={index}><div className="flex-between"><strong className="small-text">{message.role === "user" ? "You" : "PropTrust assistant"}</strong>{message.role === "assistant" && <SourceChip type="ai_generated" />}</div><p>{message.content}</p>{message.result && <><div className="citations">{message.result.citations.map((citation, i) => <Link className="citation" href={`/properties/${citation.propertyId}#factors`} key={i}>{properties.data?.items.find(p => p.id === citation.propertyId)?.title || citation.propertyId}{citation.inspectionDate ? ` · ${formatDate(citation.inspectionDate)}` : ""}{citation.reviewCount != null ? ` · ${citation.reviewCount} reviews` : ""} ↗</Link>)}</div><details className="tool-trace"><summary>What I looked up · {message.result.toolTrace.length} tools</summary>{message.result.toolTrace.map((tool, i) => <div className="stack-xs" key={i}><span>{tool.ok ? "✓" : "!"} {humanize(tool.tool)}</span><pre>{JSON.stringify(tool.args, null, 2)}</pre></div>)}</details></>}</article>)}{pending && <Skeleton rows={1} />}{error && <ErrorState error={error} />}</div><form className="chat-input" onSubmit={e => { e.preventDefault(); void send(); }}><textarea aria-label="Ask PropTrust" placeholder="Ask about the evidence behind a property…" value={input} maxLength={4000} onChange={e => setInput(e.target.value)} onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(); } }} /><Button aria-label="Send question" type="submit" disabled={!input.trim()} loading={pending}><Send size={17} /></Button></form><p className="muted tiny-text" style={{ textAlign: "center", marginTop: 14 }}>Published evidence only. Missing data stays missing. No legal, financial or medical advice.</p></div></RoleGuard>;
}
