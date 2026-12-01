"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { ArrowRight, Eye, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { CheckGroup, RadioGroup } from "@/components/ui/choice";
import { Chip } from "@/components/ui/chip";
import { Dialog } from "@/components/ui/dialog";
import { ConflictPrompt, SaveState } from "@/components/ui/save-state";
import { useAttempt } from "@/features/shell/attempt-context";
import { EvidenceViewer } from "@/features/vault/evidence-viewer";
import { emptyDecision } from "@/lib/attempt-state";
import { useMedia } from "@/lib/use-media";
import type { Finding, Payload } from "@/lib/types";
import { EVIDENCE_FIELD_MAX, fieldUi } from "./labels";

type Progress = "none" | "draft" | "partial" | "complete";
function progressOf(f: Finding, value: Payload | undefined, saved: boolean): Progress {
  if (!value) return "none";
  const req = f.fields.filter((x) => x.kind === "choice" || x.kind === "multi");
  const filled = req.filter((x) => (x.kind === "choice" ? value[x.name] !== "" : (value[x.name] as string[]).length > 0)).length;
  if (!saved) return filled === 0 && !(value.rationale as string) ? "none" : "draft";
  return filled === req.length ? "complete" : "partial";
}
const PROGRESS_UI = { none: ["neutral", "Not started"], draft: ["warning", "Draft, not saved"], partial: ["info", "In progress"], complete: ["success", "Complete"] } as const;

export function TriageWorkspace({ attemptId }: { attemptId: string }) {
  const { scenario, slots, attempt } = useAttempt();
  const param = useSearchParams().get("f");
  const [preview, setPreview] = useState<string | null>(null);
  const wide = useMedia("(min-width: 1280px)");
  if (!scenario || !attempt) return null;
  const findings = scenario.findings;
  const idx = Math.max(0, findings.findIndex((f) => f.code === param));
  const finding = findings[idx]!;
  const next = findings[idx + 1];
  const base = `/attempt/${attemptId}`;

  return (
    <main id="main" className="grid grid-cols-[minmax(0,1fr)] xl:grid-cols-[minmax(0,1fr)_26rem]">
      <div className="min-w-0 px-4 py-5 sm:px-6">
        <h1 className="heading-serif text-2xl">Triage Workspace</h1>
        <nav aria-label="Findings" className="-mx-4 mt-3 overflow-x-auto px-4 sm:mx-0 sm:px-0">
          <ol className="flex min-w-max gap-1 border-b border-line">
            {findings.map((f) => {
              const s = slots[`decision:${f.code}`];
              const p = progressOf(f, s?.value as Payload | undefined, (s?.revision ?? 0) > 0 && s?.status !== "incomplete");
              const active = f.code === finding.code;
              return (
                <li key={f.code}>
                  <Link href={`${base}/triage?f=${f.code}`} replace aria-current={active ? "step" : undefined}
                    className={`flex min-h-12 flex-col justify-center border-b-2 px-3 py-1 text-sm ${active ? "border-accent-strong font-semibold" : "border-transparent text-fg-muted hover:text-fg"}`}>
                    <span className="font-mono text-xs">{f.code}</span>
                    <span className="text-[11px] font-normal">{PROGRESS_UI[p][1]}</span>
                  </Link>
                </li>
              );
            })}
          </ol>
        </nav>
        <FindingForm key={finding.code} finding={finding} onPreview={setPreview} attemptId={attemptId} />
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
          {next ? <Link href={`${base}/triage?f=${next.code}`} replace className="inline-flex min-h-10 items-center gap-2 rounded-control border border-control bg-surface px-4 text-sm hover:bg-paper">Next: {next.code}<ArrowRight size={16} aria-hidden /></Link>
            : <Link href={`${base}/inbox`} className="inline-flex min-h-10 items-center gap-2 rounded-control bg-ink px-4 text-sm text-on-dark on-dark">Continue to inbox<ArrowRight size={16} aria-hidden /></Link>}
          <Link href={`${base}/review`} className="text-sm text-accent-strong underline-offset-2 hover:underline">Review &amp; submit</Link>
        </div>
      </div>

      <aside aria-label="Evidence preview" className="hidden border-l border-line bg-surface p-5 xl:block xl:sticky xl:top-[52px] xl:h-[calc(100dvh-52px)] xl:overflow-y-auto">
        {preview ? <EvidenceViewer code={preview} headingLevel={3} /> : <p className="text-sm text-fg-muted">Choose <b>Preview</b> next to an evidence item to read it here without leaving the finding.</p>}
      </aside>
      <Dialog side open={!!preview && !wide} onClose={() => setPreview(null)} title={preview ? `Evidence ${preview}` : "Evidence"}>
        {preview && <EvidenceViewer code={preview} headingLevel={3} />}
      </Dialog>
    </main>
  );
}

