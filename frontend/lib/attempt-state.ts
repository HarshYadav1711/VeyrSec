"use client";
/**
 * One shared, server-authoritative attempt store (Architecture D7). A tiny external store + useSyncExternalStore
 * instead of useReducer because saves are async and must ignore stale replies; still no state library.
 *
 * Every editable record (decision / response / note) is a "slot":
 *   clean -> dirty -> saving -> saved          (saved only after a 2xx)
 *                  -> error     (network/5xx: edits kept, Retry)
 *                  -> conflict  (409 STALE_REVISION: keep mine / use server)
 *                  -> invalid   (422: server rejected it, explain)
 *            incomplete          (decision cannot be saved yet: required choices missing; local only)
 * One request per slot at a time; an edit made while saving bumps `version`, so the reply for an older version never
 * marks newer text as saved and the next request carries the fresh revision.
 */
import { useSyncExternalStore } from "react";
import { api, ApiFailure } from "./api";
import type {
  AttemptState, DecisionRec, EvidenceDetail, EvidenceMeta, Finding, Message, NoteRec, Payload, ResponseRec,
  ResponseValue, ResultOut, ScenarioCard,
} from "./types";

export type Kind = "decision" | "response" | "note";
export type SaveStatus = "clean" | "dirty" | "saving" | "saved" | "error" | "conflict" | "invalid" | "incomplete";
export const REPLY_MIN_CHARS = 20; // mirrors backend REPLY_MIN_CHARS; the server re-checks

export interface Slot {
  kind: Kind; code: string; value: unknown; server: unknown; revision: number; status: SaveStatus; message?: string;
  conflict?: { revision: number; value: unknown | null }; savedAt?: number; version: number; inflight: boolean;
}
export interface Snapshot {
  phase: "loading" | "ready" | "unauthorized" | "unavailable" | "missing"; message?: string;
  attempt: AttemptState | null; scenario: ScenarioCard | null; messages: Message[]; evidence: EvidenceMeta[];
  details: Record<string, EvidenceDetail>; slots: Record<string, Slot>; result: ResultOut | null;
  submitting: boolean; online: boolean;
}

const key = (kind: Kind, code: string) => `${kind}:${code}`;
const DEBOUNCE_TEXT = 800;
const DEBOUNCE_CHOICE = 250;

/** A decision can be stored once every single-choice field has a value (backend: all choices required). */
export function decisionSavable(finding: Finding, value: Payload): boolean {
  return finding.fields.filter((f) => f.kind === "choice").every((f) => typeof value[f.name] === "string" && value[f.name] !== "");
}
export function emptyDecision(finding: Finding): Payload {
  const p: Payload = {};
  for (const f of finding.fields) p[f.name] = f.kind === "choice" ? "" : f.kind === "text" ? "" : [];
  return p;
}
export function responseReady(msg: Message, v: ResponseValue): boolean {
  return msg.fields.every((f) => v.choices[f.name]) && v.draft_text.trim().length >= REPLY_MIN_CHARS;
}

export class AttemptStore {
  private s: Snapshot = {
    phase: "loading", attempt: null, scenario: null, messages: [], evidence: [], details: {}, slots: {},
    result: null, submitting: false, online: true,
  };
  private listeners = new Set<() => void>();
  private timers = new Map<string, ReturnType<typeof setTimeout>>();
  private opening = new Map<string, Promise<void>>();
  private refreshSeq = 0;
  private waiters: (() => void)[] = [];
  constructor(public readonly attemptId: string) {}

  // ---- external-store plumbing -------------------------------------------------------------------------------
  subscribe = (fn: () => void) => { this.listeners.add(fn); return () => { this.listeners.delete(fn); }; };
  getSnapshot = () => this.s;
  private set(patch: Partial<Snapshot>) { this.s = { ...this.s, ...patch }; this.listeners.forEach((l) => l()); this.wake(); }
  private patchSlot(k: string, patch: Partial<Slot>) {
    const cur = this.s.slots[k]; if (!cur) return;
    this.set({ slots: { ...this.s.slots, [k]: { ...cur, ...patch } } });
  }
  private wake() { if (!this.busy()) { const w = this.waiters; this.waiters = []; w.forEach((f) => f()); } }
  private busy() { return Object.values(this.s.slots).some((x) => x.inflight) || this.timers.size > 0; }

