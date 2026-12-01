# PRD.md — VeyrSec product requirements

**Status:** Phase 01 baseline, verified 2026-12-01. Primary source: employer PDF, “Cybersecurity & Compliance — Interactive Skills Assessment Sandbox,” pp. 1–3 (read in full). Research: RESEARCH.md. Domain/rubric: ASSESSMENT.md.

## Product and audience
VeyrSec is a candidate-facing professional cybersecurity and compliance simulation proposed as a new scenario for Vivoki's Cybersecurity & Digital Ethics suite. The candidate reports that IWIL Ignite interviewed them and is a Vivoki child company; this is **candidate-provided and not publicly verified** (RESEARCH.md §2). The reviewer should see product judgment, maintainable engineering, responsible AI use and a credible assessment. AI tools are permitted; the developer must explain the code.

## Scope and success
One case (“Operation Glass Ledger”): briefing → Evidence Vault → Triage → Inbox → Review → submit → Summary with three skill scores, overall /100, criterion explanations, strengths, weaknesses and recommendations. Progress persists and resumes. Out of scope: real attacks, SIEM, CMS/admin platform, leaderboards, extra scenarios, mandatory LLM/RAG/agents, payments, full auth, LMS integration, proctoring/surveillance, real PII.

## Requirements traceability
Priority: **P0** employer requirement · **P1** justified improvement · **P2** optional after P0/P1 · **OOS** out of scope · **PROV** provisional (needs owner input). Phase = where it is built/verified (see phases.md).

| ID / PDF | Priority | Requirement | Proposed implementation | Acceptance | Verification | Ph |
|---|---|---|---|---|---|---|
| R01 p1 | P0 | Sandbox for Cybersecurity & Compliance pillar following Vivoki simulation structure | Case card + workspace set mirroring observed structure (evidence, policies, inbox, decisions) | One complete journey; structure matches RESEARCH.md §1 rows 8–10 | Manual walkthrough vs research; Playwright e2e | 3 |
| R02 p1 | P0/PROV | One cohesive simulation, three predefined skills | Glass Ledger; skills A/B/C (provisional names) | Every scored atom maps to one skill; names flagged provisional in UI footer and docs | Rubric fixtures; doc audit; **Q1 to owner** | 2 |
| R03 p1 | P0 | Evidence Vault | List + viewer for EV-001…010 (log table, policy/record text), notes, IDs, provenance | Actual artifacts open; IDs valid; notes persist | API + browser tests | 2–3 |
| R04 p1 | P0 | Interactive Triage Workspace | F1–F4 + CASE forms with classification, severity, actions, evidence links, rationale | Save/revise/resume; contradictions rejected | API + browser tests | 2–3 |
| R05 p1 | P0 | Stakeholder Inbox | Three messages, structured positions + free-text draft; nothing sent | Draft persists; status DRAFT/READY | API + browser tests | 2–3 |
| R06 p1 | P0 | Assessment Summary | Summary page from stored result | Rendered from DB, reload-safe, read-only | e2e | 3 |
| R07 p1 | P0 | Realistic professional workspace, not a quiz | Split-pane desk, case header, evidence-driven decisions | Design.md visual acceptance list | Screenshot review 1440→375 | 3–4 |
| R08 p1 | P0 | Clear criteria per skill | Atom table in ASSESSMENT.md §6 and `rubric.v1.json` | Manual scoring of §8 cases = fixtures | Unit tests vs hand values | 2 |
| R09 p1 | P0 | Track relevant actions/decisions | `action_events` journal + authoritative state tables | Events for open/save/submit; no keystroke telemetry | Integration tests | 2 |
| R10 p1 | P0 | Points via structured rubric | Pure backend engine over final state | Totals match fixtures; client cannot send points | Unit + security tests | 2 |
| R11 p1 | P0 | Skill-level feedback, 3 scores | Criterion outcomes → feedback text, bands | Per-skill explanation shown | Unit + e2e | 2–3 |
| R12 p2 | P0 | Overall score, strengths, weaknesses, recommendations | §7 rules | Arithmetic exact; no generic filler | Fixtures | 2 |
| R13 p2 | P0 | Transparent, primarily rule-based scoring; AI optional | Deterministic engine; AI absent by default | App fully works offline from models | Run with no keys; grep for model calls | 2 |
| R14 p2 | P0 | Next.js + FastAPI | App Router frontend, FastAPI backend (Architecture.md) | Both build/run | Builds, health check | 2 |
| R15 p2 | P0 | SQLAlchemy; SQLite or PostgreSQL | SQLAlchemy 2.x + Alembic; **SQLite (WAL)** default | Migrations apply on empty DB | Migration test | 2 |
| R16 p2 | P0 | Validation, structured APIs | Pydantic schemas, `extra=forbid`, error envelope | 422/409/404 per contract | Contract + invalid-payload tests | 2 |
| R17 p2 | P0 | Persist attempts, actions, results | Tables in Architecture.md §Data | Survives refresh and backend restart | Restart test | 2 |
| R18 p2 | P0 | Clean, maintainable code | Feature-oriented modules; narrow client boundaries | Lint/type clean; reviewable | Review + CI scripts | 2–4 |
| R19 p2 | P0 | Source in GitHub repo | Owner publishes; no auto-push | Repo reachable; no secrets | Manual check | 5 |
| R20 p2 | P0 | Functional sandbox | End-to-end persisted run | Excellent run = 100 live | e2e on local and live | 3,5 |
| R21 p2 | P0 | README (architecture + setup) | Expand README | Clean-checkout reproduction | Fresh clone test | 5 |
| R22 p2 | P0 | Schema + scoring docs | Architecture.md §Data, ASSESSMENT.md §6 kept in sync | Docs match migration/rubric | Diff check at Ph 5 | 5 |
| R23 p2 | P0 | Deploy to 13.220.125.42 | Docker Compose + Nginx if allowed | Live external smoke test | External browser run | 5 |
| R24 p2 | P0 | Candidate can explain everything | Walkthrough notes in docs; small codebase | Candidate-led walkthrough | Phase 06 | 6 |
| R25 p3 | P0 | Review Vivoki features, UX, workflow, value | RESEARCH.md | Sourced notes + limitations | Done in Ph 1 (public pages only) | 1 |
| R26 p3 | P0 | Professional Vivoki presentation | Deck from RESEARCH.md §9 | Verified facts only; proposals labelled | Review vs source register | 5 |
| X01 | P1 | Evidence links + opened-before-link rule | `evidence_links` table, server check | Cannot link unopened/foreign evidence | Tests | 2 |
| X02 | P1 | Honest autosave with conflict handling | Per-record revision, 409 | No silent overwrite; retry preserves edits | Tests + manual offline | 2–3 |
| X03 | P1 | Accessibility WCAG 2.2 AA target | Design.md rules | axe clean; keyboard run | axe + manual | 3–4 |
| X04 | P1 | Attempt ownership via cookie capability | Hashed token, HttpOnly cookie | Cross-attempt access 404 | Security tests | 2 |
| X05 | P1 | Deterministic feedback with evidence citations | Feedback keyed by atom | Cites EV/policy IDs | Fixtures | 2 |
| X06 | P1 | Reduced-motion, responsive 375→1920 | CSS only | No overflow, usable | Screenshots | 3–4 |
| X07 | P1 | Backup/restore note for SQLite | `sqlite3 .backup` doc/script | Restore tested | Ph 5 | 5 |
| P2-1 | P2 | Printable/JSON result export | Download from summary | — | — | 4+ |
| P2-2 | P2 | Optional advisory AI feedback on free text, off by default | Separate field, never scored | Needs owner approval (RED) | — | — |
| P2-3 | P2 | Second scenario | — | — | — | — |
| OOS | OOS | Proctoring/tab-switch tracking, LMS/SSO, admin dashboard, leaderboards, payments, real email, uploads | — | — | — | — |
| U01 | PROV | Official skill names/weights | Provisional A40/B35/C25 | Owner confirms or replaces in rubric file | Q1 | 2 |
| U02 | PROV | Revised deadline, AWS access, repo visibility, TLS/domain, optional candidate name | See Architecture.md §Deployment | Owner input | Q2–Q5 | 5 |

