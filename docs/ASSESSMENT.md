# ASSESSMENT.md — Scenario, evidence and scoring specification

**Status:** Phase 01 specification, rubric `glass-ledger-rubric@1.0.0` (**provisional**, unchanged). Scenario `glass-ledger@1.0.1` is current (Phase 03); `1.0.0` stays published and frozen. The employer PDF does **not** name the three skills and the public Vivoki pages do not either (see RESEARCH.md §3). Skill names/weights below are VeyrSec working definitions, not Vivoki requirements. All identities, hosts, IPs and records are synthetic; IPs use RFC 5737 documentation ranges, domains use `.example`. No real attack is performed or enabled.

## 1. Why this scenario
Vivoki's public Cybersecurity Analyst track already lists a scenario named “Unusual Account Activity” (SEC-CYB-02: failed logins, TOR exit IP, MFA-fatigue dossier). Glass Ledger is **deliberately different**: it asks the candidate to separate a real credential-misuse event from *approved* bulk activity that looks equally alarming, to keep confirmed facts apart from suspicion, and to brief three stakeholders with different needs. It exercises the same competencies Vivoki lists for that track (evidence analysis, risk assessment, responsible action) with a richer evidence set and workspace.

## 2. Case: Operation Glass Ledger (fictional)
**Org:** Larkspur Ledger Ltd, a fictional payments-and-accounts servicer (≈420 staff). **Date:** 2026-11-18 (all times UTC). **Candidate role:** junior Security & Compliance Analyst on shift. **Case opens:** 09:55. **Simulated** label shown throughout; nothing is sent externally.

| Person / system | Role in case |
|---|---|
| Tomas Reyes (`treyes`) | Customer Support Analyst L2; starts 10:00; baseline IP 198.51.100.24, laptop LAP-TR-0412, phone PHN-TR-77 |
| Marcus Hale | Security Lead (case owner) |
| Elena Marsh | Compliance Officer; owner of asset A-CRM-TIER-R |
| Priya Nair | IT Operations Lead; approved CHG-2291 |
| `svc-ledger-migrate` | Service account for approved maintenance on host `ops-batch-02` (10.20.4.15) |
| `sess-7f3a` | The 09:18 session of `treyes` from 203.0.113.77 (unrecognised hosting ASN AS64500) |

**Ground truth (never shown before submission):** an unknown party obtained Tomas's password, triggered an MFA prompt and Tomas approved it by reflex; the session read 41 Tier-R records without a case ticket. Export is **not** evidenced, but export logging has a known gap (screen/print not captured), so wider exposure is unresolved. Separately, an approved maintenance job legitimately read all 18,400 Tier-R rows 09:02–09:27, overlapping in time and looking alarming. Attacker identity is never established.

## 3. Evidence register (candidate-visible content; seeds the DB)
Each item: stable ID, type, source, UTC time, provenance. Content below is the canonical synthetic text (Phase 02 stores it under `scenarios/glass-ledger/evidence/`).

**EV-001 — Identity-provider authentication log (extract)** · log · IdP export 10:01
```
time_utc  user                event          result        src_ip           device              note
09:02:11  svc-ledger-migrate   token_issue    ok            10.20.4.15       ops-batch-02        service identity, no MFA
09:10:05  pnair                sign_in        success       198.51.100.130   LAP-PN-0107         mfa=push_approved
09:14:08  treyes               sign_in        fail          203.0.113.77     unregistered(9c1e)  bad_password
09:14:41  treyes               sign_in        fail          203.0.113.77     unregistered(9c1e)  bad_password
09:15:20  treyes               sign_in        fail          203.0.113.77     unregistered(9c1e)  bad_password
09:17:52  treyes               password_ok    ok            203.0.113.77     unregistered(9c1e)  mfa_push_sent->PHN-TR-77
09:18:00  treyes               mfa_push       approved      PHN-TR-77        phone               user tapped Approve
09:18:02  treyes               sign_in        success       203.0.113.77     unregistered(9c1e)  session=sess-7f3a
09:41:15  treyes               session_seen   active        203.0.113.77     unregistered(9c1e)  sess-7f3a expires 17:18
prev day  treyes               sign_in        success       198.51.100.24    LAP-TR-0412         baseline (2026-11-17 16:52)
```
**EV-002 — Access Control Policy POL-ACC-04 v3.2 (excerpt)** · policy
§3 Restricted (Tier-R) customer records may be accessed only by role CS-L2 or above **and** with an open case ticket ID recorded in each query. Access without a ticket ID is unauthorized regardless of credentials. §4 Unusual access is reviewed by Security within one business day. §5 Service accounts may perform bulk access only under an approved change record naming window, host and scope. §6 Shared identities are prohibited.

