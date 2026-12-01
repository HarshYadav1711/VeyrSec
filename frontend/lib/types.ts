// Mirrors backend/app/schemas/api.py (candidate-facing contracts). No scoring data exists on any of these.
export type FieldKind = "choice" | "multi" | "evidence" | "text";
export interface FieldOption { value: string; label: string }
export interface FindingField { name: string; kind: FieldKind; options?: FieldOption[]; max_items?: number; max_length?: number }
export interface Finding { code: string; title: string; prompt: string; fields: FindingField[] }
export interface Skill { key: string; name: string; max: number; description: string }
export interface Briefing {
  organisation: string; role: string; case_date: string; case_opens_utc: string; timezone: string;
  summary: string; simulated_notice: string; workspaces: string[];
}
export interface EvidenceMeta { code: string; type: string; title: string; source: string; occurred_at: string | null; opened?: boolean | null }
export interface EvidenceDetail extends EvidenceMeta { format: string; content: string }
export interface ScenarioCard { key: string; version: string; title: string; briefing: Briefing; skills: Skill[]; evidence: EvidenceMeta[]; findings: Finding[] }

export type Payload = Record<string, unknown>;
export interface DecisionRec { payload: Payload; revision: number; updated_at: string }
export interface ResponseValue { choices: Record<string, string>; draft_text: string; status: "DRAFT" | "READY" }
export interface ResponseRec extends ResponseValue { revision: number; updated_at: string }
export interface NoteRec { text: string; revision: number; updated_at: string }
export interface MissingItem { kind: "decision" | "response_choices" | "response_reply"; code: string; fields: string[]; message: string }
export interface AttemptState {
  id: string; status: "IN_PROGRESS" | "SUBMITTED"; scenario: string; rubric: string;
  created_at: string; updated_at: string; submitted_at: string | null; opened_evidence: string[];
  decisions: Record<string, DecisionRec>; responses: Record<string, ResponseRec>; notes: Record<string, NoteRec>;
  completeness: { complete: boolean; missing: MissingItem[] };
}
export interface MessageField { name: string; prompt: string; options: { id: string; label: string }[] }
export interface Message { code: string; sender: string; role: string; subject: string; body: string; sent_at: string; fields: MessageField[] }
export interface Review { status: string; ready_to_submit: boolean; missing: MissingItem[]; notice: string }
export interface Atom { code: string; title: string; score: number; max: number; outcome: "FULL" | "PARTIAL" | "NONE"; answered: boolean; explanation: string; hint: string }
export interface Criterion { code: string; skill: string; title: string; score: number; max: number; atoms: Atom[] }
export interface SkillScore { key: string; name: string; score: number; max: number; band: string }
export interface BriefAtom { code: string; title: string; score?: number; max?: number; explanation?: string }
export interface ResultOut {
  attempt_id: string; rubric: string; provisional: boolean; engine_version: string; total: number; max_total: number;
  skills: SkillScore[]; criteria: Criterion[];
  feedback: { strengths: BriefAtom[]; weaknesses: BriefAtom[]; recommendations: { code: string; text: string }[]; disclosures: string[] };
  unanswered: MissingItem[]; snapshot_sha256: string; finalized_at: string;
}