## Functional journey
**Briefing:** role, case, time (~25–30 min), included evidence, assessed skills, “simulated” notice; Start / Resume. **Vault:** list + viewer, filter by type, search, notes, “informs finding” tags. **Triage:** finding stepper, structured fields, evidence picker restricted to opened items, rationale; save states. **Inbox:** three threads, choice fields + draft editor, READY toggle. **Review:** completeness checklist, unanswered items with deep links, pending-save indicator, warning for incomplete submit, explicit “Submit final assessment”. **Summary:** overall /100, three skill cards, criterion table (earned/max + explanation + evidence IDs), strengths, weaknesses, recommendations; reopen is read-only.

## Acceptance targets
Actual e2e on local and live; no fake results/dead controls; no lost acknowledged saves; no cross-attempt read/write; invalid IDs rejected; duplicate submit returns one result; **no answer key, `required` sets or point values in any pre-submission API response or JS bundle**. A public repo exposes the rubric; this is a demonstration limitation, not production anti-cheating (Architecture.md §Security).

Widths: 375, 390, 768, 1024, 1280, 1440, 1920. WCAG 2.2 AA target, keyboard workflow, reduced motion. Lighthouse targets (performance 90+, accessibility 95+, best-practices 95+) are measured and reported, not promised; SEO not a priority.

## Unresolved
Skills (Q1), deadline (Q2), AWS details (Q3), repo/PDF publication (Q4), candidate identity fields (Q5), parent/child wording (Q6). None blocks Phase 02: all are reversible or isolated (rubric file, config, deployment).
