# phases.md — Six-phase controlled implementation plan

**Status:** current streamlined roadmap, 2026-12-01. No artificial sub-phases.

Each phase: Read context → Plan current phase → Implement authorized scope → Verify → Report → Stop. Complete independent work in the phase without unnecessary approval interruptions. Use targeted checks during development and consolidated regression at phase boundaries. No auto-commit/push. See rules.md for optimization.

| Phase | Work and deliverables | Completion gate | Suggested commit |
|---|---|---|---|
| 01 Research, Specification & Design | Read all assignment pages; research Vivoki and interviewing IWIL Ignite; verify skills and workflow, inventory installed tools, original scenario/evidence/rubric, architecture and UI design. Record verified claims, assumptions and sources. Collect slide research. No application code or infrastructure access. | All requirements traced, rubric manually scoreable, coherent design and architecture, uncertainties disclosed, blocking decisions resolved or explicitly accepted. | `docs: establish VeyrSec assessment and engineering baseline` |
| 02 Engineering Foundation & Backend | Scaffold required frameworks; stable dependencies; SQLAlchemy models, migrations, scenario seeds, validated APIs, attempt ownership, journaling, autosave, finalization, scoring, feedback, tests, deployment baseline. | Full API lifecycle with persistent state and correct results; security and transaction tests on chosen database. | `feat: implement persistent assessment backend and scoring` |
| 03 Complete Frontend & Assessment Experience | Shared tokens, shell, briefing, Evidence Vault, Triage, Inbox, review, summary; integrate real APIs and all states; responsive, accessible UI. | Full browser lifecycle with actual persisted results, no dead controls or placeholders. | `feat: deliver interactive candidate assessment workspace` |
| 04 Quality Assurance & Final Refinement | Focused independent audit, correctness and adversarial tests, ownership, scoring, conflicts, persistence, accessibility, visual critique, responsive checks, production build, performance and dependency review; fix verified defects. | No unresolved critical defects; actual tests and screenshot review recorded. | `fix: harden assessment integrity and refine candidate experience` |
| 05 AWS Deployment & Submission | Authorized host inspection, deployment, persistent storage, proxy, health, external smoke, restart check; final README, schema/rubric docs, GitHub and professional Vivoki presentation. | Actual live workflow verified and every mandatory deliverable complete; no credentials exposed. | `docs: finalize deployment and submission evidence` |
| 06 Technical Walkthrough & Final Acceptance | Walk actual files/functions, requests, DB transactions, scoring examples, trade-offs, UI rationale, security and deployment; final requirements audit and demo. | Candidate can independently explain system; all release claims verified and limitations stated. | `docs: finalize technical walkthrough and acceptance` |

## Phase 01 outcome and Phase 02 inputs
Phase 01 executed 2026-12-01 (documentation only). Phase 02 starts from: ASSESSMENT.md §3–§8 (evidence text, fields, rubric atoms, expected scores → seed files and test fixtures), Architecture.md §1–§8 (decisions, 11-table schema, API, verification list), PRD matrix X01–X07. Phase 02 first verifies actual dependency compatibility (SQLAlchemy 2.1 + Alembic, TypeScript 6 + typescript-eslint, ESLint + eslint-config-next) before pinning. Owner questions Q1–Q6 (RESEARCH.md §3) are non-blocking.

## Phase 02 outcome
Executed 2026-12-01: backend (FastAPI, SQLAlchemy 2.1, Alembic, SQLite WAL), deterministic scoring, full API lifecycle, security/concurrency/persistence tests, frontend foundation only. See SESSION_HANDOFF.md and docs/WALKTHROUGH.md. Phase 03 inputs: API contracts in Architecture.md §4 (+ OpenAPI at `/api/docs`) and `GET /scenarios/glass-ledger` for finding field schemas.

## Phase 03 outcome
Executed 2026-12-01: scenario 1.0.1, design system, briefing, Vault, Triage, Inbox, Review, Summary on the real API, Playwright and axe verification. See SESSION_HANDOFF.md and WALKTHROUGH.md sections 9-12.

## Phase 04 outcome
Executed 2026-12-01, PARTIAL: hardening, CSP, logging, UI fixes, full responsive/axe/perf verification. Docker and Firefox/WebKit not run. See SESSION_HANDOFF.md and WALKTHROUGH.md section 13.

## Execution priorities
P0 mandatory assignment and presentation. P1 original evidence, strong UI/UX, integrity, persistence and accessibility. P2 optional enhancements only after P0/P1 and explicit benefit. Research/presentation notes, architecture decisions and handoffs updated incrementally; do not delay all verification until Phase 04. Early authorized deployment prerequisites may be checked when permission is given, not by scanning IPs. Do not invent a deadline; extension end is unknown.

## Phase 06 Technical Walkthrough & Final Acceptance (2026-12-02): PASS (documentation only)
No feature changes. Added WALKTHROUGH 17.1-17.12, INTERVIEW_PREP.md, DEMO_SCRIPT.md; corrected the Neon-persistence wording; found the GitHub repo is **public** (docs said private) with the employer PDF retrievable from commit `d9a9c2f`; drafted the submission message. Owner actions: repo visibility/PDF decision, Neon/Render dashboard checks (WALKTHROUGH 17.12), RESEARCH Q1/Q6, personal review of the walkthrough. Nothing committed, pushed or sent.

## Phase 05 final verification (2026-12-02): PASS (with documented limitations)
Live at https://veyrsec.onrender.com on Render free + Neon PostgreSQL. 13 Playwright tests against the live URL pass (100/53/24, conflict, autosave failure, isolation, immutability, CSP, responsive + axe at 1280-390); header, cookie, CSRF, origin, docs-disabled and answer-key checks pass; rate limit not bypassable by spoofed headers; data survived a free-tier idle period (consistent with an external database; not conclusive proof of Neon). Not verified: Neon dashboard, Render logs, real Safari/screen reader/200% zoom. Details: WALKTHROUGH section 16. Earlier record follows.

## Phase 05 earlier outcome (2026-12-02): PARTIAL
Done: Docker build/run, production rehearsal behind Nginx, Firefox + WebKit, Vivoki presentation, docs. The employer then authorized Render/Vercel instead of AWS: PostgreSQL compatibility implemented and verified on PostgreSQL 17 (106 tests); single-container Render image and `render.yaml` built and run at free-tier limits. **Pending:** Neon project, Render service, live verification (dashboards not reachable from this session; repo changes must be pushed). Details: WALKTHROUGH sections 14-15.

## Final checklist
- [ ] Four required workspaces and one coherent case; three skills with criteria and scoring.
- [ ] Actions, attempts and results persist; reload/resume and safe retries tested.
- [ ] Final scoring is deterministic, explainable and derived from stored records.
- [ ] Security, ownership, invalid inputs, duplicate submit and stale updates tested.
- [ ] Actual desktop/tablet/mobile visuals, keyboard, focus, contrast and reduced motion checked.
- [ ] Stable dependency set; build/lint/type and relevant automated checks pass.
- [ ] Complete GitHub repository, reproducible README, schema and scoring docs.
- [x] Authorized deployment (Render + Neon, replacing AWS) externally verified; persistence and limitations documented.
- [ ] Vivoki presentation uses verified company claims and distinguishes proposed applications.
- [ ] Candidate understands implementation and alternatives; final handoff accurate.

## Phase report
`PHASE / STATUS (PASS, PARTIAL, BLOCKED) / implemented / actual verification / material decisions / files / deviations and blockers / next / suggested commit`. Record what was not tested. No fake PASS, unnecessary phases or repeated reports.
