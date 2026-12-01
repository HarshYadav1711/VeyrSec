import { Check, CircleAlert, Loader, PenLine, RefreshCw, TriangleAlert } from "lucide-react";
import type { Slot } from "@/lib/attempt-state";

const timeFmt = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit", timeZone: "UTC" });

/** Per-record save indicator. role=status so changes are announced politely; "Saved" appears only after a 2xx. */
export function SaveState({ slot, readOnly, onRetry }: { slot?: Slot; readOnly?: boolean; onRetry?: () => void }) {
  let node = <span className="text-fg-muted">No changes yet</span>;
  if (readOnly) node = <span className="text-fg-muted">Read-only (submitted)</span>;
  else if (slot?.status === "saving") node = <span className="inline-flex items-center gap-1 text-fg-muted"><Loader size={14} className="animate-spin motion-reduce:animate-none" aria-hidden />Saving…</span>;
  else if (slot?.status === "dirty") node = <span className="inline-flex items-center gap-1 text-fg-muted"><PenLine size={14} aria-hidden />Unsaved edits</span>;
  else if (slot?.status === "saved" || (slot?.status === "clean" && slot.revision > 0))
    node = <span className="inline-flex items-center gap-1 text-success"><Check size={14} aria-hidden />Saved{slot.savedAt ? ` ${timeFmt.format(slot.savedAt)} UTC` : ""}</span>;
  else if (slot?.status === "incomplete") node = <span className="inline-flex items-center gap-1 text-warning"><TriangleAlert size={14} aria-hidden />Draft on this page only — {slot.message}</span>;
  else if (slot?.status === "error" || slot?.status === "invalid")
    node = (
      <span className="inline-flex flex-wrap items-center gap-2 text-danger">
        <CircleAlert size={14} aria-hidden />{slot.message}
        {slot.status === "error" && onRetry && <button type="button" onClick={onRetry} className="inline-flex items-center gap-1 rounded-control border border-danger px-2 py-0.5 text-xs font-medium hover:bg-danger-tint"><RefreshCw size={12} aria-hidden />Retry</button>}
      </span>
    );
  else if (slot?.status === "conflict") node = <span className="inline-flex items-center gap-1 text-warning"><TriangleAlert size={14} aria-hidden />Conflict: choose which version to keep</span>;
  return <span role="status" aria-live="polite" className="text-xs">{node}</span>;
}

export function ConflictPrompt({ onServer, onMine }: { onServer: () => void; onMine: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-control border border-warning/40 bg-warning-tint p-3 text-sm text-fg">
      <TriangleAlert size={16} className="text-warning" aria-hidden />
      <span className="flex-1 min-w-48">This record was changed in another tab or device. Nothing was overwritten.</span>
      <button type="button" onClick={onServer} className="min-h-9 rounded-control border border-control bg-surface px-3 text-sm hover:bg-paper">Use server version</button>
      <button type="button" onClick={onMine} className="min-h-9 rounded-control bg-ink px-3 text-sm text-on-dark hover:bg-ink-soft">Keep mine</button>
    </div>
  );
}
