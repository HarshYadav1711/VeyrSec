import type { FindingField } from "@/lib/types";

/** Presentation only: human labels and prompts for the scenario's field names. Options come from the API. */
export const FIELD_UI: Record<string, { label: string; hint?: string }> = {
  classification: { label: "Classification", hint: "What the evidence establishes, not what you suspect." },
  identity_claim: { label: "Who operated the session?" },
  activity_type: { label: "Type of activity observed in the logs" },
  evidence: { label: "Evidence supporting this finding", hint: "Cite only what you rely on. Up to 5 items you have opened." },
  rationale: { label: "Rationale (stored for a human reviewer)", hint: "Optional. Prose is not scored automatically." },
  severity: { label: "Case severity" },
  risk_evidence: { label: "Evidence for the severity rating", hint: "Up to 5 opened items." },
  actions: { label: "Response actions", hint: "Containment and preservation steps you would take now." },
  policy_breach: { label: "Policy clause breached" },
  policy_evidence: { label: "Evidence for the policy finding", hint: "Up to 5 opened items." },
  escalate_to: { label: "Escalate to" },
  external_notification: { label: "External notification" },
};
export const fieldUi = (f: FindingField) => FIELD_UI[f.name] ?? { label: f.name };
export const EVIDENCE_FIELD_MAX = 5;