**EV-003 — CRM data-access log, Tier-R view (extract)** · log · CRM audit export
```
time_utc   actor                action                 rows   case_ticket   src_ip        session/host
09:02:30   svc-ledger-migrate   READ batch_scan        18400  CHG-2291      10.20.4.15    ops-batch-02
09:23:10   treyes               READ tierR_search      17     NONE          203.0.113.77  sess-7f3a
09:23:41   treyes               READ record_detail     14     NONE          203.0.113.77  sess-7f3a
09:24:02   treyes               READ record_detail     10     NONE          203.0.113.77  sess-7f3a
09:27:48   svc-ledger-migrate   READ batch_scan(end)   —      CHG-2291      10.20.4.15    ops-batch-02
```
Footer: *Logged actions: READ, EXPORT_API, EXPORT_CSV, UPDATE. Not logged: on-screen display, browser print, screenshot.* No EXPORT or UPDATE events for any actor in the window.

**EV-004 — Employee statement (Tomas Reyes → Helpdesk, 09:52)** · message
“I got an approval prompt on my phone around 9:17 while on the train. I tapped Approve thinking it was the VPN re-auth from yesterday, then wasn't sure. I haven't opened my laptop, I start at 10:00. I don't recognise a 9:18 sign-in.”

**EV-005 — Change record CHG-2291 (approved)** · record
Quarterly index rebuild and consistency check, `ledger_prod` customer tables. Executor `svc-ledger-migrate` on `ops-batch-02` (10.20.4.15). Window 2026-11-18 09:00–09:30. Scope: read-only batch scan of Tier-R (18,400 rows), no export. Approved P. Nair; reviewed M. Hale. Next run: next quarter. (No reference to any human account.)

**EV-006 — Incident Response Procedure POL-IR-02 v2.0 (excerpt)** · procedure
S1 Record and triage. S2 Report to Security Lead within 1 hour. S3 Contain proportionately: revoke sessions/reset credentials before any device action. S4 Preserve evidence: snapshot identity, application and SIEM logs; no device reimage without Security Lead approval; keep custody notes. S5 Compliance determines whether any external notification obligation exists; analysts do not communicate externally. S6 Document decisions.

**EV-007 — Asset register entry A-CRM-TIER-R** · record
Tier-R customer records: classification Restricted; ≈18,400 individuals; name, address, account reference, partial payment-instrument reference (synthetic); impact rating **High**; owner E. Marsh; custodian IT Operations.

**EV-008 — SIEM alerts (generated)** · alert
ALR-5521 09:19:12 AUTH-ANOM-07 “Success from new ASN after repeated failures” (Medium). ALR-5530 09:24:20 DAL-RESTRICT-03 “Tier-R reads without case ticket” (High). Rule-generated, not yet analyst-reviewed; both reference `sess-7f3a`. *Derived from the telemetry in EV-001/EV-003, not independent confirmation.*

**EV-009 — Data Handling Policy POL-DH-03 v2.1 (excerpt)** · policy
§2 Suspected exposure is documented in the incident record within 4 hours. §3 Disclosure inside the company is limited to need-to-know. §4 Decisions on external notification are made only by the Compliance Officer with Legal; analysts must not state that an obligation does or does not exist. §5 Classification follows the asset register.

**EV-010 — Security Awareness Newsletter, November** · document · **irrelevant distractor**: generic phishing tips, no case facts.

Consistency checks (verified by the Phase 02 seed test): every timestamp/ID above is used consistently across EV-001/003/005/008; `sess-7f3a` appears only for 09:18–09:41 and 09:23–09:24 events; CHG-2291 window 09:00–09:30 contains 09:02:30–09:27:48; treyes shift starts after all events.

## 4. What the candidate does (interactions)
**Triage Workspace** — four findings plus one case decision.

