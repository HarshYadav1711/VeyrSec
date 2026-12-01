import { ShieldCheck } from "lucide-react";
import { StartPanel } from "@/features/briefing/start-panel";
import type { ScenarioCard } from "@/lib/types";

export const dynamic = "force-dynamic";
const API = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";

async function loadScenario(): Promise<ScenarioCard | null> {
  try {
    const r = await fetch(`${API}/api/scenarios/glass-ledger`, { cache: "no-store" });
    return r.ok ? ((await r.json()) as ScenarioCard) : null;
  } catch {
    return null;
  }
}

const WORKSPACES = [
  ["Evidence Vault", "Open the logs, policies and records. Keep notes. Only evidence you have opened can be cited."],
  ["Triage Workspace", "Classify four findings, then rate the case, choose containment and decide who is escalated."],
  ["Stakeholder Inbox", "Three colleagues need different things. Choose your position on each question and write a reply."],
  ["Review and submit", "Check what is unanswered, then submit once. Submission is final."],
];

export default async function Briefing() {
  const sc = await loadScenario();
  return (
    <>
      <header className="on-dark bg-ink text-on-dark">
        <div className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-3 sm:px-6">
          <ShieldCheck size={20} className="text-accent" aria-hidden />
          <span className="font-semibold tracking-tight">VeyrSec</span>
          <span className="ml-auto rounded-control border border-white/15 bg-ink-soft px-1.5 py-0.5 text-xs font-medium">SIMULATED</span>
        </div>
      </header>
      <main id="main" className="mx-auto grid max-w-6xl gap-10 px-4 py-10 sm:px-6 lg:grid-cols-[minmax(0,1fr)_22rem] lg:py-14">
        {!sc ? (
          <section className="lg:col-span-2" role="alert">
            <h1 className="heading-serif text-3xl">The assessment service is not reachable</h1>
            <p className="mt-3 max-w-prose text-fg-muted">The scenario could not be loaded. Nothing has been lost. Reload this page in a moment.</p>
          </section>
        ) : (
          <>
            <section aria-labelledby="case-title" className="min-w-0">
              <p className="eyebrow text-accent-strong">Case VS-GL-01 · Cybersecurity &amp; compliance analyst</p>
              <h1 id="case-title" className="heading-serif mt-2 text-4xl leading-[1.1] sm:text-[2.6rem]">{sc.title}</h1>
              <p className="mt-5 max-w-prose text-base leading-relaxed">{sc.briefing.summary}</p>
              <dl className="mt-6 grid max-w-prose grid-cols-[8rem_1fr] gap-x-4 gap-y-2 border-y border-line py-4 text-sm">
                <dt className="text-fg-muted">Organisation</dt><dd>{sc.briefing.organisation}</dd>
                <dt className="text-fg-muted">Your role</dt><dd>{sc.briefing.role}</dd>
                <dt className="text-fg-muted">Case date</dt><dd className="font-mono text-[13px]">{sc.briefing.case_date} · opens {sc.briefing.case_opens_utc} {sc.briefing.timezone}</dd>
              </dl>
              <h2 className="heading-serif mt-8 text-xl">What you will do</h2>
              <ol className="mt-3 max-w-prose divide-y divide-line border-y border-line">
                {WORKSPACES.map(([t, d], i) => (
                  <li key={t} className="flex gap-4 py-3"><span className="font-mono text-sm text-fg-muted">{i + 1}</span><div><p className="font-medium">{t}</p><p className="text-sm text-fg-muted">{d}</p></div></li>
                ))}
              </ol>
              <p className="mt-5 max-w-prose rounded-control border border-info/30 bg-info-tint p-3 text-sm text-fg">{sc.briefing.simulated_notice}</p>
              <div className="mt-8"><StartPanel /></div>
            </section>
            <aside className="grid content-start gap-8 lg:border-l lg:border-line lg:pl-8" aria-label="Scenario contents">
              <section aria-labelledby="ev-h">
                <h2 id="ev-h" className="eyebrow text-fg-muted">Included evidence ({sc.evidence.length})</h2>
                <ul className="mt-2 divide-y divide-line border-y border-line text-sm">
                  {sc.evidence.map((e) => (
                    <li key={e.code} className="flex gap-3 py-2"><span className="w-14 shrink-0 whitespace-nowrap pt-0.5 font-mono text-xs text-fg-muted">{e.code}</span><span>{e.title}</span></li>
                  ))}
                </ul>
              </section>
              <section aria-labelledby="sk-h">
                <h2 id="sk-h" className="eyebrow text-fg-muted">Assessed skills</h2>
                <ul className="mt-2 divide-y divide-line border-y border-line text-sm">
                  {sc.skills.map((s) => (
                    <li key={s.key} className="py-2"><p className="flex justify-between font-medium"><span>{s.name}</span><span className="font-mono text-xs text-fg-muted">{s.max} pts</span></p><p className="text-fg-muted">{s.description}</p></li>
                  ))}
                </ul>
                <p className="mt-2 text-xs text-fg-muted">Skill names and weights are VeyrSec working definitions; they are not confirmed by any employer. Scenario version {sc.version}.</p>
              </section>
            </aside>
          </>
        )}
      </main>
    </>
  );
}
