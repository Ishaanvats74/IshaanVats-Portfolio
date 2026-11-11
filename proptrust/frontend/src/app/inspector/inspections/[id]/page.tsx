"use client";

import { useParams } from "next/navigation";
import { RoleGuard } from "@/components/ui";
import InspectionWorkspace from "@/components/inspection-workspace";
export default function InspectionPage() { const { id } = useParams<{ id: string }>(); return <RoleGuard roles={["inspector", "admin"]}><InspectionWorkspace id={id} /></RoleGuard>; }
