import type { Slot } from "./attempt-state";
import type { Finding, Payload } from "./types";

export interface Citation { finding: string; field: string; label: string }

/** Where an evidence item is cited, read from the persisted decisions (evidence-to-finding references). */
export function citationsFor(code: string, findings: Finding[], slots: Record<string, Slot>): Citation[] {
  const out: Citation[] = [];
  for (const f of findings) {
    const slot = slots[`decision:${f.code}`];
    if (!slot || slot.revision === 0) continue;
    for (const field of f.fields.filter((x) => x.kind === "evidence")) {
      if (((slot.value as Payload)[field.name] as string[] | undefined)?.includes(code))
        out.push({ finding: f.code, field: field.name, label: field.name === "evidence" ? f.code : `${f.code} · ${field.name.replace("_evidence", "")}` });
    }
  }
  return out;
}
