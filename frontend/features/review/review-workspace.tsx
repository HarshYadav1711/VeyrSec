"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Check, Circle, CircleAlert, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Chip } from "@/components/ui/chip";
import { Dialog } from "@/components/ui/dialog";
import { useAttempt } from "@/features/shell/attempt-context";
import { api, ApiFailure } from "@/lib/api";
import type { Review } from "@/lib/types";

export function ReviewWorkspace({ attemptId }: { attemptId: string }) {
  const { store, slots, scenario, messages, attempt, readOnly, submitting, evidence } = useAttempt();
  const router = useRouter();
  const [review, setReview] = useState<Review | null>(null);
  const [loadErr, setLoadErr] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [submitErr, setSubmitErr] = useState<string | null>(null);
  const base = `/attempt/${attemptId}`;

  // Flush pending edits, then ask the server what is actually saved. Re-runs when saved revisions change.
  const sig = Object.values(slots).map((s) => `${s.kind}${s.code}${s.revision}${s.status === "saved" || s.status === "clean" ? "" : "!"}`).join("|");
  useEffect(() => {
    let live = true;
    void (async () => {
      if (!readOnly) await store.flushAll();
      try {
        const r = await api<Review>("GET", `/attempts/${attemptId}/review`);
        if (live) { setReview(r); setLoadErr(null); }
      } catch (e) { if (live) setLoadErr(e instanceof ApiFailure ? e.message : "Could not load the review."); }
    })();
    return () => { live = false; };
  }, [store, attemptId, sig, readOnly]);

  if (!scenario || !attempt) return null;
  const unsaved = Object.values(slots).filter((s) => ["dirty", "saving", "error", "conflict", "invalid", "incomplete"].includes(s.status));
  const blocking = unsaved.filter((s) => s.status !== "incomplete");
  const local = unsaved.filter((s) => s.status === "incomplete");
  const missing = review?.missing ?? [];
  const missingBy = (kind: string, code: string) => missing.filter((m) => m.kind === kind && m.code === code);
  const opened = attempt.opened_evidence.length;

  async function doSubmit() {
    setSubmitErr(null);
    const r = await store.submit(missing.length > 0);
    if (r.ok) { setConfirm(false); router.push(`${base}/summary`); }
    else setSubmitErr(r.message);
  }
  const where = (s: { kind: string; code: string }) => s.kind === "decision" ? `${base}/triage?f=${s.code}` : s.kind === "response" ? `${base}/inbox?m=${s.code}` : `${base}/vault?e=${s.code}`;
  const name = (s: { kind: string; code: string }) => s.kind === "decision" ? `Decision ${s.code}` : s.kind === "response" ? `Reply to ${messages.find((m) => m.code === s.code)?.sender ?? s.code}` : `Note on ${s.code}`;

  return (
    <main id="main" className="mx-auto max-w-4xl px-4 py-6 sm:px-6">
      <h1 className="heading-serif text-2xl">Review &amp; submit</h1>
      <p className="mt-1 max-w-prose text-fg-muted">This list comes from the server, so it shows what is actually saved, not what is on your screen.</p>

      {blocking.length > 0 && !readOnly && (
        <section role="alert" aria-labelledby="pending-h" className="mt-5 rounded-panel border border-warning/40 bg-warning-tint p-4">
          <h2 id="pending-h" className="flex items-center gap-2 font-semibold"><TriangleAlert size={16} className="text-warning" aria-hidden />Work that is not confirmed saved</h2>
          <ul className="mt-2 grid gap-1 text-sm">{blocking.map((s) => <li key={`${s.kind}${s.code}`}><Link className="underline" href={where(s)}>{name(s)}</Link>: {s.status === "saving" ? "saving…" : s.message ?? "unsaved edits"}</li>)}</ul>
          <Button className="mt-3" onClick={() => void store.flushAll()}>Save now</Button>
        </section>
      )}
      {local.length > 0 && !readOnly && (
        <section aria-labelledby="local-h" className="mt-5 rounded-panel border border-line bg-surface p-4">
          <h2 id="local-h" className="font-semibold">Unfinished drafts on this page only</h2>
          <p className="text-sm text-fg-muted">These cannot be saved until every required choice is made. They are not on the server and will <b>not</b> be part of your submission.</p>
          <ul className="mt-2 grid gap-2 text-sm">{local.map((s) => (
            <li key={`${s.kind}${s.code}`} className="flex flex-wrap items-center gap-3"><Link className="text-accent-strong underline" href={where(s)}>{name(s)}</Link>
              <button type="button" className="rounded-control border border-control px-2 py-1 text-xs hover:bg-paper" onClick={() => store.discard(s.kind, s.code)}>Discard draft</button></li>
          ))}</ul>
        </section>
      )}
      {loadErr && <p role="alert" className="mt-5 text-danger">{loadErr}</p>}

      <div className="mt-6 grid gap-8">
        <Group title="Evidence Vault" href={`${base}/vault`} summary={`${opened} of ${evidence.length} items opened`}>
          <Row state={opened > 0 ? "ok" : "info"} text={opened > 0 ? "Evidence opened. Opening more is optional; only cited items matter for the case." : "No evidence opened yet. You can only cite evidence you have opened."} />
        </Group>
        <Group title="Triage Workspace" href={`${base}/triage`} summary={`${scenario.findings.length - missing.filter((m) => m.kind === "decision").length} of ${scenario.findings.length} decisions saved`}>
          {scenario.findings.map((f) => {
            const m = missingBy("decision", f.code)[0];
            return <Row key={f.code} state={m ? "missing" : "ok"} href={`${base}/triage?f=${f.code}`} text={`${f.code} · ${f.title}`} meta={m ? "Not saved" : "Saved"} />;
          })}
        </Group>
        <Group title="Stakeholder Inbox" href={`${base}/inbox`} summary={`${messages.filter((m) => !missingBy("response_choices", m.code).length && !missingBy("response_reply", m.code).length).length} of ${messages.length} replies ready`}>
          {messages.map((m) => {
            const c = missingBy("response_choices", m.code)[0]; const r = missingBy("response_reply", m.code)[0];
            return <Row key={m.code} state={c || r ? "missing" : "ok"} href={`${base}/inbox?m=${m.code}`} text={`${m.sender} · ${m.subject}`}
              meta={c ? `${c.fields.length} position${c.fields.length > 1 ? "s" : ""} unanswered` : r ? "Reply not marked ready" : "Ready"} />;
          })}
        </Group>
      </div>

      <section aria-labelledby="submit-h" className="mt-10 border-t border-line pt-6">
        <h2 id="submit-h" className="heading-serif text-xl">Submit</h2>
        {readOnly ? (
          <p className="mt-2">This attempt was submitted. <Link href={`${base}/summary`} className="font-medium text-accent-strong underline">View results</Link></p>
        ) : (
          <>
            <p className="mt-2 max-w-prose text-sm text-fg-muted">{review?.notice ?? "Checking what is saved…"} Free-text replies and rationales are kept for human review and do not change the score.</p>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <Button variant={missing.length ? "warning" : "primary"} disabled={!review || blocking.length > 0 || submitting} onClick={() => { setSubmitErr(null); setConfirm(true); }}>
                {missing.length ? `Submit with ${missing.length} unanswered` : "Submit assessment"}
              </Button>
              {blocking.length > 0 && <span className="text-sm text-warning">Resolve unsaved work first.</span>}
            </div>
          </>
        )}
      </section>

      <Dialog open={confirm} onClose={() => setConfirm(false)} title={missing.length ? "Submit with unanswered items?" : "Submit your assessment?"}>
        <p className="text-sm">Submitting is <b>final</b>. Every workspace becomes read-only and your score is calculated once on the server.</p>
        {missing.length > 0 && (
          <div className="mt-3 rounded-control border border-warning/40 bg-warning-tint p-3 text-sm">
            <p className="font-medium">Unanswered items score zero:</p>
            <ul className="mt-1 list-disc pl-5">{missing.slice(0, 8).map((m, i) => <li key={i}>{m.message}</li>)}{missing.length > 8 && <li>and {missing.length - 8} more</li>}</ul>
          </div>
        )}
        {local.length > 0 && <p className="mt-3 text-sm text-warning">{local.length} unfinished local draft{local.length > 1 ? "s are" : " is"} not saved and will not be included.</p>}
        {submitErr && <p role="alert" className="mt-3 flex items-start gap-2 text-sm text-danger"><CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden />{submitErr}</p>}
        <div className="mt-5 flex justify-end gap-3">
          <Button onClick={() => setConfirm(false)}>Go back</Button>
          <Button variant="primary" disabled={submitting} onClick={() => void doSubmit()}>{submitting ? "Submitting…" : "Submit now"}</Button>
        </div>
      </Dialog>
    </main>
  );
}

