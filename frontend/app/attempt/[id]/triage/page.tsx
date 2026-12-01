import { Suspense } from "react";
import type { Metadata } from "next";
import { TriageWorkspace } from "@/features/triage/triage-workspace";

export const metadata: Metadata = { title: "Triage Workspace" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Suspense fallback={null}><TriageWorkspace attemptId={id} /></Suspense>;
}
