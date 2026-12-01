import { Suspense } from "react";
import type { Metadata } from "next";
import { InboxWorkspace } from "@/features/inbox/inbox-workspace";

export const metadata: Metadata = { title: "Stakeholder Inbox" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Suspense fallback={null}><InboxWorkspace attemptId={id} /></Suspense>;
}
