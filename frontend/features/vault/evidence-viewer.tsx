"use client";
import { useEffect, useMemo, useState } from "react";
import { RefreshCw } from "lucide-react";
import { Chip } from "@/components/ui/chip";
import { utcTime } from "@/lib/format";
import type { EvidenceDetail } from "@/lib/types";
import { useAttempt } from "@/features/shell/attempt-context";

const TYPE_LABEL: Record<string, string> = { log: "Log", policy: "Policy", message: "Message", record: "Record", procedure: "Procedure", alert: "Alert", document: "Document" };

/** Splits an aligned text log (columns separated by 2+ spaces) into a real table; anything else stays text. */
function parseLog(content: string) {
  const lines = content.split("\n");
  const cells = lines.map((l) => l.trim().split(/\s{2,}/));
  const hi = cells.findIndex((c) => c.length >= 5);
  if (hi < 0) return null;
  const n = cells[hi]!.length;
  const rows: string[][] = [];
  let i = hi + 1;
  for (; i < lines.length && cells[i]!.length === n; i++) rows.push(cells[i]!);
  if (rows.length < 2) return null;
  return { head: cells[hi]!, rows, before: lines.slice(0, hi).join("\n").trim(), after: lines.slice(i).join("\n").trim() };
}

function LogTable({ content, title }: { content: string; title: string }) {
  const p = useMemo(() => parseLog(content), [content]);
  if (!p) return <pre className="whitespace-pre-wrap font-mono text-[12.5px] leading-[1.45]">{content}</pre>;
  return (
    <div>
      {p.before && <p className="mb-2 whitespace-pre-wrap text-sm">{p.before}</p>}
      <div role="region" aria-label={`${title}, scrollable table`} tabIndex={0} className="scroll-shadow overflow-x-auto rounded-control border border-line">
        <table className="w-full min-w-max border-collapse font-mono text-[12.5px] leading-[1.45]">
          <thead><tr>{p.head.map((h) => <th key={h} scope="col" className="border-b border-line bg-paper px-3 py-2 text-left font-semibold text-fg-muted">{h}</th>)}</tr></thead>
          <tbody>{p.rows.map((r, ri) => <tr key={ri} className="border-b border-line/70 last:border-0 odd:bg-white even:bg-paper/60">{r.map((c, ci) => <td key={ci} className="whitespace-nowrap px-3 py-1.5">{c}</td>)}</tr>)}</tbody>
        </table>
      </div>
      {p.after && <p className="mt-3 whitespace-pre-wrap border-l-2 border-line pl-3 text-sm text-fg-muted">{p.after}</p>}
    </div>
  );
}

export function EvidenceBody({ item }: { item: EvidenceDetail }) {
  return item.format === "preformatted"
    ? <LogTable content={item.content} title={item.title} />
    : <div className="max-w-[68ch] whitespace-pre-wrap text-[15px] leading-relaxed">{item.content}</div>;
}

/** Opens the item on the server (first open is journaled and unlocks citing/notes), then renders it as text only. */
export function EvidenceViewer({ code, headingLevel = 2 }: { code: string; headingLevel?: 2 | 3 }) {
  const { store, details, evidence } = useAttempt();
  const [failure, setFailure] = useState<{ code: string; msg: string } | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    store.openEvidence(code).catch((e: unknown) => setFailure({ code, msg: e instanceof Error ? e.message : "Could not load this item." }));
  }, [store, code, tick]);
  const meta = evidence.find((e) => e.code === code);
  const detail = details[code];
  const err = failure?.code === code ? failure.msg : null;
  const H = `h${headingLevel}` as "h2" | "h3";
  if (!meta) return <p role="alert" className="text-danger">Unknown evidence item {code}.</p>;
  return (
    <article aria-labelledby={`ev-${code}-h`}>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Chip mono>{meta.code}</Chip><Chip>{TYPE_LABEL[meta.type] ?? meta.type}</Chip>
        <span className="text-fg-muted">{meta.source}{meta.occurred_at ? ` · ${utcTime(meta.occurred_at)}` : ""}</span>
      </div>
      <H id={`ev-${code}-h`} className="heading-serif mb-4 mt-2 text-xl leading-snug">{meta.title}</H>
      {err ? (
        <div role="alert" className="flex items-center gap-3 text-sm text-danger">{err}
          <button type="button" onClick={() => { setFailure(null); setTick((t) => t + 1); }} className="inline-flex items-center gap-1 rounded-control border border-danger px-2 py-1"><RefreshCw size={14} aria-hidden />Retry</button></div>
      ) : !detail ? (
        <div role="status" aria-label="Loading evidence" aria-busy="true" className="grid gap-2">{[70, 90, 55, 80].map((w) => <div key={w} className="h-4 animate-pulse rounded bg-line motion-reduce:animate-none" style={{ width: `${w}%` }} />)}</div>
      ) : (
        <div data-testid="evidence-body" className="rounded-panel border border-line bg-surface p-4"><EvidenceBody item={detail} /></div>
      )}
    </article>
  );
}
