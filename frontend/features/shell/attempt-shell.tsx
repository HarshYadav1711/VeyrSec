"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { ClipboardCheck, FolderSearch, Gauge, ListChecks, Lock, Mail, RefreshCw, ShieldCheck, WifiOff } from "lucide-react";
import type { ResponseValue } from "@/lib/types";
import { Chip } from "@/components/ui/chip";
import { AttemptProvider, useAttempt } from "./attempt-context";

export function AttemptShell({ id, children }: { id: string; children: ReactNode }) {
  return (
    <AttemptProvider id={id}>
      <Frame id={id}>{children}</Frame>
    </AttemptProvider>
  );
}

function StateScreen({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <main id="main" className="mx-auto grid min-h-dvh max-w-xl content-center gap-4 p-6">
      <h1 className="heading-serif text-3xl">{title}</h1>
      <p className="text-fg-muted">{body}</p>
      <div className="flex gap-3">{action}</div>
    </main>
  );
}

function Frame({ id, children }: { id: string; children: ReactNode }) {
  const snap = useAttempt();
  const base = `/attempt/${id}`;
  if (snap.phase === "loading")
    return (
      <div className="grid min-h-dvh place-items-center" role="status" aria-live="polite">
        <span className="text-fg-muted">Loading your assessment…</span>
      </div>
    );
  const home = <Link href="/" className="inline-flex min-h-10 items-center rounded-control bg-ink px-4 text-sm text-on-dark on-dark">Back to briefing</Link>;
  if (snap.phase === "unauthorized")
    return <StateScreen title="Session not found" body="This browser does not hold the session for this attempt. Attempts are tied to the browser that started them, so a cleared cookie or a different browser cannot resume it." action={home} />;
  if (snap.phase === "missing") return <StateScreen title="Attempt not found" body="No such attempt exists for this browser." action={home} />;
  if (snap.phase === "unavailable")
    return (
      <StateScreen title="Cannot reach the assessment service" body={`${snap.message ?? ""} Your saved work is safe on the server. Check your connection and try again.`}
        action={<button type="button" onClick={() => location.reload()} className="inline-flex min-h-10 items-center gap-2 rounded-control bg-ink px-4 text-sm text-on-dark"><RefreshCw size={16} aria-hidden />Try again</button>} />
    );
  const { attempt, scenario, readOnly, slots, messages } = snap;
  if (!attempt || !scenario) return null;

  const opened = attempt.opened_evidence.length;
  const decided = scenario.findings.filter((f) => (slots[`decision:${f.code}`]?.revision ?? 0) > 0).length;
  const ready = messages.filter((m) => (slots[`response:${m.code}`]?.value as ResponseValue | undefined)?.status === "READY").length;
  const items = [
    { href: `${base}/vault`, label: "Vault", icon: FolderSearch, meta: `${opened}/${snap.evidence.length}` },
    { href: `${base}/triage`, label: "Triage", icon: ListChecks, meta: `${decided}/${scenario.findings.length}` },
    { href: `${base}/inbox`, label: "Inbox", icon: Mail, meta: `${ready}/${messages.length}` },
    { href: `${base}/review`, label: "Review", icon: ClipboardCheck, meta: readOnly ? "done" : "" },
    ...(readOnly ? [{ href: `${base}/summary`, label: "Summary", icon: Gauge, meta: "" }] : []),
  ];
  return (
    <div className="grid min-h-dvh grid-cols-[minmax(0,1fr)] grid-rows-[auto_1fr] lg:grid-cols-[84px_minmax(0,1fr)]">
      <header className="on-dark sticky top-0 z-30 col-span-full flex items-center gap-3 bg-ink px-4 py-2 text-on-dark lg:px-5">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight" aria-label="VeyrSec briefing">
          <ShieldCheck size={20} className="text-accent" aria-hidden /><span>VeyrSec</span>
        </Link>
        <span className="hidden h-5 w-px bg-white/20 sm:block" aria-hidden />
        <p className="hidden min-w-0 truncate text-sm text-on-dark-muted md:block"><span className="font-mono text-on-dark">VS-GL-01</span> · {scenario.title} · <span className="hidden md:inline">{scenario.briefing.role}</span></p>
        <div className="ml-auto flex items-center gap-3">
          <Chip tone="dark" icon={<span aria-hidden className="size-1.5 rounded-full bg-accent" />}>SIMULATED</Chip>
          <GlobalSave />
          {!readOnly && <Link href={`${base}/review`} className="hidden min-h-9 items-center whitespace-nowrap rounded-control bg-accent px-3 text-sm font-medium text-ink hover:brightness-95 sm:inline-flex">Review &amp; submit</Link>}
        </div>
      </header>
      <nav aria-label="Workspaces" className="on-dark fixed inset-x-0 bottom-0 z-30 flex border-t border-white/10 bg-ink pad-bar lg:sticky lg:top-[52px] lg:inset-x-auto lg:bottom-auto lg:h-[calc(100dvh-52px)] lg:flex-col lg:border-r lg:border-t-0 lg:py-2">
        {items.map((it) => <NavLink key={it.href} {...it} />)}
      </nav>
      <div className="min-w-0 pb-16 lg:pb-0">
        {!snap.online && (
          <div role="alert" className="flex items-center gap-2 bg-warning-tint px-4 py-2 text-sm text-warning"><WifiOff size={16} aria-hidden />You appear to be offline. Edits stay on this page and save when the connection returns.</div>
        )}
        {readOnly && (
          <div className="flex items-center gap-2 border-b border-line bg-info-tint px-4 py-2 text-sm text-info"><Lock size={16} aria-hidden />Submitted. This assessment is read-only. <Link className="font-medium underline" href={`${base}/summary`}>View results</Link></div>
        )}
        {children}
      </div>
    </div>
  );
}