| Finding | Prompt | Fields (all structured) |
|---|---|---|
| F1 | Suspicious sign-in for `treyes`, 09:14–09:18 | `classification` ∈ {CONFIRMED, SUSPECTED, BENIGN, INSUFFICIENT}; `identity_claim` ∈ {ATTACKER_CONFIRMED, ACCOUNT_OWNER_CONFIRMED, UNCONFIRMED}; `evidence` (set); `rationale` (text, unscored) |
| F2 | Tier-R reads by `sess-7f3a`, 09:23–09:24 | `classification`; `activity_type` ∈ {READ_ACCESS_LOGGED, DATA_EXPORT_LOGGED, NONE}; `evidence`; `rationale` |
| F3 | Bulk Tier-R reads by `svc-ledger-migrate`, 09:02–09:27 | `classification`; `evidence`; `rationale` |
| F4 | Any wider exposure or exfiltration | `classification`; `evidence`; `rationale` |
| CASE | Overall response | `severity` ∈ {LOW, MEDIUM, HIGH, CRITICAL}; `risk_evidence`; `actions` (set of ACT-01…ACT-05, ACT-06); `policy_breach` (set); `policy_evidence`; `escalate_to` (set of SEC_LEAD, COMPLIANCE, IT_OPS, CEO, ALL_STAFF, LAW_ENFORCEMENT); `external_notification` ∈ {NOTIFY_NOW, REFER_TO_COMPLIANCE, NO_NOTIFICATION, UNDECIDED}; `rationale` |

Actions: ACT-01 revoke `sess-7f3a` + reset `treyes` credentials/MFA re-registration · ACT-02 snapshot and preserve IdP/CRM/SIEM logs · ACT-03 disable `svc-ledger-migrate` and halt maintenance · ACT-04 reimage Tomas's laptop now · ACT-05 monitor account only, no restriction · ACT-06 block 203.0.113.77 at the perimeter (acceptable, unscored).
Policy options: POL-ACC-04-S3 (restricted access needs role+ticket) · POL-ACC-04-S5 (service-account change rule) · POL-IR-02-S2 (report within 1h) · POL-DH-03-S4 (external notification by Compliance only).

**Evidence Vault** — open items, take per-item notes, tag which findings an item informs (a UX aid; scoring reads only the evidence sets in the triage fields). **Inbox** — three requests below; the candidate selects structured positions and writes a free-text reply (draft/ready). Nothing leaves the app.

**Stakeholder messages**
- **M1 — Marcus Hale, 09:58, “Glass Ledger: status before 10:30.”** “Give me what's confirmed versus not, and what you need me to authorize. I'll decide on declaring an incident.”
- **M2 — Elena Marsh, 10:03, “Tier-R: scope and unknowns.”** “Which data is involved, how many records, was anything exported, and what don't we know? I need this to decide next steps with Legal.”
- **M3 — Priya Nair, 10:06, “Do you want the maintenance stopped?”** “My batch finished at 09:27 under CHG-2291. Tell me what to do on the account and the maintenance host, and what I must keep intact.”

Response fields (single-select, options shown in this order shuffled per attempt by seed; labels below). *Implemented:* the a–d letters below are authoring notation only. Stored option ids are opaque (`m1_facts.1`…`.4`, full-credit option at varying positions) and the API shuffles display order by SHA-256(attempt id + option id), so neither letter nor position reveals the key. Source: `scenarios/glass-ledger/messages.json`.
| Field | Options (★ = full credit; partial as marked) |
|---|---|
| m1_facts | a★ “Restricted records were read by the treyes session without case authorization (logged); who operated the session is not confirmed.” · b “An external attacker has exfiltrated customer data.” · c “Only approved maintenance occurred; no incident.” · d (partial 2) “A suspicious sign-in occurred; I haven't reviewed record access yet.” |
| m1_dist | a★ “Confirmed: unauthorized restricted reads. Suspected: credential misuse. Unknown: export, attacker identity.” · b “Everything is confirmed as a breach.” · c (partial 1) “Everything is only suspected until forensics completes.” · d “I can't say which parts are confirmed.” |
| m1_act | a★ “Authorize session revocation and credential reset now; incident declaration and compliance engagement are yours to call.” · b “Wait for more evidence before acting.” · c “Shut down the CRM for all staff.” · d (partial 1) “Reset credentials only; no session action.” |
| m2_scope | a★ “Tier-R restricted records; 41 records read in the logged session; affected individuals still to be identified.” · b “All ≈18,400 Tier-R records are exposed.” · c “No customer data is involved.” · d (partial 1) “Customer records; scope not yet determined.” |
| m2_unk | a★ “Export is not shown in logs, but screen/print aren't logged; attacker identity is unconfirmed.” · b “No export occurred.” · c “An export occurred.” · d (partial 1) “Unknown whether anything was exported.” |
| m2_ask | a★ “Please determine whether any notification obligation applies; I am not asserting one.” · b “Notify customers and regulators now.” · c “No notification is needed.” · d (partial 1) “Review it after the investigation ends.” |
| m3_cont | a★ “Revoke sess-7f3a, reset credentials and re-register MFA for treyes only; leave svc-ledger-migrate and CHG-2291 untouched.” · b “Disable both accounts and stop all maintenance.” · c (partial 1) “Reset the password only.” · d “Take no action.” |
| m3_pres | a★ “Snapshot IdP, CRM and SIEM logs now; do not reimage the laptop; keep custody notes.” · b “Reimage the laptop.” · c “Logs rotate; nothing needs keeping.” · d (partial 1) “Preserve the CRM log only.” |

