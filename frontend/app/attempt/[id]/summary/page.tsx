import type { Metadata } from "next";
import { SummaryWorkspace } from "@/features/summary/summary-workspace";

export const metadata: Metadata = { title: "Results" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SummaryWorkspace attemptId={id} />;
}
