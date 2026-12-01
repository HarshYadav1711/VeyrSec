"use client";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { AttemptStore, useAttemptSnapshot, type Kind, type Snapshot } from "@/lib/attempt-state";

const Ctx = createContext<AttemptStore | null>(null);

export function AttemptProvider({ id, children }: { id: string; children: ReactNode }) {
  const [store] = useState(() => new AttemptStore(id));
  useEffect(() => {
    void store.load();
    return store.attachWindow();
  }, [store]);
  return <Ctx.Provider value={store}>{children}</Ctx.Provider>;
}

export function useStore(): AttemptStore {
  const s = useContext(Ctx);
  if (!s) throw new Error("useStore outside AttemptProvider");
  return s;
}
export function useAttempt(): Snapshot & { store: AttemptStore; readOnly: boolean } {
  const store = useStore();
  const snap = useAttemptSnapshot(store);
  return { ...snap, store, readOnly: snap.attempt?.status === "SUBMITTED" };
}
/** Narrow subscription helper: the slot for one record. */
export function useSlot(kind: Kind, code: string) {
  const { slots } = useAttempt();
  return slots[`${kind}:${code}`];
}