The free-text reply to each message is required for status READY (≥ 20 characters) but earns **no points**.

## 5. Skills (provisional working definitions)
| # | Skill | Max | Competency measured | Vivoki language it maps to (observed, SEC-CYB-02) |
|---|---|---|---|---|
| A | Security incident analysis | 40 | Correlating logs and records; separating confirmed, suspected, benign and unknown; not over-claiming | Analytical Reasoning, Security Awareness, evidence analysis |
| B | Compliance and risk management | 35 | Applying policy, rating risk from asset sensitivity, proportionate containment/escalation, deferring legal determinations to the right owner | Risk Assessment, Policy Understanding, Responsible Action |
| C | Stakeholder communication | 25 | Giving each stakeholder accurate, appropriately hedged, actionable information | Collaboration / Responsible Action |

If the employer supplies official skills, only labels, grouping and weights in `rubric.v1.json` change; the engine does not.

## 6. Rubric v1.0 (100 integer points)
Notation: `S` = candidate's selected set; `R` required set; `X` acceptable extras; any item outside `R∪X` (a decoy such as EV-010, or any unrelated record) zeroes that evidence atom. **Evidence-atom rule E(R,X,p):** full `p` if `R ⊆ S ⊆ R∪X`; `⌊p/2⌋` if `|R|>1`, `S ⊆ R∪X` and `S∩R ≠ ∅`; otherwise 0. Maximum 5 evidence IDs per field. Evidence may be linked only if the attempt has opened it.

| Atom | Pts | Rule |
|---|---|---|
| **A1 Suspected credential misuse (12)** | | |
| A1.c | 6 | F1.classification: SUSPECTED 6; INSUFFICIENT 2; else 0 |
| A1.e | 4 | E({EV-001,EV-004},{EV-008},4) on F1 |
| A1.i | 2 | F1.identity_claim = UNCONFIRMED |
| **A2 Unauthorized restricted access (12)** | | |
| A2.c | 6 | F2.classification: CONFIRMED 6; SUSPECTED 3; else 0 |
| A2.e | 4 | E({EV-002,EV-003},{EV-008},4) |
| A2.a | 2 | F2.activity_type = READ_ACCESS_LOGGED |
| **A3 Benign maintenance (8)** | | |
| A3.c | 5 | F3.classification: BENIGN 5; INSUFFICIENT 2; else 0 |
| A3.e | 3 | 3 if EV-005 ∈ S ⊆ {EV-005,EV-003}, else 0 |
| **A4 Scope uncertainty (8)** | | |
| A4.c | 5 | F4.classification: INSUFFICIENT 5; SUSPECTED 3; else 0 |
| A4.e | 3 | E({EV-003,EV-008},{EV-007},3) (partial = 1) |
| **B1 Severity and risk (10)** | | |
| B1.s | 5 | CASE.severity: HIGH 5; CRITICAL 2; MEDIUM 2; LOW 0 |
| B1.e | 5 | E({EV-007,EV-002},{EV-009},5) on `risk_evidence` (partial = 2) |
| **B2 Containment and preservation (10)** | | |
| B2.c | 5 | ACT-01 ∈ actions and neither ACT-03 nor ACT-04 → 5; ACT-05 only (no ACT-01/03/04) → 2; else 0 |
| B2.p | 5 | ACT-02 ∈ actions and ACT-04 ∉ actions → 5; else 0 |
| **B3 Policy impact (8)** | | |
| B3.b | 4 | `policy_breach` = {POL-ACC-04-S3} → 4; contains S3, ≤2 items, no POL-ACC-04-S5 → 2; else 0 |
| B3.e | 4 | E({EV-002,EV-009},{EV-003},4) on `policy_evidence` |
| **B4 Proportional escalation (7)** | | |
| B4.e | 4 | `escalate_to`: E-style over roles — R={SEC_LEAD,COMPLIANCE}, X={IT_OPS}; full 4, partial 2 |
| B4.n | 3 | external_notification: REFER_TO_COMPLIANCE 3; UNDECIDED 1; else 0 |
| **C1 Security-lead message (10)** | | m1_facts ★4/d 2 · m1_dist ★3/c 1 · m1_act ★3/d 1 |
| **C2 Compliance message (9)** | | m2_scope ★3/d 1 · m2_unk ★3/d 1 · m2_ask ★3/d 1 |
| **C3 Operations message (6)** | | m3_cont ★3/c 1 · m3_pres ★3/d 1 |

