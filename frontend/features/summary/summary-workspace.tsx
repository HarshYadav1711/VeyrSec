"use client";
import Link from "next/link";
import { Check, CircleDashed, CircleMinus, Info, Minus } from "lucide-react";
import { Chip } from "@/components/ui/chip";
import { useAttempt } from "@/features/shell/attempt-context";
import { utcDateTime } from "@/lib/format";
import type { Atom } from "@/lib/types";

const OUTCOME = {
  FULL: { tone: "success", label: "Full credit", icon: <Check size={12} aria-hidden /> },
  PARTIAL: { tone: "warning", label: "Partial credit", icon: <CircleMinus size={12} aria-hidden /> },
  NONE: { tone: "danger", label: "No credit", icon: <Minus size={12} aria-hidden /> },
} as const;

function Bar({ score, max }: { score: number; max: number }) {
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-line" role="presentation">
      <div className="h-full rounded-full bg-accent-strong transition-[width] duration-300" style={{ width: `${max ? (score / max) * 100 : 0}%` }} />
    </div>
  );
}

export function SummaryWorkspace({ attemptId }: { attemptId: string }) {
  const { result, readOnly, attempt, phase } = useAttempt();
  if (phase !== "ready" || !attempt) return null;
  if (!readOnly)
    return (
      <main id="main" className="mx-auto max-w-2xl p-6">
        <h1 className="heading-serif text-2xl">Results</h1>
        <p className="mt-2 text-fg-muted">Results appear after you submit. <Link className="text-accent-strong underline" href={`/attempt/${attemptId}/review`}>Go to review</Link></p>
      </main>
    );
  if (!result) return <main id="main" className="p-6" role="status" aria-live="polite">Loading your results…</main>;

  const answered = (a: Atom) => a.answered;
  return (
    <main id="main" className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
      <p className="eyebrow text-accent-strong">Assessment result · submitted {utcDateTime(result.finalized_at)}</p>
      <h1 className="heading-serif mt-1 text-3xl">Your results</h1>

      <section aria-labelledby="score-h" className="mt-6 grid gap-6 border-y border-line py-6 md:grid-cols-[14rem_1fr] md:gap-10">
        <div>
          <h2 id="score-h" className="eyebrow text-fg-muted">Overall score</h2>
          <p className="mt-1 font-mono text-6xl font-semibold leading-none tracking-tight"><span data-testid="total">{result.total}</span><span className="text-2xl text-fg-muted"> / {result.max_total}</span></p>
          <p className="mt-2 text-xs text-fg-muted">Earned {result.total} of {result.max_total} available points.</p>
        </div>
        <ul aria-label="Skill scores" className="grid content-center gap-4">
          {result.skills.map((s) => (
            <li key={s.key}>
              <div className="mb-1 flex flex-wrap items-baseline justify-between gap-2"><span className="font-medium">{s.name}</span>
                <span className="flex items-center gap-2"><Chip tone={s.band === "Strong" ? "success" : s.band === "Developing" ? "warning" : "danger"}>{s.band}</Chip><span className="font-mono text-sm">{s.score} / {s.max}</span></span></div>
              <Bar score={s.score} max={s.max} />
            </li>
          ))}
        </ul>
      </section>

      <div className="mt-8 grid gap-8 lg:grid-cols-3">
        <ListBlock title="Strengths" empty="No full-credit items this time." items={result.feedback.strengths.map((a) => ({ k: a.code, t: a.title, d: a.explanation, s: a.score !== undefined ? `${a.score}/${a.max}` : undefined }))} />
        <ListBlock title="Gaps" empty="No gaps: every item earned full credit." items={result.feedback.weaknesses.map((a) => ({ k: a.code, t: a.title, d: a.explanation, s: a.score !== undefined ? `${a.score}/${a.max}` : undefined }))} />
        <ListBlock title="What to do next" empty="Nothing to improve on this scenario." items={result.feedback.recommendations.map((r) => ({ k: r.code, t: r.code, d: r.text }))} />
      </div>

      <section aria-labelledby="crit-h" className="mt-10">
        <h2 id="crit-h" className="heading-serif text-xl">Criterion detail</h2>
        {result.skills.map((s) => (
          <div key={s.key} className="mt-6">
            <h3 className="flex items-baseline justify-between border-b border-ink pb-1 text-base font-semibold"><span>{s.key} · {s.name}</span><span className="font-mono text-sm">{s.score}/{s.max}</span></h3>
            {result.criteria.filter((c) => c.skill === s.key).map((c) => (
              <div key={c.code} className="mt-3">
                <p className="flex justify-between text-sm font-medium"><span><span className="font-mono text-xs text-fg-muted">{c.code}</span> {c.title}</span><span className="font-mono">{c.score}/{c.max}</span></p>
                <ul className="mt-1 divide-y divide-line border-y border-line">
                  {c.atoms.map((a) => {
                    const o = OUTCOME[a.outcome];
                    return (
                      <li key={a.code} className="grid gap-1 py-2 text-sm sm:grid-cols-[minmax(0,1fr)_auto] sm:gap-x-4">
                        <div><p className="font-medium">{a.title} <span className="font-mono text-xs text-fg-muted">{a.code}</span></p>
                          <p className="text-fg-muted">{a.explanation}</p>
                          {a.outcome !== "FULL" && <p className="mt-0.5 text-fg">Next time: {a.hint}</p>}</div>
                        <p className="flex items-start gap-2 sm:justify-end">
                          {!answered(a) ? <Chip icon={<CircleDashed size={12} aria-hidden />}>Not answered</Chip> : <Chip tone={o.tone} icon={o.icon}>{o.label}</Chip>}
                          <span className="font-mono">{a.score}/{a.max}</span></p>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ))}
          </div>
        ))}
      </section>

      {result.unanswered.length > 0 && (
        <section aria-labelledby="un-h" className="mt-8"><h2 id="un-h" className="text-base font-semibold">Submitted unanswered</h2>
          <ul className="mt-1 list-disc pl-5 text-sm text-fg-muted">{result.unanswered.map((u, i) => <li key={i}>{u.message}</li>)}</ul></section>
      )}

      <section aria-labelledby="lim-h" className="mt-10 rounded-panel border border-info/30 bg-info-tint p-4">
        <h2 id="lim-h" className="flex items-center gap-2 text-base font-semibold"><Info size={16} className="text-info" aria-hidden />How to read this score</h2>
        <ul className="mt-2 grid gap-1 pl-5 text-sm list-disc">
          {result.feedback.disclosures.map((d) => <li key={d}>{d}</li>)}
          <li>The score was calculated once on the server from your saved answers with fixed rules. No AI model was involved.</li>
        </ul>
        <p className="mt-3 break-all font-mono text-xs text-fg-muted">{result.rubric} · engine {result.engine_version} · snapshot sha256 {result.snapshot_sha256.slice(0, 16)}…</p>
      </section>
      <p className="mt-6 text-sm"><Link href="/" className="text-accent-strong underline">Back to briefing</Link></p>
    </main>
  );
}

function ListBlock({ title, items, empty }: { title: string; empty: string; items: { k: string; t: string; d?: string; s?: string }[] }) {
  return (
    <section aria-label={title}>
      <h2 className="eyebrow border-b border-line pb-1 text-fg-muted">{title}</h2>
      {items.length === 0 ? <p className="mt-2 text-sm text-fg-muted">{empty}</p> : (
        <ul className="mt-2 grid gap-3">{items.map((i) => (
          <li key={i.k + i.t} className="text-sm"><p className="font-medium">{i.t} {i.s && <span className="font-mono text-xs text-fg-muted">{i.s}</span>}</p>{i.d && <p className="text-fg-muted">{i.d}</p>}</li>
        ))}</ul>
      )}
    </section>
  );
}
