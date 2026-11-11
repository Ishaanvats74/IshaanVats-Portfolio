"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Plus } from "lucide-react";
import { api } from "@/lib/api";
import type { InspectionRequest, Property } from "@/lib/types";
import { useAction, useUser } from "./providers";
import { Button, FormField, Modal } from "./ui";

export function RequestInspection({ propertyId, compact = false }: { propertyId: string; compact?: boolean }) {
  const user = useUser();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const request = useAction((targetDate: string) => api<InspectionRequest>(`/properties/${propertyId}/inspection-requests`, { method: "POST", body: targetDate ? { targetDate: new Date(targetDate).toISOString() } : {} }), "Inspection requested. An administrator will assign an inspector.", () => setOpen(false));
  if (user?.role === "inspector") return null;
  return <><Button tone={compact ? "ghost" : "primary"} onClick={() => user ? setOpen(true) : router.push("/login")}>{compact ? "Request inspection" : "Request an inspection"}<ArrowRight size={14} /></Button><Modal open={open} onOpenChange={setOpen} title="A closer look at this home" description="Your request goes to the admin team. An assigned inspector will visit, review the evidence and approve the final report."><form className="stack" onSubmit={e => { e.preventDefault(); request.mutate(String(new FormData(e.currentTarget).get("targetDate") || "")); }}><FormField label="Preferred visit date (optional)"><input name="targetDate" type="datetime-local" /></FormField><div className="dialog-actions"><Button type="button" tone="secondary" onClick={() => setOpen(false)}>Cancel</Button><Button type="submit" loading={request.isPending}>Send request<ArrowRight size={16} /></Button></div></form></Modal></>;
}

export function AddProperty() {
  const user = useUser();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const action = useAction((body: Record<string, FormDataEntryValue>) => api<Property>("/properties", { method: "POST", body }), "Property added as unverified", property => { setOpen(false); router.push(`/properties/${property.id}`); });
  return <><Button tone="secondary" onClick={() => user ? setOpen(true) : router.push("/login")}><Plus size={15} />Add a property</Button><Modal open={open} onOpenChange={setOpen} title="Add an unlisted property" description="It stays private to you and the administrator until an inspection is published."><form className="stack" onSubmit={e => { e.preventDefault(); action.mutate(Object.fromEntries(new FormData(e.currentTarget))); }}><div className="form-grid"><div className="field-wide"><FormField label="Property name"><input name="title" required maxLength={150} placeholder="Society or building name" /></FormField></div><div className="field-wide"><FormField label="Address"><input name="address" required maxLength={300} placeholder="Street and building address" /></FormField></div><FormField label="Locality"><input name="locality" required maxLength={100} /></FormField><FormField label="City"><input name="city" required maxLength={100} /></FormField><FormField label="Property type"><select name="type"><option value="apartment">Apartment</option><option value="villa">Villa</option><option value="house">House</option><option value="plot">Plot</option></select></FormField></div><div className="dialog-actions"><Button type="submit" loading={action.isPending}>Add property<ArrowRight size={16} /></Button></div></form></Modal></>;
}