function Group({ title, href, summary, children }: { title: string; href: string; summary: string; children: React.ReactNode }) {
  return (
    <section aria-label={title}>
      <div className="flex items-baseline justify-between gap-3 border-b border-line pb-2"><h2 className="text-base font-semibold">{title}</h2><Link href={href} className="text-sm text-accent-strong underline-offset-2 hover:underline">{summary}</Link></div>
      <ul className="divide-y divide-line">{children}</ul>
    </section>
  );
}
function Row({ state, text, meta, href }: { state: "ok" | "missing" | "info"; text: string; meta?: string; href?: string }) {
  const icon = state === "ok" ? <Check size={16} className="text-success" aria-hidden /> : state === "missing" ? <Circle size={16} className="text-warning" aria-hidden /> : <Circle size={16} className="text-fg-muted" aria-hidden />;
  const inner = <><span className="shrink-0">{icon}</span><span className="min-w-0 flex-1">{text}</span>{meta && <Chip tone={state === "ok" ? "success" : "warning"}>{meta}</Chip>}</>;
  return <li>{href ? <Link href={href} className="flex min-h-11 items-center gap-3 py-2 text-sm hover:bg-paper">{inner}</Link> : <div className="flex min-h-11 items-center gap-3 py-2 text-sm">{inner}</div>}</li>;
}
