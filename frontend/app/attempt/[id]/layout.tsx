import type { ReactNode } from "react";
import { AttemptShell } from "@/features/shell/attempt-shell";

export default async function AttemptLayout({ children, params }: { children: ReactNode; params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <AttemptShell id={id}>{children}</AttemptShell>;
}