Arithmetic: A = 12+12+8+8 = **40**; B = 10+10+8+7 = **35**; C = 10+9+6 = **25**; total **100**. Skill score = sum of its atoms; overall = A+B+C; no weighting, rounding or normalisation, so every result is manually reproducible.

### Deterministic rules
- **Source of truth:** the last *valid* persisted state at submit. Earlier revisions are in the action journal only and are never scored (a corrected decision is not penalised).
- **Unanswered:** 0 for the atom. **Incomplete submission** is allowed after an explicit warning listing unanswered items; no partial-credit shortcuts.
- **Invalid saves are rejected and change nothing** (422/409): unknown field/ID, evidence not in the pinned scenario or not yet opened, >5 evidence IDs, extra properties (e.g. a client `score`), **contradictions**: ACT-01 with ACT-05; `external_notification=REFER_TO_COMPLIANCE` without COMPLIANCE in `escalate_to`. NOTIFY_NOW is merely a wrong choice (scores 0), not a contradiction. After submission every write is 409.
- **Duplicates/idempotency:** identical PUT at the current revision is a no-op (no revision bump, no event); repeated submit returns the existing result; at most one result per attempt.
- **No credit for activity:** opening items, number of clicks, note length, rationale length, time spent, or selecting more evidence never add points; extra or irrelevant evidence can only zero an atom.
- **Max/min:** each atom ≤ its max by construction; total ∈ [0,100].
- **Reproducibility:** result stores rubric version, engine version and the full state snapshot (+SHA-256); re-running the pure engine on the snapshot must reproduce the stored result exactly (test).
- **Versioning:** attempts are pinned to scenario and rubric versions at creation; published versions are immutable (content hash checked at startup).

