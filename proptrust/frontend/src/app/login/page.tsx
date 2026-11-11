"use client";

import { useRouter } from "next/navigation";
import { ArrowRight, ClipboardCheck, House, ShieldCheck, Users } from "lucide-react";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, authStore } from "@/lib/api";
import type { User } from "@/lib/types";
import { useAction } from "@/components/providers";
import { Badge, ErrorState, SourceChip } from "@/components/ui";

export default function Login() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [inspector, setInspector] = useState("sample-inspector-1");
  const login = useAction((id: string) => api<{ access_token: string; user: User }>("/auth/demo-login", { method: "POST", body: { userId: id }, public: true }), "Signed in", result => {
    queryClient.clear(); authStore.set(result.user, result.access_token);
    router.push(result.user.role === "admin" ? "/admin/requests" : result.user.role === "inspector" ? "/inspector/assignments" : "/properties");
  });
  return <div className="login-layout"><section className="login-intro"><Badge tone="teal"><ShieldCheck size={12} />Property intelligence, with accountability</Badge><h1>Know the home.<br /><em>Understand<br />the evidence.</em></h1><p>Look beyond the listing. Independent inspections, resident experiences and agent research bring the everyday reality of a property into focus.</p><div className="login-evidence"><SourceChip type="observed" /><SourceChip type="resident_reported" /><SourceChip type="web_researched" /></div><div className="login-trust"><span>01 · Evidence stays traceable</span><span>02 · People stay accountable</span></div></section><section className="card login-panel"><div className="eyebrow">Explore the working demo</div><h2>A clearer view starts here.</h2><p>Choose a role to explore the complete workflow.</p><div className="stack-sm"><button className="role-card" disabled={login.isPending} onClick={() => login.mutate("sample-buyer-1")}><span className="role-icon"><House size={21} strokeWidth={1.5} /></span><span><strong>I’m a home buyer</strong><small>Discover, compare and ask better questions.</small></span><ArrowRight size={17} /></button><button className="role-card" disabled={login.isPending} onClick={() => login.mutate(inspector)}><span className="role-icon"><ClipboardCheck size={21} strokeWidth={1.5} /></span><span><strong>I’m an inspector</strong><small>Record evidence. Resolve differences. Publish.</small></span><ArrowRight size={17} /></button><label className="form-field"><span className="sr-only">Demo inspector account</span><select aria-label="Demo inspector account" value={inspector} onChange={e => setInspector(e.target.value)}><option value="sample-inspector-1">Cedar Demo · Inspector 1</option><option value="sample-inspector-2">Maple Demo · Inspector 2 · Seeded conflict</option></select></label><button className="role-card" disabled={login.isPending} onClick={() => login.mutate("sample-admin")}><span className="role-icon"><Users size={21} strokeWidth={1.5} /></span><span><strong>I’m an administrator</strong><small>Coordinate inspections and review quality.</small></span><ArrowRight size={17} /></button>{login.error && <ErrorState error={login.error} />}<p className="login-disclaimer">This is a sample-data demonstration. Demo role access is intentionally open. Scores describe recorded evidence; they are not legal, financial or medical advice.</p></div></section></div>;
}
