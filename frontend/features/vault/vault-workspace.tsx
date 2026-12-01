"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { ArrowLeft, Check, Search, StickyNote } from "lucide-react";
import { Chip } from "@/components/ui/chip";
import { useAttempt } from "@/features/shell/attempt-context";
import { citationsFor } from "@/lib/citations";
import { useMedia } from "@/lib/use-media";
import { utcTime } from "@/lib/format";
import { EvidenceViewer } from "./evidence-viewer";
import { NotesPanel } from "./notes-panel";

export function VaultWorkspace({ attemptId }: { attemptId: string }) {
  const { evidence, attempt, scenario, slots } = useAttempt();
  const router = useRouter();
  const selected = useSearchParams().get("e");
  const [q, setQ] = useState("");
  const xl = useMedia("(min-width: 1536px)"); // one NotesPanel in the DOM: beside the viewer from 1536px, below it otherwise (a log table needs ~800px)
  const listRef = useRef<HTMLUListElement>(null);
  const base = `/attempt/${attemptId}/vault`;

  // On wide screens open the first item so the viewer is never an empty pane.
  useEffect(() => {
    if (!selected && evidence[0] && window.matchMedia("(min-width: 1024px)").matches) router.replace(`${base}?e=${evidence[0].code}`);
  }, [selected, evidence, router, base]);

  const filtered = useMemo(() => {
    const n = q.trim().toLowerCase();
    return n ? evidence.filter((e) => `${e.code} ${e.title} ${e.source} ${e.type}`.toLowerCase().includes(n)) : evidence;
  }, [evidence, q]);

  function onKeys(e: KeyboardEvent) {
    if (!["ArrowDown", "ArrowUp", "j", "k"].includes(e.key) || (e.target as HTMLElement).tagName === "INPUT") return;
    const links = [...(listRef.current?.querySelectorAll<HTMLAnchorElement>("a") ?? [])];
    const i = links.indexOf(document.activeElement as HTMLAnchorElement);
    const next = links[e.key === "ArrowDown" || e.key === "j" ? Math.min(i + 1, links.length - 1) : Math.max(i - 1, 0)];
    if (next) { e.preventDefault(); next.focus(); }
  }

  if (!scenario || !attempt) return null;
  const meta = evidence.find((e) => e.code === selected);
  const cites = meta ? citationsFor(meta.code, scenario.findings, slots) : [];

  return (
    <main id="main" className="grid grid-cols-[minmax(0,1fr)] lg:h-[calc(100dvh-52px)] lg:grid-cols-[19rem_minmax(0,1fr)] 2xl:grid-cols-[19rem_minmax(0,1fr)_18.5rem]">
      <section aria-labelledby="vault-h" className={`${selected ? "hidden lg:flex" : "flex"} min-h-0 flex-col border-line bg-surface lg:border-r`}>
        <div className="border-b border-line p-4">
          <h1 id="vault-h" className="heading-serif text-2xl">Evidence Vault</h1>
          <p className="mt-1 text-sm text-fg-muted">{attempt.opened_evidence.length} of {evidence.length} items opened. Open an item to cite it.</p>
          <div className="relative mt-3">
            <label htmlFor="vault-q" className="sr-only">Filter evidence by ID, title or source</label>
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-fg-muted" aria-hidden />
            <input id="vault-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape") setQ(""); }}
              placeholder="Filter: EV-003, policy, CRM…" className="min-h-10 w-full rounded-control border border-control bg-surface pl-9 pr-3 text-sm" />
          </div>
        </div>
        <ul ref={listRef} onKeyDown={onKeys} aria-label="Evidence items" className="min-h-0 flex-1 divide-y divide-line overflow-y-auto">
          {filtered.length === 0 && <li className="p-4 text-sm text-fg-muted">No items match “{q}”. Clear the filter to see all {evidence.length}.</li>}
          {filtered.map((e) => {
            const opened = attempt.opened_evidence.includes(e.code);
            const active = e.code === selected;
            const noted = !!(slots[`note:${e.code}`]?.value as string | undefined)?.trim();
            const cited = citationsFor(e.code, scenario.findings, slots);
            return (
              <li key={e.code}>
                <Link href={`${base}?e=${e.code}`} aria-current={active ? "true" : undefined}
                  className={`block border-l-[3px] px-4 py-3 text-sm transition-colors ${active ? "border-accent-strong bg-paper" : "border-transparent hover:bg-paper/70"}`}>
                  <span className="flex items-center gap-2"><span className="font-mono text-xs text-fg-muted">{e.code}</span><span className="text-xs uppercase tracking-wide text-fg-muted">{e.type}</span>
                    <span className="ml-auto flex items-center gap-2 text-xs">
                      {noted && <span title="Has notes" className="inline-flex items-center gap-0.5 text-fg-muted"><StickyNote size={13} aria-hidden /><span className="sr-only">Has notes</span></span>}
                      {opened ? <span className="inline-flex items-center gap-0.5 text-success"><Check size={13} aria-hidden />Opened</span> : <span className="text-fg-muted">Not opened</span>}
                    </span></span>
                  <span className="mt-0.5 block font-medium leading-snug">{e.title}</span>
                  <span className="mt-0.5 block text-xs text-fg-muted">{e.source}{e.occurred_at ? ` · ${utcTime(e.occurred_at)}` : ""}</span>
                  {cited.length > 0 && <span className="mt-1 block text-xs text-accent-strong">Cited in {cited.map((c) => c.label).join(", ")}</span>}
                </Link>
              </li>
            );
          })}
        </ul>
      </section>

      <section aria-label="Evidence viewer" className={`${selected ? "block" : "hidden lg:block"} min-h-0 min-w-0 overflow-y-auto p-4 sm:p-6`}>
        {!meta ? (
          <p className="text-fg-muted">Select an evidence item to read it.</p>
        ) : (
          <div key={meta.code} className="anim-in mx-auto max-w-4xl">
            <Link href={base} className="mb-3 inline-flex min-h-10 items-center gap-1 text-sm text-accent-strong lg:hidden"><ArrowLeft size={16} aria-hidden />All evidence</Link>
            <EvidenceViewer code={meta.code} />
            <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-line pt-4 text-sm">
              <span className="text-fg-muted">Cited in:</span>
              {cites.length === 0 && <span className="text-fg-muted">no finding yet</span>}
              {cites.map((c) => (
                <Link key={c.label} href={`/attempt/${attemptId}/triage?f=${c.finding}`} className="inline-flex min-h-8 items-center"><Chip tone="info">{c.label}</Chip></Link>
              ))}
              <Link href={`/attempt/${attemptId}/triage`} className="ml-auto text-accent-strong underline-offset-2 hover:underline">Go to triage</Link>
            </div>
            {!xl && <div className="mt-5"><NotesPanel code={meta.code} /></div>}
          </div>
        )}
      </section>

      {meta && xl && (
        <aside aria-label="Notes" className="min-h-0 overflow-y-auto border-l border-line bg-surface p-4"><NotesPanel code={meta.code} /></aside>
      )}
    </main>
  );
}