  // ---- load ----------------------------------------------------------------------------------------------------
  async load() {
    const id = this.attemptId;
    try {
      const [attempt, scenario, messages, evidence] = await Promise.all([
        api<AttemptState>("GET", `/attempts/${id}`), api<ScenarioCard>("GET", "/scenarios/glass-ledger"),
        api<Message[]>("GET", `/attempts/${id}/messages`), api<EvidenceMeta[]>("GET", `/attempts/${id}/evidence`),
      ]);
      const slots: Record<string, Slot> = {};
      const add = (kind: Kind, code: string, value: unknown, revision: number) => {
        slots[key(kind, code)] = { kind, code, value, server: value, revision, status: "clean", version: 0, inflight: false };
      };
      for (const [c, d] of Object.entries(attempt.decisions)) add("decision", c, d.payload, d.revision);
      for (const [c, r] of Object.entries(attempt.responses)) add("response", c, { choices: r.choices, draft_text: r.draft_text, status: r.status }, r.revision);
      for (const [c, n] of Object.entries(attempt.notes)) add("note", c, n.text, n.revision);
      this.set({ phase: "ready", attempt, scenario, messages, evidence, slots });
      if (attempt.status === "SUBMITTED") await this.loadResult();
    } catch (e) {
      this.fail(e);
    }
  }
  private fail(e: unknown) {
    if (!(e instanceof ApiFailure)) return this.set({ phase: "unavailable", message: "Unexpected error." });
    if (e.network || e.status >= 500) this.set({ phase: "unavailable", message: e.message });
    else if (e.status === 401) this.set({ phase: "unauthorized", message: e.message });
    else if (e.status === 404) this.set({ phase: "missing", message: e.message });
    else this.set({ phase: "unavailable", message: e.message });
  }
  async loadResult() {
    try { this.set({ result: await api<ResultOut>("GET", `/attempts/${this.attemptId}/result`) }); }
    catch (e) { if (e instanceof ApiFailure && e.status !== 404) this.fail(e); }
  }

  // ---- evidence ----------------------------------------------------------------------------------------------
  /** First open is recorded server-side (opened evidence unlocks citing and notes). Deduplicated while in flight. */
  openEvidence(code: string): Promise<void> {
    if (this.s.details[code]) return Promise.resolve();
    const hit = this.opening.get(code);
    if (hit) return hit;
    const p = api<EvidenceDetail>("GET", `/attempts/${this.attemptId}/evidence/${code}`)
      .then((d) => {
        const a = this.s.attempt;
        this.set({
          details: { ...this.s.details, [code]: d },
          attempt: a && !a.opened_evidence.includes(code) ? { ...a, opened_evidence: [...a.opened_evidence, code].sort() } : a,
          evidence: this.s.evidence.map((e) => (e.code === code ? { ...e, opened: true } : e)),
        });
      })
      .finally(() => this.opening.delete(code));
    this.opening.set(code, p);
    return p;
  }

  // ---- editing + saving --------------------------------------------------------------------------------------
  slotOf(kind: Kind, code: string): Slot | undefined { return this.s.slots[key(kind, code)]; }

  edit(kind: Kind, code: string, value: unknown, text = false) {
    if (this.s.attempt?.status === "SUBMITTED") return;
    const k = key(kind, code);
    const cur = this.s.slots[k] ?? { kind, code, value: null, server: null, revision: 0, status: "clean" as SaveStatus, version: 0, inflight: false };
    const status: SaveStatus = cur.status === "conflict" ? "conflict" : "dirty"; // conflict stays until resolved
    this.set({ slots: { ...this.s.slots, [k]: { ...cur, value, status, message: undefined, version: cur.version + 1 } } });
    if (status === "conflict") return;
    clearTimeout(this.timers.get(k));
    this.timers.set(k, setTimeout(() => { this.timers.delete(k); void this.flush(k); }, text ? DEBOUNCE_TEXT : DEBOUNCE_CHOICE));
  }

  private buildBody(slot: Slot): { path: string; body: unknown } | "incomplete" {
    const id = this.attemptId;
    if (slot.kind === "decision") {
      const f = this.s.scenario?.findings.find((x) => x.code === slot.code);
      if (!f || !decisionSavable(f, slot.value as Payload)) return "incomplete";
      return { path: `/attempts/${id}/decisions/${slot.code}`, body: { payload: slot.value, base_revision: slot.revision } };
    }
    if (slot.kind === "note") return { path: `/attempts/${id}/notes/${slot.code}`, body: { text: slot.value, base_revision: slot.revision } };
    const v = slot.value as ResponseValue;
    const m = this.s.messages.find((x) => x.code === slot.code);
    const status = v.status === "READY" && m && responseReady(m, v) ? "READY" : "DRAFT"; // never send an invalid READY
    return { path: `/attempts/${id}/responses/${slot.code}`, body: { choices: v.choices, draft_text: v.draft_text, status, base_revision: slot.revision } };
  }