function NavLink({ href, label, icon: Icon, meta }: { href: string; label: string; icon: typeof Mail; meta: string }) {
  const active = usePathname().startsWith(href);
  return (
    <Link href={href} aria-current={active ? "page" : undefined}
      className={`relative flex min-h-14 flex-1 flex-col items-center justify-center gap-0.5 px-1 py-2 text-xs transition-colors lg:flex-none lg:py-3 ${active ? "bg-ink-soft text-on-dark" : "text-on-dark-muted hover:bg-ink-raised hover:text-on-dark"}`}>
      {active && <span aria-hidden className="absolute inset-x-3 top-0 h-0.5 bg-accent lg:inset-x-auto lg:inset-y-3 lg:left-0 lg:h-auto lg:w-0.5" />}
      <Icon size={20} aria-hidden />
      <span className="font-medium">{label}</span>
      <span className="font-mono text-[11px] leading-none opacity-90">{meta || " "}</span>
    </Link>
  );
}

function GlobalSave() {
  const { slots, store, readOnly } = useAttempt();
  const all = Object.values(slots);
  const has = (s: string) => all.some((x) => x.status === s);
  if (readOnly) return <span className="text-xs text-on-dark-muted">Read-only</span>;
  let text = "All changes saved", tone = "text-on-dark-muted";
  if (has("conflict")) { text = "Conflict: resolve"; tone = "text-[#ffd28a]"; }
  else if (has("error") || has("invalid")) { text = "Not saved"; tone = "text-[#ffb3ba]"; }
  else if (has("saving")) text = "Saving…";
  else if (has("dirty")) text = "Unsaved edits";
  else if (has("incomplete")) { text = "Draft not saved"; tone = "text-[#ffd28a]"; }
  const showRetry = has("error");
  return (
    <span role="status" aria-live="polite" className={`whitespace-nowrap text-xs ${tone}`}>
      {text}
      {showRetry && <button type="button" className="ml-2 rounded-control border border-current px-2 py-0.5" onClick={() => void store.flushAll()}>Retry</button>}
    </span>
  );
}