function FindingForm({ finding, onPreview, attemptId }: { finding: Finding; onPreview: (c: string) => void; attemptId: string }) {
  const { store, slots, readOnly, evidence, attempt } = useAttempt();
  const slot = slots[`decision:${finding.code}`];
  const value = (slot?.value as Payload | undefined) ?? emptyDecision(finding);
  const set = (name: string, v: unknown) => store.edit("decision", finding.code, { ...value, [name]: v }, name === "rationale");
  const opened = new Set(attempt?.opened_evidence ?? []);
  const missing = finding.fields.filter((f) => (f.kind === "choice" && value[f.name] === "") || (f.kind === "multi" && (value[f.name] as string[]).length === 0));
  const actions = (value.actions as string[] | undefined) ?? [];
  const escalate = (value.escalate_to as string[] | undefined) ?? [];
  const conflicts = [
    actions.includes("ACT-01") && actions.includes("ACT-05") && "Revoking the session and “monitor only” contradict each other; the server will not save both.",
    value.external_notification === "REFER_TO_COMPLIANCE" && !escalate.includes("COMPLIANCE") && "Referring the notification decision to Compliance requires escalating to Compliance.",
  ].filter(Boolean) as string[];

  return (
    <section aria-labelledby="finding-h" className="anim-in mt-5 grid max-w-3xl grid-cols-[minmax(0,1fr)] gap-6">
      <div>
        <p className="eyebrow text-fg-muted">{finding.code === "CASE" ? "Case decision" : `Finding ${finding.code}`}</p>
        <h2 id="finding-h" className="heading-serif mt-1 text-xl">{finding.title}</h2>
        <p className="mt-1 max-w-prose text-[15px] leading-relaxed text-fg-muted">{finding.prompt}</p>
      </div>
      {finding.fields.map((f) => {
        const ui = fieldUi(f);
        if (f.kind === "choice") {
          const short = (f.options ?? []).every((o) => o.label.length < 24);
          return <RadioGroup key={f.name} legend={ui.label} hint={ui.hint} options={f.options ?? []} value={value[f.name] as string} onChange={(v) => set(f.name, v)} disabled={readOnly} segmented={short} required />;
        }
        if (f.kind === "multi")
          return <CheckGroup key={f.name} legend={ui.label} hint={ui.hint} options={f.options ?? []} values={value[f.name] as string[]} onChange={(v) => set(f.name, v)} disabled={readOnly} required />;
        if (f.kind === "evidence") {
          const sel = value[f.name] as string[];
          return (
            <fieldset key={f.name} disabled={readOnly} className="min-w-0">
              <legend className="mb-1 text-sm font-semibold">{ui.label} <span className="ml-1 font-mono text-xs font-normal text-fg-muted">{sel.length}/{EVIDENCE_FIELD_MAX}</span></legend>
              {ui.hint && <p className="mb-2 text-sm text-fg-muted">{ui.hint}</p>}
              <ul className="divide-y divide-line rounded-control border border-line bg-surface">
                {evidence.map((e) => {
                  const on = sel.includes(e.code); const isOpen = opened.has(e.code);
                  const full = !on && sel.length >= EVIDENCE_FIELD_MAX;
                  return (
                    <li key={e.code} className="flex items-center gap-2 px-3 py-1.5 text-sm">
                      <label className={`flex min-h-9 min-w-0 flex-1 items-center gap-3 ${isOpen && !full ? "cursor-pointer" : "cursor-not-allowed text-fg-muted"}`}>
                        <input type="checkbox" checked={on} disabled={!isOpen || full} className="size-4 accent-[#1c1c28]"
                          onChange={() => set(f.name, on ? sel.filter((c) => c !== e.code) : [...sel, e.code])} />
                        <span className="shrink-0 whitespace-nowrap font-mono text-xs">{e.code}</span><span className="truncate">{e.title}</span>
                      </label>
                      {isOpen ? <button type="button" onClick={() => onPreview(e.code)} className="inline-flex min-h-9 shrink-0 items-center gap-1 rounded-control px-2 text-xs text-accent-strong hover:bg-paper"><Eye size={14} aria-hidden />Preview<span className="sr-only"> {e.code}</span></button>
                        : <Link href={`/attempt/${attemptId}/vault?e=${e.code}`} className="shrink-0 px-2 text-xs text-accent-strong underline-offset-2 hover:underline">Open in Vault<span className="sr-only"> {e.code} to cite it</span></Link>}
                    </li>
                  );
                })}
              </ul>
            </fieldset>
          );
        }
        return (
          <div key={f.name}>
            <label htmlFor={`${finding.code}-${f.name}`} className="mb-1 block text-sm font-semibold">{ui.label}</label>
            {ui.hint && <p className="mb-2 text-sm text-fg-muted">{ui.hint}</p>}
            <textarea id={`${finding.code}-${f.name}`} rows={4} maxLength={f.max_length ?? 2000} disabled={readOnly} value={value[f.name] as string}
              onChange={(e) => set(f.name, e.target.value)} className="w-full resize-y rounded-control border border-control bg-surface p-3 text-sm leading-relaxed disabled:bg-paper" />
          </div>
        );
      })}
      {conflicts.map((c) => <p key={c} role="note" className="flex items-start gap-2 rounded-control border border-warning/40 bg-warning-tint p-3 text-sm"><TriangleAlert size={16} className="mt-0.5 shrink-0 text-warning" aria-hidden />{c}</p>)}
      {slot?.status === "conflict" && <ConflictPrompt onServer={() => store.resolveConflict("decision", finding.code, "server")} onMine={() => store.resolveConflict("decision", finding.code, "mine")} />}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-control border border-line bg-surface px-3 py-2">
        <SaveState slot={slot} readOnly={readOnly} onRetry={() => store.retry("decision", finding.code)} />
        {!readOnly && missing.length > 0 && <span className="text-xs text-fg-muted">{missing.length} required {missing.length === 1 ? "choice" : "choices"} left: {missing.map((m) => fieldUi(m).label.split(" (")[0]).join(", ")}</span>}
        {!readOnly && missing.length === 0 && slot?.status !== "incomplete" && <Chip tone="success">All required choices made</Chip>}
        {!readOnly && slot?.status === "invalid" && <Button variant="secondary" onClick={() => store.retry("decision", finding.code)}>Try saving again</Button>}
      </div>
    </section>
  );
}
