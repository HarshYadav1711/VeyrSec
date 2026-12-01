"use client";
import { ConflictPrompt, SaveState } from "@/components/ui/save-state";
import { useAttempt } from "@/features/shell/attempt-context";

export function NotesPanel({ code }: { code: string }) {
  const { store, slots, readOnly, details } = useAttempt();
  const slot = slots[`note:${code}`];
  const text = (slot?.value as string | undefined) ?? "";
  const opened = !!details[code]; // the server only accepts notes on evidence this attempt opened
  return (
    <section aria-labelledby={`notes-${code}`} className="grid gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <h3 id={`notes-${code}`} className="eyebrow text-fg-muted">Your notes · <span className="font-mono normal-case">{code}</span></h3>
        <span className="font-mono text-xs text-fg-muted" aria-hidden>{text.length}/2000</span>
      </div>
      <label htmlFor={`note-${code}`} className="sr-only">Investigation notes for {code}</label>
      <textarea id={`note-${code}`} value={text} maxLength={2000} rows={7} disabled={readOnly || !opened}
        onChange={(e) => store.edit("note", code, e.target.value, true)}
        placeholder="What does this show? What does it not show?"
        className="min-h-32 w-full resize-y rounded-control border border-control bg-surface p-3 text-sm leading-relaxed disabled:bg-paper" />
      {slot?.status === "conflict" && <ConflictPrompt onServer={() => store.resolveConflict("note", code, "server")} onMine={() => store.resolveConflict("note", code, "mine")} />}
      <SaveState slot={slot} readOnly={readOnly} onRetry={() => store.retry("note", code)} />
      <p className="text-xs text-fg-muted">Notes are private working notes. They save automatically and are not scored.</p>
    </section>
  );
}
