import { Suspense } from "react";
import type { Metadata } from "next";
import { VaultWorkspace } from "@/features/vault/vault-workspace";

export const metadata: Metadata = { title: "Evidence Vault" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Suspense fallback={null}><VaultWorkspace attemptId={id} /></Suspense>;
}
