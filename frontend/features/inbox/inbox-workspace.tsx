"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect } from "react";
import { ArrowLeft, Check, Info, Mail, Undo2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { RadioGroup } from "@/components/ui/choice";
import { Chip } from "@/components/ui/chip";
import { ConflictPrompt, SaveState } from "@/components/ui/save-state";
import { useAttempt } from "@/features/shell/attempt-context";
import { REPLY_MIN_CHARS, responseReady } from "@/lib/attempt-state";
import { utcTime } from "@/lib/format";
import type { Message, ResponseValue } from "@/lib/types";

const EMPTY: ResponseValue = { choices: {}, draft_text: "", status: "DRAFT" };

function statusOf(m: Message, v: ResponseValue | undefined) {
  if (!v || (Object.keys(v.choices).length === 0 && !v.draft_text)) return ["neutral", "Not started"] as const;
  return v.status === "READY" ? (["success", "Reply ready"] as const) : (["warning", "Draft"] as const);
}

export function InboxWorkspace({ attemptId }: { attemptId: string }) {
  const { messages, slots } = useAttempt();
  const router = useRouter();
  const sel = useSearchParams().get("m");
  const base = `/attempt/${attemptId}/inbox`;
  useEffect(() => {
    if (!sel && messages[0] && window.matchMedia("(min-width: 768px)").matches) router.replace(`${base}?m=${messages[0].code}`);
  }, [sel, messages, router, base]);
  const msg = messages.find((m) => m.code === sel);

  return (
    <main id="main" className="grid grid-cols-[minmax(0,1fr)] md:h-[calc(100dvh-52px)] md:grid-cols-[19rem_minmax(0,1fr)]">
      <section aria-labelledby="inbox-h" className={`${sel ? "hidden md:flex" : "flex"} min-h-0 flex-col border-line bg-surface md:border-r`}>
        <div className="border-b border-line p-4">
          <h1 id="inbox-h" className="heading-serif text-2xl">Stakeholder Inbox</h1>
          <p className="mt-1 text-sm text-fg-muted">Three colleagues are waiting. Replies stay in this exercise; nothing is sent.</p>
        </div>
        <ul aria-label="Messages" className="min-h-0 flex-1 divide-y divide-line overflow-y-auto">
          {messages.map((m) => {
            const [tone, label] = statusOf(m, slots[`response:${m.code}`]?.value as ResponseValue | undefined);
            const active = m.code === sel;
            return (
              <li key={m.code}>
                <Link href={`${base}?m=${m.code}`} replace aria-current={active ? "true" : undefined}
                  className={`block border-l-[3px] px-4 py-3 text-sm ${active ? "border-accent-strong bg-paper" : "border-transparent hover:bg-paper/70"}`}>
                  <span className="flex items-center justify-between gap-2"><span className="font-medium">{m.sender}</span><span className="text-xs text-fg-muted">{utcTime(m.sent_at)}</span></span>
                  <span className="block text-xs text-fg-muted">{m.role}</span>
                  <span className="mt-1 block leading-snug">{m.subject}</span>
                  <span className="mt-1.5 block"><Chip tone={tone}>{label}</Chip></span>
                </Link>
              </li>
            );
          })}
        </ul>
      </section>
      <section aria-label="Message" className={`${sel ? "block" : "hidden md:block"} min-h-0 min-w-0 overflow-y-auto p-4 sm:p-6`}>
        {msg ? <MessagePane key={msg.code} msg={msg} base={base} /> : <p className="text-fg-muted"><Mail className="mr-2 inline" size={16} aria-hidden />Select a message.</p>}
      </section>
    </main>
  );
}

function MessagePane({ msg, base }: { msg: Message; base: string }) {
  const { store, slots, readOnly } = useAttempt();
  const slot = slots[`response:${msg.code}`];
  const v = (slot?.value as ResponseValue | undefined) ?? EMPTY;
  const update = (patch: Partial<ResponseValue>, text = false) => {
    let next = { ...v, ...patch };
    if (next.status === "READY" && !responseReady(msg, next)) next = { ...next, status: "DRAFT" }; // an edit that breaks readiness reopens the draft
    store.edit("response", msg.code, next, text);
  };
  const canReady = responseReady(msg, v);
  const chars = v.draft_text.trim().length;
  return (
    <div className="anim-in mx-auto grid max-w-3xl grid-cols-[minmax(0,1fr)] gap-6">
      <Link href={base} className="inline-flex min-h-10 items-center gap-1 text-sm text-accent-strong md:hidden"><ArrowLeft size={16} aria-hidden />All messages</Link>
      <article aria-labelledby="msg-h" className="border-b border-line pb-5">
        <p className="text-sm text-fg-muted">From <b className="text-fg">{msg.sender}</b>, {msg.role} · {utcTime(msg.sent_at)}</p>
        <h2 id="msg-h" className="heading-serif mt-1 text-2xl leading-snug">{msg.subject}</h2>
        <p className="mt-3 max-w-prose border-l-2 border-accent-strong pl-4 text-[15px] leading-relaxed">{msg.body}</p>
      </article>

      <section aria-labelledby="pos-h" className="grid gap-5">
        <div>
          <h3 id="pos-h" className="text-base font-semibold">Your position</h3>
          <p className="text-sm text-fg-muted">Choose what you would tell {msg.sender.split(" ")[0]}. These structured positions are what the rubric scores.</p>
        </div>
        {msg.fields.map((f) => (
          <RadioGroup key={f.name} legend={f.prompt} required disabled={readOnly}
            options={f.options.map((o) => ({ value: o.id, label: o.label }))} value={v.choices[f.name] ?? ""}
            onChange={(id) => update({ choices: { ...v.choices, [f.name]: id } })} />
        ))}
      </section>

      <section aria-labelledby="reply-h" className="grid gap-2">
        <h3 id="reply-h" className="text-base font-semibold">Your written reply</h3>
        <p className="flex items-start gap-2 rounded-control border border-info/30 bg-info-tint p-3 text-sm"><Info size={16} className="mt-0.5 shrink-0 text-info" aria-hidden />Saved for a human reviewer. Tone, clarity and prose quality are not scored automatically, and nothing is sent to anyone.</p>
        <label htmlFor={`reply-${msg.code}`} className="sr-only">Reply to {msg.sender}</label>
        <textarea id={`reply-${msg.code}`} rows={7} maxLength={4000} value={v.draft_text} disabled={readOnly}
          onChange={(e) => update({ draft_text: e.target.value }, true)} placeholder={`Write your reply to ${msg.sender.split(" ")[0]}…`}
          className="w-full resize-y rounded-control border border-control bg-surface p-3 text-sm leading-relaxed disabled:bg-paper" />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="grid gap-1">
            <SaveState slot={slot} readOnly={readOnly} onRetry={() => store.retry("response", msg.code)} />
            <span className="text-xs text-fg-muted">{chars} characters{chars < REPLY_MIN_CHARS ? ` (at least ${REPLY_MIN_CHARS} to mark ready)` : ""}</span>
          </div>
          {!readOnly && (v.status === "READY"
            ? <Button onClick={() => update({ status: "DRAFT" })}><Undo2 size={16} aria-hidden />Reopen as draft</Button>
            : <Button variant="primary" disabled={!canReady} onClick={() => update({ status: "READY" })}><Check size={16} aria-hidden />Mark reply ready</Button>)}
        </div>
        {!readOnly && v.status !== "READY" && !canReady && <p className="text-xs text-fg-muted">To mark ready: answer every position above and write at least {REPLY_MIN_CHARS} characters.</p>}
        {v.status === "READY" && <p role="status" className="text-sm text-success">Marked ready. You can still edit until you submit.</p>}
        {slot?.status === "conflict" && <ConflictPrompt onServer={() => store.resolveConflict("response", msg.code, "server")} onMine={() => store.resolveConflict("response", msg.code, "mine")} />}
      </section>
    </div>
  );
}