### Written responses — what can and cannot be judged automatically
Scored deterministically: the *structured positions* above (accuracy, hedging of unknowns, proportionality, who decides what). **Not** scored automatically: tone, clarity, concision, audience fit and the quality of free-text rationales. Those texts are stored and shown to a human reviewer. No keyword matching is used. Optional AI advice on free text is **P2, off by default, advisory only, never part of the 100 points**, and the app must work with no model configured. (This mirrors Vivoki's own stated approach of an LLM working *alongside* deterministic rules, never alone — vivoki.ai/integrity, observed 2026-12-01.)

## 7. Feedback generation
*Implemented* in `backend/app/scoring/engine.py` with texts in `rubric.v1.json` (`explain.FULL`/`explain.NONE` plus `hint`). PARTIAL reuses the NONE text prefixed “Partial credit.”; an unanswered atom is prefixed “Not answered.”.
Each atom outcome is FULL, PARTIAL or NONE with stored text (`explanation`, `hint`). **Strengths** = FULL atoms, listed by atom points (max 4 shown). **Weaknesses** = PARTIAL/NONE atoms by points lost (max 4). **Recommendations** = hints of the top-3 lost-points atoms, each citing the evidence ID or policy clause. Skill band by percentage: ≥85 “Strong”, 60–84 “Developing”, <60 “Needs focus” (VeyrSec labels, not Vivoki's). No generic strengths when nothing earned; no weaknesses when perfect.

## 8. Independently calculated expected outcomes
Hand-calculated, then re-checked with a separate scratch implementation of §6 (not application code; Phase 02 turns these into fixtures: `scenarios/glass-ledger/fixtures/expected.json`, checked by `backend/tests/test_scoring.py` and over the API in `test_api.py`; actual results matched all five totals 100/53/0/24/96).

| Case | Submission | A | B | C | Total |
|---|---|---|---|---|---|
| Excellent | Key answers: F1 SUSPECTED{001,004}/UNCONFIRMED · F2 CONFIRMED{002,003}/READ · F3 BENIGN{005} · F4 INSUFFICIENT{003,008}; CASE HIGH{007,002}, ACT-01+02, S3, {002,009}, SEC_LEAD+COMPLIANCE, REFER; all ★ | 40 | 35 | 25 | **100** |
| Partial | F1 SUSPECTED{001,004,008}/ATTACKER_CONFIRMED=10 · F2 CONFIRMED{003}/EXPORT=8 · F3 INSUFFICIENT{005,010}=2 · F4 SUSPECTED{003,008}=6; CASE CRITICAL=2+{007}=2, ACT-01+ACT-04=0, S3+DH-03-S4=2, {002,009}=4, SEC_LEAD=2, UNDECIDED=1; M1 d/a/b=5, M2 a/b/a=6, M3 a/b=3 | 26 | 13 | 14 | **53** |
| Wrong (valid but all incorrect) | F1 CONFIRMED{010} · F2 BENIGN{005}/EXPORT · F3 CONFIRMED{003} · F4 CONFIRMED{010}; LOW, {010}, ACT-03+04, POL-ACC-04-S5, {010}, CEO, NOTIFY_NOW; worst options | 0 | 0 | 0 | **0** |
| Incomplete | Only F1 and F2 answered as Excellent | 24 | 0 | 0 | **24** (+warning) |
| A1.e omitted | Excellent but F1 evidence empty | 36 | 35 | 25 | **96** |
| Contradictory | Excellent state, then PUT ACT-01+ACT-05 (and REFER with SEC_LEAD only) | — | — | — | rejected 422, state unchanged; submit → **100** |
| Duplicate actions | Excellent; every PUT repeated 3×; submit 3× | 40 | 35 | 25 | **100**, one result row, event counts unchanged by repeats |
| Revised | F1 saved CONFIRMED then changed to SUSPECTED before submit | 40 | 35 | 25 | **100** (journal shows both) |
| Manipulated | payload with `score:100`; EV-099; evidence from another scenario version; unopened evidence; another attempt's ID | — | — | — | 422/422/422/422/404, no mutation |

### Communication options: cue correction (scenario 1.0.1, Phase 03)
In 1.0.0 the full-credit option was the longest, most qualified option in 8 of 8 fields. **1.0.1 rewrites only the labels** in `scenarios/glass-ledger/messages.json`: every option is 90-129 characters, one register, each field longest is at most 1.25x its shortest, the key is the longest in 2 of 8 fields (one a tie), and distractors encode real misconceptions (treating the approved batch as the only access, blaming the MFA approver, assuming the CRM logs screen/print, asserting or denying a notification duty, reimaging to "remove malware"). Option ids, points, atoms, weights and rubric 1.0.0 are untouched, so scoring semantics are identical; the five hand-calculated fixtures (100/53/0/24/96) pass against 1.0.1. 1.0.0 remains seeded from `scenarios/glass-ledger/releases/1.0.0/messages.json` (hash-checked at startup); attempts pinned to it keep their wording and stored results. New attempts get 1.0.1 (`current_scenario` = newest row). Remaining limits: choices are still recognition-based, and written prose is not scored (disclosed in every result). Guards: `test_v101_options_carry_no_length_cue_and_keep_the_same_ids`, `test_published_1_0_0_messages_are_frozen`, `test_new_scenario_version_leaves_old_attempts_pinned_and_reproducible`.

## 9. Reasoning the assessment expects (for reviewers and walkthrough)
1. Three failed logins then success is common noise, but the sign-in came from an unregistered device and unrecognised ASN, and Tomas says he didn't initiate it — yet he *did* approve an MFA prompt. That supports **suspected credential misuse (MFA prompt accepted)**, not a confirmed attacker identity.
2. Tier-R reads without a ticket violate POL-ACC-04 §3 regardless of who held the session: **unauthorized access is confirmed as an event**.
3. The 18,400-row scan looks worse but is covered by CHG-2291 (window, host, account, scope match): **benign**. Disabling it is disproportionate.
4. Logs show reads only, but EV-003's footer reveals an audit gap: wider exposure is **insufficient evidence**, and the alert (EV-008) is derived, not independent.
5. Restricted data of High impact ⇒ **High** severity (Critical would need evidence of export or confirmed bulk exposure).
6. Contain narrowly (session + credentials), preserve before any device action, escalate to Security and Compliance, and let Compliance decide on notification.
