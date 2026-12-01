# WALKTHROUGH.md — how the backend (sections 1-8) and the frontend (sections 9-12) work, for explaining them

## 1. Shape
One FastAPI process (`backend/app/main.py:create_app`) owns all state and scoring. Layers: `api/routes.py` (parse, authorise, open one transaction) → `services/attempts.py` (all rules) → `scoring/engine.py` (pure) → `db/` (models, engines). Scenario content is files in `scenarios/glass-ledger/`, loaded into the DB at startup by `scenarios/loader.py:seed` and served from the DB.

## 2. Startup
`lifespan` → `Database(...)` → `run_migrations` (Alembic `0001`, inside one `BEGIN IMMEDIATE`) → `seed`. Seed hashes the scenario and rubric (`canonical_hash`, SHA-256 of sorted JSON); existing `(key, version)` with a different hash raises, so published versions are immutable. Second start inserts nothing (tested). `/api/health/ready` re-checks the hash.

## 3. Request flow (one save)
`PUT /api/attempts/{id}/decisions/F1` → `csrf_guard` (Origin / Sec-Fetch-Site / JSON type) → `BodyLimit` (64 KB, also chunked) → pydantic `DecisionIn` (`extra=forbid`, strict) → `db.write()` opens `BEGIN IMMEDIATE` → `owned_attempt` (cookie → SHA-256 → lookup; none = 401, not yours = 404) → `save_decision`: attempt open? finding exists in the **pinned** scenario? payload valid for that finding (`services/payloads.py` builds a pydantic model from the finding's own `field_schema`)? contradictions (`check_contradictions`)? every cited evidence code exists in the pinned scenario and was opened by this attempt? then compare `base_revision`; identical content → 200 no-op; stale → 409 with current; else guarded `UPDATE … WHERE revision=:base`, replace `evidence_links`, append `DECISION_SAVED` (keeps the payload, so earlier revisions are in the journal), commit. Any exception → rollback of all of it.

## 4. Submit
`services/attempts.py:submit` inside `BEGIN IMMEDIATE`: result exists → return it (idempotent); else build state, `completeness` (missing → 409 unless `confirm_incomplete`), `score(rubric, snapshot)`, insert `Result` (snapshot + SHA-256), event, then `UPDATE attempts … WHERE status='IN_PROGRESS'`. The write lock means a concurrent save waits and then sees SUBMITTED (409) or lands before the snapshot. Triggers in the migration make the database refuse later writes even if a bug skipped the service check.

## 5. Scoring
`rubric.v1.json` is data; the engine knows three rule types: `choice`, `set_match` (the evidence rule E(R,X,p)), `tiers` (first match wins). No clock, I/O or randomness, integers only. `validate_definition` rejects a rubric whose atoms do not sum to 40/35/25. Feedback strings live in the rubric. Replay: `score(rubric, stored_snapshot)` must equal the stored result (tested).

## 6. Security choices
Ownership = random 256-bit cookie (HttpOnly, SameSite=Lax, Path=/api, Secure follows HTTPS), only its hash stored, 404 for other people's attempts. Candidate responses are explicit pydantic allow-lists and contain no rubric data; option ids are opaque and shuffled per attempt; results are 404 until submit. `tests/test_api.py::test_no_answer_key_before_submission` scans every candidate JSON.

## 7. Alternatives and trade-offs
- SQLite + `BEGIN IMMEDIATE` vs Postgres row locks: one writer at a time is fine at this write rate and removes a service; scale-out would need Postgres (untested here).
- Two engines (deferred reads, immediate writes) vs one engine with immediate for everything: reads never queue behind writers.
- Rubric as data + tiny engine vs hard-coded Python: lets labels/weights change without engine edits; cost is a second reference implementation in tests (`tests/reference_scorer.py`) to catch rubric typos (3000 random states agree).
- Dynamic pydantic models from `field_schema` vs hand-written models: one source of truth, but less static typing.
- JSON decision payloads vs ~30 columns: simpler; evidence references stay relational (`evidence_links`).
- Stale-but-identical saves succeed: safe retries after lost responses; the cost is that “conflict” is judged on content, not just revision.
- In-memory rate limit: simple, per process; Nginx or a shared store would be needed for multi-worker.

## 8. Where to look
`backend/app/db/session.py` (transactions) · `services/attempts.py` (rules) · `scoring/engine.py` · `migrations/versions/0001_initial_schema.py` (schema + triggers) · `tests/test_concurrency.py` · `tests/test_persistence.py` (kill -9 and restart over real HTTP) · `scenarios/glass-ledger/fixtures/expected.json`.

## 9. Frontend shape and the candidate journey (Phase 03)
Next 16 App Router, Tailwind 4 tokens (`frontend/styles/tokens.css`), Geist, Lucide. **Journey:** `/` (`app/page.tsx`, server component; fetches `GET /api/scenarios/glass-ledger`; client `features/briefing/start-panel.tsx` calls `GET /attempts/current` to offer Resume / View results / Start, or `POST /attempts`) → `/attempt/[id]/vault` → triage → inbox → review → summary. `app/attempt/[id]/layout.tsx` renders `features/shell/attempt-shell.tsx` once for all five pages, which is why state survives navigation. The shell owns header (SIMULATED chip, global save state), rail/bottom tab bar with progress counts, offline and read-only banners, and the honest screens for unauthorized (401), missing (404) and unreachable backend.
Workspaces: `features/vault/vault-workspace.tsx` (list, filter, `?e=EV-003` deep link, keyboard arrows/j/k, `evidence-viewer.tsx` renders logs as a real table via `parseLog`, everything else as text; `notes-panel.tsx`), `features/triage/triage-workspace.tsx` (fields are generated from the API's `field_schema`, labels in `labels.ts`, so the UI cannot drift from the backend; evidence picker only enables opened items), `features/inbox/inbox-workspace.tsx` (structured positions + free-text reply + Mark ready), `features/review/review-workspace.tsx`, `features/summary/summary-workspace.tsx` (renders `/result` only; no score maths in the browser).

## 10. State and autosave: how one save works
`lib/attempt-state.ts`, class `AttemptStore`. Typing calls `store.edit(kind, code, value, isText)`: the slot becomes `dirty`, `version` increments, a debounce timer (800 ms text / 250 ms choices) is set. `flush(k)` builds the PUT body (`buildBody`: decisions need every single-choice field or the slot becomes `incomplete`, local only; a READY reply that would fail validation is sent as DRAFT), marks `saving`, sends with `base_revision`. On 2xx it stores the new revision and shows **Saved** only if no newer edit happened meanwhile; otherwise it stays `dirty` and flushes again with the fresh revision (this is the stale-response rule). Errors: network/5xx → `error` + Retry (edits kept; also retried on the `online` event); 409 `STALE_REVISION` → `conflict` with `Use server version` / `Keep mine` (`resolveConflict`); 409 `ATTEMPT_SUBMITTED` → read-only; 422 → `invalid` with the server message; 401/404 → session screen. After each save `refreshAttempt` re-reads completeness (sequence number drops stale replies). `flushAll()` + `submit()` guarantee nothing unconfirmed is submitted; double submit is blocked by `submitting` and by the server (second POST returns the stored result).
*Alternatives:* useReducer + effects (the original D7) makes in-flight bookkeeping and stale-reply checks awkward; React Query/SWR would add a dependency for ten endpoints; saving on every keystroke would flood the single-writer SQLite; optimistic "Saved" would lie on failure.

## 11. Design system, responsive and accessibility choices
Tokens → Tailwind utilities (`bg-ink`, `text-fg-muted`, `border-line`), primitives in `components/ui` (`button`, `chip`, `choice` radios/checkboxes on real inputs, native `<dialog>` for focus trap, `save-state` with `role=status`). Layout rule used everywhere: every grid column is `minmax(0,1fr)` so wide tables scroll inside their own labelled region instead of widening the page. Rail ≥1024, bottom tabs below; list/detail screens collapse to master/detail with a Back link (`?e=` / `?m=` / `?f=` in the URL, so refresh and deep links work). Status never depends on colour (chips have words and icons). Reduced motion zeroes durations globally in `globals.css`.

## 12. Verification map
Backend: `cd backend; .\.venv\Scripts\python -m pytest`. Browser: `cd frontend; npm run build; $env:PW_CHANNEL='chrome'; npx playwright test` (starts FastAPI on 8000 with a fresh SQLite file and `next start` on 3100; `PW_CHANNEL=chrome` reuses an installed Chrome, otherwise run `npx playwright install chromium`). `e2e/journey.spec.ts` = excellent end-to-end run; `e2e/scenarios.spec.ts` = partial/incomplete, isolation, failed autosave and retry, conflict, expired session/backend down, keyboard, reduced motion, four viewport widths with overflow and axe checks. Screenshots land in `frontend/shots/` (git-ignored).