  async flush(k: string): Promise<void> {
    clearTimeout(this.timers.get(k)); this.timers.delete(k);
    const slot = this.s.slots[k];
    if (!slot || slot.inflight || !["dirty", "error", "invalid"].includes(slot.status)) { this.wake(); return; }
    const req = this.buildBody(slot);
    if (req === "incomplete") { this.patchSlot(k, { status: "incomplete", message: "Choose every required option to save this decision." }); return; }
    const sent = slot.version;
    this.patchSlot(k, { status: "saving", inflight: true });
    try {
      const res = await api<DecisionRec | ResponseRec | NoteRec>("PUT", req.path, req.body);
      const cur = this.s.slots[k]!;
      const newer = cur.version !== sent;
      const value = slot.kind === "decision" ? (res as DecisionRec).payload
        : slot.kind === "note" ? (res as NoteRec).text : this.responseValue(res as ResponseRec);
      this.patchSlot(k, {
        inflight: false, revision: res.revision, savedAt: Date.now(), message: undefined, server: value,
        status: newer ? "dirty" : "saved", ...(newer ? {} : { value }), // never overwrite text typed during the request
      });
      if (newer) void this.flush(k); else void this.refreshAttempt();
    } catch (e) {
      this.onSaveError(k, e);
    }
  }
  private responseValue = (r: ResponseRec): ResponseValue => ({ choices: r.choices, draft_text: r.draft_text, status: r.status });

  private onSaveError(k: string, e: unknown) {
    const base = { inflight: false };
    if (!(e instanceof ApiFailure)) return this.patchSlot(k, { ...base, status: "error", message: "Unexpected error. Retry." });
    if (e.network) return this.patchSlot(k, { ...base, status: "error", message: "Not saved: the server could not be reached. Your edits stay on this page only until you reload or close it." });
    if (e.status === 409 && e.code === "STALE_REVISION") {
      const cur = e.extra.current as DecisionRec | ResponseRec | NoteRec | null | undefined;
      const v = !cur ? null : "payload" in cur ? cur.payload : "choices" in cur ? this.responseValue(cur) : cur.text;
      return this.patchSlot(k, { ...base, status: "conflict", conflict: { revision: cur?.revision ?? 0, value: v }, message: "This record changed elsewhere (another tab or device)." });
    }
    if (e.status === 409 && e.code === "ATTEMPT_SUBMITTED") {
      this.patchSlot(k, { ...base, status: "clean" });
      const a = this.s.attempt; if (a) this.set({ attempt: { ...a, status: "SUBMITTED" } });
      void this.loadResult(); return;
    }
    if (e.status === 401 || e.status === 404) { this.patchSlot(k, { ...base, status: "error", message: "Session expired. Edits stay on this page only until you reload or close it." }); return this.fail(e); }
    if (e.status === 422 || e.status === 413) return this.patchSlot(k, { ...base, status: "invalid", message: e.message });
    this.patchSlot(k, { ...base, status: "error", message: `Not saved (${e.status}). Retry.` });
  }

  /** Drop a local-only draft (a decision that cannot be saved yet) or revert an unsaved edit to the server copy. */
  discard(kind: Kind, code: string) {
    const k = key(kind, code); const s = this.s.slots[k]; if (!s || s.inflight) return;
    clearTimeout(this.timers.get(k)); this.timers.delete(k);
    if (s.revision === 0) { const { [k]: _gone, ...rest } = this.s.slots; void _gone; this.set({ slots: rest }); }
    else this.patchSlot(k, { value: s.server, status: "clean", message: undefined, version: s.version + 1 });
  }
  retry(kind: Kind, code: string) { void this.flush(key(kind, code)); }
  resolveConflict(kind: Kind, code: string, pick: "server" | "mine") {
    const k = key(kind, code); const s = this.s.slots[k];
    if (!s?.conflict) return;
    if (pick === "server") this.patchSlot(k, { value: s.conflict.value ?? s.value, server: s.conflict.value ?? s.server, revision: s.conflict.revision, status: "clean", conflict: undefined, message: undefined, version: s.version + 1 });
    else { this.patchSlot(k, { revision: s.conflict.revision, status: "dirty", conflict: undefined, message: undefined, version: s.version + 1 }); void this.flush(k); }
  }

