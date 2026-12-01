"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowRight, RefreshCw } from "lucide-react";
import { ApiFailure, currentAttempt, startAttempt } from "@/lib/api";
import type { AttemptState } from "@/lib/types";

type Phase = { k: "checking" } | { k: "none" } | { k: "have"; a: AttemptState } | { k: "down"; msg: string };

export function StartPanel() {
  const router = useRouter();
  const [phase, setPhase] = useState<Phase>({ k: "checking" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const probe = () => currentAttempt().then((a): Phase => ({ k: "have", a })).catch((e: unknown): Phase =>
    e instanceof ApiFailure && (e.status === 401 || e.status === 404) ? { k: "none" } : { k: "down", msg: e instanceof ApiFailure ? e.message : "Unexpected error." });
  const check = () => { setPhase({ k: "checking" }); void probe().then(setPhase); };
  useEffect(() => { let live = true; void probe().then((p) => { if (live) setPhase(p); }); return () => { live = false; }; }, []);

  async function start() {
    if (busy) return; // double-click guard; the server also returns the existing attempt
    setBusy(true); setErr(null);
    try {
      const a = await startAttempt();
      router.push(`/attempt/${a.id}/vault`);
    } catch (e) {
      setErr(e instanceof ApiFailure ? (e.status === 429 ? "Too many attempts started from this address. Try again later." : e.message) : "Could not start.");
      setBusy(false);
    }
  }

  if (phase.k === "checking") return <p role="status" className="text-sm text-fg-muted">Checking for an existing attempt…</p>;
  if (phase.k === "down")
    return (
      <div className="grid gap-3">
        <p role="alert" className="text-sm text-danger">The assessment service is unavailable: {phase.msg}</p>
        <button type="button" onClick={check} className="inline-flex min-h-10 w-fit items-center gap-2 rounded-control border border-control bg-surface px-4 text-sm"><RefreshCw size={16} aria-hidden />Try again</button>
      </div>
    );
  const submitted = phase.k === "have" && phase.a.status === "SUBMITTED";
  return (
    <div className="grid gap-3">
      {phase.k === "have" && !submitted && (
        <>
          <p className="text-sm text-fg-muted">An attempt in progress was found in this browser (started {new Date(phase.a.created_at + "Z").toLocaleString("en-GB", { timeZone: "UTC" })} UTC).</p>
          <Link href={`/attempt/${phase.a.id}/vault`} className="on-dark inline-flex min-h-11 w-fit items-center gap-2 rounded-control bg-ink px-5 text-sm font-medium text-on-dark hover:bg-ink-soft">Resume assessment<ArrowRight size={16} aria-hidden /></Link>
        </>
      )}
      {submitted && phase.k === "have" && (
        <>
          <p className="text-sm text-fg-muted">Your last attempt was submitted and is read-only.</p>
          <div className="flex flex-wrap gap-3">
            <Link href={`/attempt/${phase.a.id}/summary`} className="on-dark inline-flex min-h-11 items-center gap-2 rounded-control bg-ink px-5 text-sm font-medium text-on-dark hover:bg-ink-soft">View results<ArrowRight size={16} aria-hidden /></Link>
            <button type="button" disabled={busy} onClick={start} className="min-h-11 rounded-control border border-control bg-surface px-5 text-sm hover:bg-paper disabled:opacity-60">Start a new attempt</button>
          </div>
        </>
      )}
      {phase.k === "none" && (
        <button type="button" disabled={busy} onClick={start} className="on-dark inline-flex min-h-11 w-fit items-center gap-2 rounded-control bg-ink px-5 text-sm font-medium text-on-dark hover:bg-ink-soft disabled:opacity-60">
          {busy ? "Starting…" : "Start assessment"}<ArrowRight size={16} aria-hidden />
        </button>
      )}
      {err && <p role="alert" className="text-sm text-danger">{err}</p>}
      <p className="max-w-prose text-xs text-fg-muted">Your progress is saved on the server and tied to this browser through a cookie. No account or personal details are needed; clearing cookies or switching browsers means the attempt cannot be resumed.</p>
    </div>
  );
}
