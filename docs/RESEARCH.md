# RESEARCH.md — Evidence and research register

**Status:** Phase 01 research, 2026-12-01. Labels: **[OBS]** directly observed on a public page today · **[PUB]** verified public fact · **[CAND]** candidate-provided · **[INF]** reasonable inference · **[OPEN]** unresolved. Nothing behind a login was accessed (no account created, no simulation started, no scraping beyond reading public pages).

## 1. Vivoki — what is verified
| # | Finding | Label | Source (checked 2026-12-01) |
|---|---|---|---|
| 1 | Vivoki is an “AI Skill Intelligence Platform”: assess practical AI judgment in workplace scenarios, give a personalised learning path. Headline: “Understand your AI readiness. Build real capability.” | OBS | https://vivoki.ai/ |
| 2 | Operated by **Vivoki Inc.** (Terms and Privacy Policy). Not Vivoka (voice-AI company) or Vervoe (skills tests) — similar names, different organisations. | PUB | https://vivoki.ai/terms , /privacy |
| 3 | Individual flow: 40 questions, ≈45 min, free, verified certificate; MCQ + spoken/typed answers; integrity monitoring (tab switches, paste, focus). Four domains: AI Foundations, Functional AI, Compliance & Ethics, Security & Risk; score /100 with level labels (e.g. “Proficient”). | OBS | https://vivoki.ai/ , /integrity |
| 4 | Four steps: The Test → Your Score → Learn from Stories → Practice & Proof (voice tutor, daily question, shareable verifiable certificate). | OBS | https://vivoki.ai/ |
| 5 | Scoring statement: MCQ checked against a professionally reviewed answer key; written/spoken answers scored by an AI against an answer guide on **8 parameters**. | OBS (marketing claim, not audited) | https://vivoki.ai/ |
| 6 | Integrity page: LLM evaluation “works alongside our rule-based system … (not alone)”; flagged answers go to human review; appeals within 14 days. | OBS | https://vivoki.ai/integrity |
| 7 | Organisations: cohort analytics, role benchmarking, LTI 1.3 / gradebook passback (Canvas, Moodle, Google Classroom), SSO; free pilot sandbox; “75+ simulation scenarios”. | OBS | https://vivoki.ai/ |
| 8 | **Workplace Simulations** (“Simulation Packs”): authentic inboxes, confidential evidence, company policies, submitted decisions; 1 coin per simulation; 6 behavioural competencies (names not shown publicly). Packs: HR, Engineering, Finance, Sales, Marketing, **Cybersecurity & Digital Ethics**. | OBS | https://vivoki.ai/simulations |
| 9 | **Cybersecurity & Digital Ethics suite**: 3 role tracks × 5 scenarios = 15 — *Cybersecurity Analyst*, *Data Privacy & Protection Specialist*, *Security Governance & Compliance Specialist*. Pack text: “security incident analysis, data privacy & protection, and governance & compliance.” | OBS | https://vivoki.ai/simulations?pack=security |
| 10 | Cybersecurity Analyst scenarios (id, level, ≈time): SEC-CYB-01 The Suspicious Email (intro, 15 min, free preview) · -02 **Unusual Account Activity** · -03 The Employee Who Has Too Much Access · -04 The Unknown USB Device · -05 The Security Vulnerability (advanced, 20 min). Each card lists *Included Evidence* (e.g. “SIEM Authentication Telemetry”, “Account Security Policy POL-SEC-ACC-03”) and four *ASSESSED* competencies (SEC-CYB-02: Security Awareness, Analytical Reasoning, Risk Assessment, Responsible Action). | OBS | same |
| 11 | Visual language: white surface, deep indigo (`rgb(17,0,69)` ≈ #110045) for headings/primary buttons, **serif display headings** (system serif stack) with Inter body, “eyebrow” caps labels, pill tags. | OBS (computed styles) | https://vivoki.ai/ |

**Not verified / not observable publicly [OPEN]:** the *three predefined skills* named in the PDF; the actual in-simulation workspace (Evidence Vault / Triage / Inbox screens) and results screen; the PDF's “pillar” wording. The pack's three role tracks or the three phrases in finding 9 *may* correspond to the three skills — an **inference only**. **Ask the candidate/employer** (Q1 below). The home-page dashboard (“Sarah Jenkins, 78/100”) is a marketing demo, not user data. Statistics on the home page are attributed on-page to Microsoft/LinkedIn, Salesforce, IBM, HBS/BCG; not independently checked and not to be repeated as VeyrSec claims without checking the originals.

## 2. IWIL Ignite and the Vivoki relationship
- **IWIL Ignite** [PUB]: “Global Digital Literacy & AI Incubation Organization”; site describes IWIL Ignite Foundation as a non-profit and North-American chapter of IWIL (founded ≈5 years ago, India/South Asia/Africa), with the goal of skilling 100,000 people in Canada/globally by 2030; programmes for women, immigrants, students, startups; founder/director **Deepa Sayal** (named on its team page). https://iwilignite.com/ — an April 2026 press release repeats the 100,000-by-2030 goal (found via search; not opened in full).
- **Relationship** [CAND + INF]: the candidate says IWIL Ignite interviewed them and is Vivoki's child company. **Observed:** Vivoki's site footer social links (Facebook IWILindia, Instagram/LinkedIn/YouTube `iwilignite`) point to IWIL accounts, and the Vivoki footer/Terms name only Vivoki Inc. The IWIL homepage does not mention Vivoki in the page text I read, and neither Vivoki page names IWIL or a parent/subsidiary. **Conclusion:** a close association is evidenced; the *corporate parent/child* relationship is **candidate-provided and not publicly verified**. Presentation wording: “IWIL Ignite (the organisation that interviewed the candidate and whose social channels Vivoki links)”; do not state “subsidiary”.
- LinkedIn page not opened (login wall / not needed). No private data collected.
- IWIL's cookie banner and contact details exist publicly; none are needed here and none are recorded.

## 3. Translating findings into decisions
| Finding | Decision |
|---|---|
| 8–10: inbox + evidence + policy-document structure; scenario cards with *Included evidence* and *Assessed* tags | VeyrSec briefing mirrors the card (case ID `VS-GL-01`, ≈25–30 min, included evidence, assessed skills) — original IDs, not Vivoki's. |
| 10: Vivoki already has “Unusual Account Activity” | Glass Ledger adds approved-maintenance noise, an MFA-accepted login, audit-gap uncertainty and three-stakeholder comms so it is clearly distinct. |
| 6: LLM only alongside rules; human review for flags | Same stance: deterministic score; AI optional/advisory P2; free text routed to human review. |
| 3: Vivoki monitors tab switching/paste | **Not copied** — surveillance is out of scope, adds privacy burden; VeyrSec relies on server-side integrity of structured answers. Noted as a possible future module. |
| 11: serif headings + deep indigo | Keep editorial identity; charcoal-indigo `#1C1C28` is in the same family; use system serif for page headings only (Design.md). |
| 7: LMS/cohort features | Out of scope; mention as where VeyrSec would integrate (a new simulation pack). |
| “Compliance & Ethics / Security & Risk” domains vs PDF's “Cybersecurity & Compliance pillar” | Treat as the same area; **[OPEN]** terminology to confirm. |

**Open questions for owner (non-blocking):** Q1 Are the three skills named in your interview/brief? Q2 Revised deadline? Q3 AWS: credentials, OS, size, existing services, ports, domain/TLS? Q4 Repository visibility and whether the PDF may be committed publicly? Q5 Is optional candidate name/email wanted on attempts (default: none)? Q6 Parent/child wording OK for slides?

## 4. Cybersecurity references (verified)
- **NIST SP 800-61 Rev. 3**, *Incident Response Recommendations and Considerations for Cybersecurity Risk Management: A CSF 2.0 Community Profile*, final **3 April 2025**; supersedes Rev. 2. Used for: incident response embedded in CSF 2.0 functions (Detect → Respond → Recover; Govern/Identify/Protect for preparation); the triage → contain → preserve → communicate → document flow in POL-IR-02. https://csrc.nist.gov/pubs/sp/800/61/r3/final (I confirmed existence/date via the CSRC project page; I did not read the full text — rubric wording is VeyrSec's own, not quoted NIST).
- **NIST SP 800-53 Rev. 5**, current release 5.2.0 (27 Aug 2025). Used only as vocabulary: AC-6 least privilege, AU-6 audit review, IR-4/IR-5/IR-6 incident handling/monitoring/reporting. AC-6/AU-6 text not re-read; do not quote. https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final
- No jurisdiction-specific law (GDPR, CCPA, etc.) is used; the fictional policy defers notification decisions to Compliance, which keeps the case jurisdiction-neutral.

## 5. Stack and licence verification (npm/PyPI/endoflife.date, 2026-12-01)
Registry “latest” observed: Next 16.4.6 (Node ≥20.9) · React 19.3.1 · TypeScript 7.0.2 (**but** typescript-eslint 8.74.0 peer `<6.1.0`; TS 7 treated as too new → use **6.0.3**) · Tailwind 4.3.5 · geist 1.9.2 (**SIL OFL 1.1**) · lucide-react 1.85.0 (ISC) · Playwright 1.65.1 · ESLint 10.16.0 · FastAPI 0.165.0 · SQLAlchemy 2.1.9 · Alembic 1.20.1 · Pydantic 2.14.4 · Uvicorn 0.55.0 · pytest 9.2.0 · httpx 0.29.0. Node 24 LTS (EOL 2028-04-30) and Node 26 LTS (since 2026-10-28) both supported; local machine has Node 24.22.1, Python 3.13.3 (EOL 2029-10), Docker 29.9.3. **These are candidates, not installs**; Phase 02 must resolve actual peer compatibility (esp. SQLAlchemy 2.1 + Alembic, ESLint 10 + eslint-config-next, TS 6) before pinning.

## 6. Previous-project lessons (carried forward)
Basis: the lessons table already in the project history and the folder list on disk (`D:\Fun` contains AHI, Aegis, Axenloom, LedeSift, Perzforge, Pokemon Necrox, RafterFlow, RouteTune, TaskWitness, VeyraQ, pactrieve, SME-Cyber and others). **Repositories were not audited this phase** (rules: no exhaustive rereads; no claim of access to past chats). Concrete application to VeyrSec:
| Lesson | Where applied |
|---|---|
| AHI/Knull: evidence identity, uncertainty, reproducible evaluation | Stable EV IDs; confirmed/suspected/insufficient classes; snapshot-replay reproducibility test |
| Pactrieve: inspection, split pane, no fabricated citations | Vault list/detail; evidence links must reference real opened items |
| RafterFlow / TaskWitness: deterministic logic, audit log, idempotency | Pure scoring engine; action journal; no-op identical PUT; one result per attempt |
| FloNeo/NEO: server-authoritative state, explicit review/submit | Review screen, atomic submit, 409 on writes after submit |
| Axenloom: explicit interaction states, keyboard | Save-state model, list/detail keyboard nav |
| Perzforge: async errors/recovery | Retry, preserved unsaved edits, conflict handling |
| RouteTune: independent expected outcomes | §8 of ASSESSMENT.md, second-implementation check |
| LedeSift / OTR: readable typography, warm balance, Signal→Insight→Trust | Paper surfaces, serif headings, restrained accents |
| Necrox: visual acceptance ≠ tests, avoid micro-phases | Screenshot acceptance list; six phases only |
| Avoid: RAG, orbs, microservices, heavy evidence platforms, duplicate mobile app | Architecture “explicitly avoid” list |

## 7. Installed skills and tools (this session; Claude Code only)
Codex/Cursor configurations were **not** inspected. Available and relevant: **ponytail** (active at *full* via session hook; lazy-senior-dev rules; used for scope control and final “skipped/risk” note) · **caveman** (terse-answer mode; only its listing was read, style applied to reports without invoking the skill) · design/UX skills for Phase 03 (`frontend-design`, `design-skills:*`, `vectorlab-ux-skills:*` incl. `page-patterns`, `keyboard`, `anti-slop`, `design:accessibility-review`) · engineering skills (`engineering:architecture`, `testing-strategy`, `deploy-checklist`, `backend-design:*`, `zizi-skills:security-and-hardening`) · built-in browser pane (used for Vivoki/IWIL public pages; screenshots limited because the pane was not displayed) · `anthropic-skills:pptx` for the presentation (Phase 05). Not used this phase: figma/notion MCP, subagents (no parallel work justified — one sequential research pass was cheaper), and no skills installed. Limits: browser screenshots unavailable while pane hidden; no authenticated Vivoki access.

## 8. UI references
Observed: vivoki.ai only. Wiz, Chainguard, Semgrep, Socket, Linear, Mobbin/Godly/21st.dev/Aceternity/Magic UI were **not opened** this phase; Design.md therefore takes principles from general professional-tool conventions (list/detail inspector, status chips, keyboard-first lists) and Vivoki, and does not attribute specific layouts to them. Optional Phase 03 spot-check of 2–3 references is P2.

## 9. Presentation source register (Vivoki deck, deliverable in Phase 05)
Outline: 1 What Vivoki is → 2 The AI-readiness gap (Vivoki's framing; check third-party stats at source before quoting) → 3 Value proposition → 4 Candidate journey (4 steps) → 5 Assessment method (answer key + 8-parameter rubric + integrity + human review) → 6 Workplace Simulations (6 packs, inbox/evidence/policy/decision) → 7 For organisations (cohorts, LMS, SSO) → 8 Cybersecurity & Digital Ethics suite (3 tracks, 15 scenarios) → 9 Proposed application: VeyrSec as a new simulation (clearly labelled *proposal*) → 10 Next steps. Facts allowed: rows 1–11 of §1 with their URLs and date 2026-12-01. IWIL Ignite: one line, with the relationship caveat in §2. No customers, founders of Vivoki, funding or metrics — none were found publicly.