  /** Authoritative completeness/opened list after a save. A stale reply (older request) is dropped. */
  private async refreshAttempt() {
    const seq = ++this.refreshSeq;
    try {
      const a = await api<AttemptState>("GET", `/attempts/${this.attemptId}`);
      if (seq !== this.refreshSeq || !this.s.attempt) return;
      this.set({ attempt: { ...this.s.attempt, completeness: a.completeness, status: a.status, updated_at: a.updated_at, opened_evidence: a.opened_evidence } });
    } catch { /* the next save refreshes again; a failed refresh must not look like a failed save */ }
  }

  // ---- aggregate state for submit / unload -----------------------------------------------------------------
  unsavedSlots(): Slot[] { return Object.values(this.s.slots).filter((x) => ["dirty", "saving", "error", "conflict", "invalid", "incomplete"].includes(x.status)); }

  /** Flush everything and wait. Returns true when the server holds every edit (local incomplete drafts count as unsaved). */
  async flushAll(): Promise<boolean> {
    for (const k of [...this.timers.keys()]) void this.flush(k);
    for (const [k, sl] of Object.entries(this.s.slots)) if (["dirty", "error", "invalid"].includes(sl.status) && !sl.inflight) void this.flush(k);
    if (this.busy()) await new Promise<void>((r) => this.waiters.push(r));
    return this.unsavedSlots().length === 0;
  }

  async submit(confirmIncomplete: boolean): Promise<{ ok: true } | { ok: false; code: string; message: string }> {
    if (this.s.submitting || this.s.attempt?.status === "SUBMITTED") return { ok: false, code: "ALREADY", message: "Already submitted." };
    this.set({ submitting: true });
    try {
      await this.flushAll();
      // Local-only incomplete decisions are listed on the review page and are not submitted; anything else unsaved blocks.
      if (this.unsavedSlots().some((x) => x.status !== "incomplete")) return { ok: false, code: "UNSAVED", message: "Some work is not saved yet. Resolve it first." };
      const result = await api<ResultOut>("POST", `/attempts/${this.attemptId}/submit`, { confirm_incomplete: confirmIncomplete });
      const a = this.s.attempt;
      this.set({ result, attempt: a ? { ...a, status: "SUBMITTED", submitted_at: result.finalized_at } : a });
      return { ok: true };
    } catch (e) {
      if (e instanceof ApiFailure) {
        if (e.status === 409 && e.code === "ATTEMPT_SUBMITTED") { await this.load(); return { ok: true }; }
        return { ok: false, code: e.code, message: e.message };
      }
      return { ok: false, code: "UNKNOWN", message: "Unexpected error." };
    } finally {
      this.set({ submitting: false });
    }
  }

  /** Best-effort on pagehide: send edits that are still waiting for their debounce timer (or a retry). Not a guarantee:
   *  the browser may drop the request, so beforeunload also warns while anything is unsent. */
  private flushOnExit() {
    if (this.s.attempt?.status === "SUBMITTED") return;
    for (const [k, slot] of Object.entries(this.s.slots)) {
      if (slot.inflight || !["dirty", "error", "invalid"].includes(slot.status)) continue;
      const req = this.buildBody(slot);
      if (req !== "incomplete") void api("PUT", req.path, req.body, true).catch(() => undefined);
      clearTimeout(this.timers.get(k)); this.timers.delete(k);
    }
  }

  // ---- lifecycle ----------------------------------------------------------------------------------------------
  attachWindow(): () => void {
    const on = () => { this.set({ online: true }); for (const [k, s] of Object.entries(this.s.slots)) if (s.status === "error") void this.flush(k); };
    const off = () => this.set({ online: false });
    const unload = (ev: BeforeUnloadEvent) => { if (this.unsavedSlots().some((x) => x.status !== "incomplete") || this.busy()) ev.preventDefault(); };
    const exit = () => this.flushOnExit();
    window.addEventListener("online", on); window.addEventListener("offline", off); window.addEventListener("beforeunload", unload); window.addEventListener("pagehide", exit);
    return () => { window.removeEventListener("online", on); window.removeEventListener("offline", off); window.removeEventListener("beforeunload", unload); window.removeEventListener("pagehide", exit); };
  }
}

export function useAttemptSnapshot(store: AttemptStore): Snapshot {
  return useSyncExternalStore(store.subscribe, store.getSnapshot, store.getSnapshot);
}
