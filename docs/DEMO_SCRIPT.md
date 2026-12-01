# DEMO_SCRIPT.md — five-minute Loom, and the extended live code-walkthrough route

Timings are speaking-plus-clicking estimates; rehearse once with a stopwatch and cut, do not speed up. Say it in your own words; the lines below are prompts.

## Before recording (10 minutes, not on camera)
1. **Wake the service:** open https://veyrsec.onrender.com about 2 minutes before (cold start measured 28 s, up to about a minute) and check the briefing loads.
2. **Prepare a finished 100-point attempt in a separate browser profile or private window** (the attempt belongs to the browser's cookie, so a second window keeps the live demo attempt separate). Open the 8 evidence items you will cite (EV-001, 002, 003, 004, 005, 007, 008, 009), then enter the key answers below, review, submit, and leave the tab on **Summary** (expected **100**).
3. In the main window use a fresh attempt (clear site data first). Keep DevTools closed until the Network moment.
4. Have these files open in the editor, in this order: `frontend/lib/attempt-state.ts`, `backend/app/services/attempts.py`, `backend/app/scoring/engine.py`, `deployment/render/supervise.py`.

**Key answers for the 100 run (labels as shown in the app):** F1 Suspected · "Who operated the session is unconfirmed" · evidence EV-001, EV-004. F2 Confirmed · "Read access (logged)" · EV-002, EV-003. F3 Benign · EV-005. F4 Insufficient evidence · EV-003, EV-008. Case: severity High · risk evidence EV-007, EV-002 · actions "Revoke sess-7f3a and reset treyes credentials" + "Snapshot and preserve IdP, CRM and SIEM logs" · policy POL-ACC-04 §3 · policy evidence EV-002, EV-009 · escalate to Security Lead + Compliance Officer · "Refer the decision to Compliance". Inbox (pick by meaning, the order is shuffled): M1 facts "…read Tier-R records with no case ticket… who was operating it is not established"; distinction "Confirmed: restricted reads with no ticket. Suspected: credential misuse via the MFA push. Unknown: any export"; ask "Revoke sess-7f3a and reset credentials now; declaring an incident and involving Compliance is your call". M2 scope "…read 41 (17+14+10)… affected individuals not yet identified"; unknowns "No export event is logged, but screen display and print are not captured; who operated the session is unconfirmed"; ask "Determine with Legal whether any notification duty applies; I am not stating one exists or none does". M3 "Revoke sess-7f3a, reset treyes credentials and MFA; svc-ledger-migrate and CHG-2291 need no action"; preserve "Snapshot IdP, CRM and SIEM logs now, leave the laptop as it is, keep custody notes". Write a reply of 20+ characters in each message and press "Mark reply ready". (Source of truth: `scenarios/glass-ledger/fixtures/expected.json` and `docs/ASSESSMENT.md` section 8.)

## Part 1 — five-minute demonstration
| Time | Screen | Say | Do |
|---|---|---|---|
| 0:00-0:30 | **Briefing** `/` | "VeyrSec is an interactive cybersecurity and compliance assessment sandbox I built as a proposal for Vivoki. The candidate plays an analyst in a fictional incident, Operation Glass Ledger. Everything here is synthetic and marked SIMULATED, and the three skills are provisional working definitions, not Vivoki's." | Point at SIMULATED, the skills list and the evidence list; click **Start assessment**. |
| 0:30-1:20 | **Evidence Vault** | "Evidence is stored server-side. Opening an item is recorded, and only opened items can be cited later." | Open **EV-003** (CRM log; point at the real table), then **EV-002** (policy). Type a one-line note on EV-002; wait for the **Saved** indicator. Mention the debounce: "one request after I pause, not per keystroke." |
| 1:20-2:10 | **Triage → F1** | "Fields come from the API, so the form and server validation cannot disagree. Evidence I have not opened is disabled." | Pick **Suspected** and "unconfirmed". Show EV-006 greyed out in the picker; cite EV-001 and EV-004. Say: "Classification, evidence and identity are separate scored atoms." |
| 2:10-2:40 | **Persistence** | "Each save is a transaction on the server, in PostgreSQL on Neon when deployed. Reload and it is all still here." | Press reload on the Triage page; show F1 and the note restored. (Optional: DevTools Network, show the single PUT and its `revision`.) |
| 2:40-3:10 | **Inbox** | "Stakeholder replies are chosen positions plus a written reply. The choices are scored; the prose is stored but deliberately not auto-scored, and the result says so." | Open message 1, pick the three positions, type a reply, **Mark reply ready**. |
| 3:10-3:30 | **Review** | "Review lists what is unanswered. Submission is final, and I can submit incomplete answers only after confirming." | Show the unanswered list (do not submit this attempt). |
| 3:30-4:15 | **Summary (the prepared 100 attempt)** | "Scoring is deterministic: a pure function of the stored answers and a versioned rubric. 100 means every atom was full credit. The same answers always give the same number. Partial credit exists: a half-right evidence set gets half, and extra wrong evidence gets nothing. The reference example for partial answers is 53." | Switch to the prepared window. Show total, three skill bands, scroll to "Criterion detail" and read one atom explanation, show the disclosures (provisional, prose unscored). |
| 4:15-5:00 | **Code and deployment** | "Server authoritative, one transaction per save, revision checks so two tabs can't overwrite each other. Deployed as one Render container with Neon PostgreSQL; the free tier sleeps, so the first visit can take up to a minute." | Show `attempt-state.ts` (the `flush` / `newer` stale-reply lines), `attempts.py:save_decision` (revision compare) and `engine.py:_points`; one second on `supervise.py` and `render.yaml`. End on the live URL. |

If you run long, drop the Review beat and the optional Network view. If a step fails live, say so and carry on; do not edit it out and pretend.

## Part 2 — extended technical walkthrough route (live source-code explanation, ~35-45 min)
Use `docs/WALKTHROUGH.md` 17.x as your notes. For each stop: purpose → open the file → one failure scenario → one test.
1. **Orientation (3 min)** `README.md` architecture line; layers: `routes.py` → `services/attempts.py` → `scoring/engine.py` → `db/`. Say what is frozen and what is a known limitation (WALKTHROUGH 17.1, 17.12).
2. **Scenario and rubric data (4 min)** `scenarios/glass-ledger/rubric.v1.json` (an atom), `scenario.json`, `loader.py:seed/_verify`. Failure: edit a published file → startup refuses. Test: `test_published_version_is_immutable`.
3. **Schema (5 min)** `db/models.py` and `migrations/versions/0001_initial_schema.py`: twelve tables, UNIQUE/CHECK constraints, the index on `owner_token_hash`, triggers. **Live trigger demo (copy a DB first):** on a local SQLite file containing a submitted attempt, an `UPDATE attempts SET status='IN_PROGRESS'` raises `attempt_submitted` and `UPDATE results SET total=100` raises `result_immutable`.
4. **Transactions (5 min)** `db/session.py`: `BEGIN IMMEDIATE` event hook, `Database.write()`, Postgres `FOR UPDATE` in `owned_attempt`, advisory lock. Draw the two-writer timeline. Tests: `test_concurrency.py`, `test_postgres.py`.
5. **One request end to end (6 min)** `routes.py:put_decision` → `csrf_guard` → `owned_attempt` → `services/attempts.py:save_decision` → `payloads.py`. Demonstrate in the app with two tabs on one attempt: change F1 in tab A, then in tab B without reloading; B shows the conflict prompt; choose "Keep mine".
6. **Frontend store (6 min)** `frontend/lib/attempt-state.ts`: `edit`, `flush` (the `sent`/`newer` logic), `onSaveError`, `flushAll`/`submit`, `flushOnExit`. Demo: DevTools offline → type → "Not saved… Retry" → back online. Say plainly that a closed tab can lose the last 800 ms.
7. **Scoring (6 min)** `engine.py:_points` (three rule types), `submit` in `attempts.py`, `tests/reference_scorer.py`, `fixtures/expected.json`. Compute the 53 on the whiteboard (WALKTHROUGH 17.5). Run `cd backend; .\.venv\Scripts\python -m pytest tests/test_scoring.py -q`.
8. **Security (4 min)** `core/security.py`, cookie flags in `routes._set_cookie`, `csrf_guard`, `frontend/proxy.ts` (nonce CSP), `core/config.py` production gate. Distinguish guarantees from limits (WALKTHROUGH 17.6); volunteer the two write-on-GET routes and the public rubric.
9. **Deployment (4 min)** `deployment/render/Dockerfile`, `supervise.py`, `render.yaml`, env vars; why Render replaced AWS; cold start; what is and is not proven about Neon (17.12).
10. **Close (2 min)** limitations and what you would change for a real hiring platform (INTERVIEW_PREP Q42).

Useful local commands (PowerShell, from the repo root):

```powershell
cd backend; .\.venv\Scripts\python -m pytest -q -p no:warnings
```

```powershell
cd backend; .\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

```powershell
cd frontend; npm run dev
```
