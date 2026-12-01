# Architecture.md — VeyrSec technical baseline

**Status:** Phase 01 decisions, 2026-12-01; implemented and verified in Phase 02 (text marked *Implemented* describes the code as built).

## 1. Decision record
| # | Decision | Why | Alternatives / trade-offs |
|---|---|---|---|
| D1 | Next.js (App Router) + strict TypeScript | Required. Server components for shell/briefing; small client components for interactive workspaces | Vite SPA violates requirement |
| D2 | FastAPI + Pydantic v2 | Required backend; typed contracts, auto OpenAPI | Next route handlers for logic would split business rules across two runtimes |
| D3 | SQLAlchemy 2.x ORM + Alembic | Required ORM; reproducible schema | Raw SQL: less portable; Alembic adds a tool but gives auditable migrations |
| D4 | **SQLite (WAL) by default**; PostgreSQL only if AWS host already provides it or workers >1 on separate hosts | Single-host, low write rate (one candidate ≈ dozens of small writes), no DB port to expose, file-volume backup is trivial, atomic submit via `BEGIN IMMEDIATE` + `UNIQUE(results.attempt_id)`. SQLAlchemy keeps Postgres a URL change | Postgres: better concurrent writers, row locks, but extra container/credentials/ports/backup and attack surface for no measurable need. *Changes at scale:* many concurrent candidates, multiple app hosts, reporting queries → Postgres | **Phase 05 change (employer authorized Render/Vercel instead of AWS, 2026-12-02):** Render's free disk is ephemeral, so the deployed database is Neon PostgreSQL; SQLite remains the local default. See section 9.
| D5 | Modular monolith, one backend process (uvicorn, 1–2 workers) | Smallest thing that meets all requirements; easy walkthrough | Microservices/queues add ops with no benefit |
| D6 | Deterministic pure scoring engine; rubric as versioned data | Reproducible, manually checkable, explainable; matches Vivoki's “rules, not AI alone” | LLM scoring: opaque, costly, non-reproducible |
| D7 | Native `fetch` + one `AttemptProvider` (useReducer) | One shared state object per attempt; no state library needed | Redux/Zustand/React Query: extra deps for ~10 endpoints |
| D8 | Same-origin `/api` (Next rewrite in dev, Nginx in prod) | No CORS, simpler cookies/CSRF | Cross-origin API needs CORS + credentialed cookies |
| D9 | Ownership by random capability cookie | No accounts needed; no PII | Full auth: unjustified; trade-off: cookie lost = attempt not resumable (disclosed) |
| D10 | Tailwind 4 + CSS variables, Geist (OFL), Lucide (ISC), system serif for headings | Tokens-first, tiny, licensed | Component libraries: weight, template look |
| D11 | npm + `package-lock.json`; backend `requirements.txt` with exact pins (+ `requirements-dev.txt`) | One mechanism each, works on any host | uv/poetry: nicer but one more tool on AWS |

**Locked versions (installed in Phase 02, 2026-12-01):** Node 24.22 LTS · Next 16.4.6 · React/ReactDOM 19.3.1 · TypeScript 6.0.3 (7.0.2 rejected: typescript-eslint peer `<6.1`) · **ESLint 9.39.5** (10.16 rejected: `eslint-config-next` pulls eslint-plugin-import/jsx-a11y/react whose peers stop at ESLint 9, so npm needed a forced override) · eslint-config-next 16.4.6 · @types/node 24.19.4 · Python 3.13.3 · FastAPI 0.165.0 (Starlette 1.10.0) · Pydantic 2.14.4 · pydantic-settings 2.16.3 · SQLAlchemy 2.1.9 with Alembic 1.20.1 (compatible: migration up/down/up and model-vs-migration diff tested) · Uvicorn 0.55.0 · pytest 9.2.0 · httpx 0.29.0. Locks: `frontend/package-lock.json`; `backend/requirements.txt` (direct pins) + `backend/requirements.lock` (full runtime tree from a clean venv). **Phase 03 added (exact pins, stable, peer-clean, `npm ci` reproducible, no overrides):** tailwindcss and @tailwindcss/postcss 4.3.5 (MIT), geist 1.9.2 (SIL OFL), lucide-react 1.85.0 (ISC); dev: @playwright/test 1.65.1 (Apache-2.0), @axe-core/playwright 4.14.1 (MPL-2.0). No prerelease packages, paid services, analytics or external scripts.

## 2. Structure
```
frontend/  app/(briefing, attempt/[id]/{vault,triage,inbox,review,summary})  features/{vault,triage,inbox,review,summary}  components/ui  lib/{api,attempt-state}  styles/tokens.css
backend/   app/{main.py, api/, core/(config,security), db/(session,models), schemas/, services/(attempts,submit), scoring/(engine,feedback), scenarios/(loader)}  migrations/  tests/
scenarios/glass-ledger/  scenario.json  evidence/  messages.json  rubric.v1.json (server-only key)  fixtures/expected.json
deployment/  docker-compose.yml  nginx.conf  .env.example   (only when Phase 02/05 need it)
docs/
```
Rules: business rules only in `backend/app/services` and `scoring`; React components render and send decisions, never compute points; shared UI primitives only when used ≥2 times.

## 3. Data model (12 tables listed; the original heading said 11)
*Implemented:* all twelve tables below exist (`backend/app/db/models.py`, migration `0001`). One addition: `scenario_versions.meta` (JSON: title and briefing), because the approved columns had nowhere to hold the briefing the API serves. SQLite triggers (migration 0001, SQLite only) make `decisions`, `responses`, `notes`, `action_events`, `evidence_links` and `attempts` reject writes once the attempt is SUBMITTED, and `results` reject any update or delete; a CHECK ties `attempts.status` to `submitted_at`; `candidate_label` exists but is never written (Q5).
| Table | Columns (PK first) and constraints |
|---|---|
| `scenario_versions` | id, key, version, content_hash, created_at · UNIQUE(key,version); immutable (hash verified on boot) |
| `rubric_versions` | id, scenario_version_id FK, version, definition JSON (server-only), content_hash, provisional bool · UNIQUE(scenario_version_id,version) |
| `evidence_items` | id, scenario_version_id FK, code (EV-001), type, title, source, occurred_at, format, content, sort_order · UNIQUE(scenario_version_id,code) |
| `findings` | id, scenario_version_id FK, code (F1–F4, CASE), title, prompt, field_schema JSON (choices only), sort_order · UNIQUE(sv,code) |
| `stakeholder_messages` | id, scenario_version_id FK, code (M1–M3), sender, role, subject, body, sent_at, options JSON (labels only, no points), sort_order · UNIQUE(sv,code) |
| `attempts` | id (UUID), scenario_version_id FK, rubric_version_id FK, owner_token_hash, candidate_label NULL (≤40), status CHECK IN (IN_PROGRESS,SUBMITTED), created_at, updated_at, submitted_at NULL |
| `decisions` | id, attempt_id FK, finding_code, payload JSON (validated per finding), revision int, updated_at · UNIQUE(attempt_id,finding_code) |
| `evidence_links` | id, decision_id FK ON DELETE CASCADE, field_name, evidence_item_id FK · UNIQUE(decision_id,field_name,evidence_item_id) · same-scenario check in service + test |
| `responses` | id, attempt_id FK, message_code, choices JSON, draft_text, status CHECK IN (DRAFT,READY), revision, updated_at · UNIQUE(attempt_id,message_code) |
| `notes` | id, attempt_id FK, evidence_item_id FK, text ≤2000, revision, updated_at · UNIQUE(attempt_id,evidence_item_id) |
| `action_events` | id, attempt_id FK, seq int, type, ref_code NULL, detail JSON, created_at · UNIQUE(attempt_id,seq); events: ATTEMPT_STARTED, EVIDENCE_OPENED (first open only), DECISION_SAVED, RESPONSE_SAVED, NOTE_SAVED, REVIEW_VIEWED, SUBMITTED |
| `results` | id, attempt_id UNIQUE FK, rubric_version_id FK, engine_version, total, skill_scores JSON, criteria JSON, feedback JSON, state_snapshot JSON, snapshot_sha256, finalized_at |

Indexes: those implied by the UNIQUEs plus `attempts(owner_token_hash)` and `action_events(attempt_id,seq)`; nothing speculative. Source of truth for scenario content: files under `scenarios/`, seeded into the DB at startup (hash-checked); the DB copy is what the API serves. Decision payload as JSON is a deliberate trade-off: one validated schema per finding in Pydantic instead of ~30 columns; evidence references are relational because integrity matters there. Events are a journal for review/audit and are **not scored**.

## 4. API (all under `/api`, JSON, same-origin)
| Purpose | Endpoint |
|---|---|
| Scenario card | `GET /scenarios/glass-ledger` (title, evidence list *metadata*, skills, no keys) |
| Start | `POST /attempts` → 201 + sets cookie; resume: `GET /attempts/current` (cookie) |
| State | `GET /attempts/{id}` (status, all saved decisions/responses/notes, revisions, completeness) |
| Evidence | `GET /attempts/{id}/evidence` · `GET /attempts/{id}/evidence/{code}` (records EVIDENCE_OPENED) |
| Notes | `PUT /attempts/{id}/notes/{code}` body `{text, base_revision}` |
| Triage | `PUT /attempts/{id}/decisions/{finding_code}` body `{payload, base_revision}` |
| Inbox | `GET /attempts/{id}/messages` · `PUT /attempts/{id}/responses/{message_code}` |
| Review | `GET /attempts/{id}/review` (completeness list) |
| Submit | `POST /attempts/{id}/submit` `{confirm_incomplete: bool}` |
| Result | `GET /attempts/{id}/result` (404 until submitted) |
| Health | `GET /health` (process) · `GET /health/ready` (DB ping + seed hash) |
*Implemented deltas:* `POST /attempts` returns 201, or 200 with the existing attempt when the cookie already owns an IN_PROGRESS one (no orphaned attempts); the cookie is `Path=/api`. `GET /attempts/current`: 401 `NO_SESSION` without a cookie, 404 otherwise. Mutating routes can also return 403 `BAD_ORIGIN`, 415, 413 `PAYLOAD_TOO_LARGE`, 429 `RATE_LIMITED`, 503 `DATABASE_BUSY`. Evidence GET and review GET write one journal event on first use. Error codes: `STALE_REVISION` (carries `current`), `ATTEMPT_SUBMITTED`, `INCOMPLETE_CONFIRMATION_REQUIRED` (carries `missing`), `CONTRADICTORY_DECISION`, `UNKNOWN_EVIDENCE`, `EVIDENCE_NOT_OPENED`, `UNKNOWN_FINDING`, `UNKNOWN_MESSAGE`, `INVALID_CHOICE`, `RESPONSE_NOT_READY`, `RESULT_NOT_READY`, `VALIDATION_ERROR`. Health paths are `/api/health` and `/api/health/ready`; OpenAPI at `/api/docs`.
Errors: `{"error":{"code","message","fields?"}}`; 401/404 for missing/other-owner attempts (404 to avoid existence leaks), 409 `STALE_REVISION` (returns current record) or `ATTEMPT_SUBMITTED`, 422 validation, 413/429 limits. Schemas: `extra="forbid"`, string length caps, enum fields, ≤5 evidence IDs. Candidate serializers are separate models that cannot include rubric data.

## 5. Lifecycle, concurrency, scoring
`IN_PROGRESS → SUBMITTED`. **Save:** verify cookie→attempt, status, validate payload and evidence (exists in pinned scenario, opened by this attempt, contradictions rule), compare `base_revision` to row revision; identical content = 200 no-op; else update row, bump revision, append event, one transaction. **Submit:** `BEGIN IMMEDIATE`; if result exists return it; load state; compute completeness (incomplete needs `confirm_incomplete`); run engine; insert result with snapshot+hash; set SUBMITTED; commit. Failure rolls everything back.
*Implemented transaction strategy:* two SQLAlchemy engines on one SQLite file (`backend/app/db/session.py`): reads use deferred `BEGIN` (WAL, never blocked); every mutating request uses `BEGIN IMMEDIATE` through `Database.write()`, which commits only when the route function returns and rolls back on any exception. `busy_timeout` is 5 s; a timeout becomes 503. Updates are also guarded (`UPDATE … WHERE revision = :base`, `rowcount == 1`). A save whose content equals the stored record returns 200 with no revision bump even if `base_revision` is stale, so a retry after a lost response is safe. Submit inserts the result and the SUBMITTED event, then flips the status with `WHERE status='IN_PROGRESS'`; `UNIQUE(results.attempt_id)` and the triggers are the backstops. Mutation check: with `BEGIN IMMEDIATE` replaced by `BEGIN`, 4 of the 7 concurrency tests fail. **Scoring engine:** `score(rubric_definition, state) -> Result`, no I/O, integer arithmetic, unit-tested against ASSESSMENT.md §8; replay test re-scores `state_snapshot` and must equal stored values. Feedback strings live in the rubric file keyed by atom+tier.

## 6. Security (proportionate)
| Threat | Control |
|---|---|
| Unauthorized attempt access / IDOR | 256-bit random token in HttpOnly, SameSite=Lax cookie (Secure when HTTPS), only its hash stored; every route checks owner; others get 404 |
| Score manipulation | server-only scoring; `extra=forbid`; no points in any request/response before submit |
| Cross-attempt/foreign evidence | IDs resolved within the attempt's pinned scenario version; opened-evidence rule |
| Injection | SQLAlchemy parameterised queries only; no string-built SQL |
| XSS / unsafe content | React escaping; evidence and notes rendered as text/`<pre>`/table cells; no `dangerouslySetInnerHTML`; strict CSP header (self-only, no inline script) via Nginx/Next headers |
| CSRF | SameSite=Lax cookie + `Origin`/`Sec-Fetch-Site` check on every mutating route (`csrf_guard` in `api/routes.py`; own host or `VEYRSEC_ALLOWED_ORIGINS`) + `application/json` only. Requests with neither header (non-browser clients) are allowed: a cross-site page cannot produce them |
| Duplicate/race | revision check, unique constraints, `BEGIN IMMEDIATE` submit |
| Abuse | body limit 64 KB incl. chunked (`BodyLimit` in `main.py`); per-process attempts-per-IP/hour (`AttemptRateLimiter`; shortcut: not shared across workers, so run one worker or add Nginx `limit_req`) |
| Secrets | `.env` only on host; `.env.example` committed; no secrets in bundle/logs |
| PII | none required; optional `candidate_label` only if Q5 says so; evidence is synthetic |
| Transport | HTTP-only IP deployment cannot set `Secure`; options are a domain + Let's Encrypt or an IP-address certificate (availability **unverified**); otherwise disclose, since the data is synthetic and cookies carry no personal data |
**Demonstration limit:** the rubric and key live in a public repo; production hiring use would need private rubric storage, per-candidate randomised variants and monitoring. Not implemented and not claimed.

## 7. Reliability
Autosave: debounce ≈800 ms; UI shows *Saved* only after a 2xx; failure keeps local edits, shows *Not saved — Retry*, and blocks submit until clean; 409 shows the server version with “keep mine / use server” choice. Reload resumes from `GET /attempts/current`. *Implemented:* a strict CSP is **not** set yet (Next needs nonces for its inline bootstrap); only `nosniff`, `X-Frame-Options`, `Referrer-Policy` and API `Cache-Control: no-store` are. CSP and structured JSON logging are Phase 04/05 items. Backend restart: SQLite file on a volume; migrations run at start; seed is idempotent. Health endpoints for Docker `healthcheck`; `restart: unless-stopped`; structured JSON logs without payload bodies.

## 8. Testing
*Implemented:* `backend/tests` (pytest, file-backed SQLite, independent connections and clients): scoring vs fixtures and an independent reference scorer, seed/schema/migrations, API lifecycle and security, concurrency/rollback, real-uvicorn crash-restart. Playwright and axe remain Phase 03/04. Original scope:
Unit: engine vs §8 fixtures, evidence-set function, validation rules. Integration (real SQLite file): migration up/down, ownership isolation, invalid/foreign/unopened evidence, stale revision, no-op PUT, duplicate and concurrent submit (threads), rollback on engine failure, restart persistence, replay reproducibility, no key leakage (grep API JSON and built JS for rubric markers). Browser (Playwright): excellent run =100, partial=53, resume after reload, offline save failure, 375 and 1440 layouts, keyboard-only run; axe. No coverage-percent target.

## 9. Deployment (Phase 05)
**Target (employer-authorized change, 2026-12-02): Render free web service + Neon free PostgreSQL.** The original AWS target (13.220.125.42) never had confirmed access and is kept only as a documented alternative. Cost $0. Render's free filesystem is ephemeral (SQLite would be lost on every restart or spin-down) and Render's free Postgres expires after 30 days, so Neon holds the data (1 GB, compute scales to zero after 5 minutes).
*Hosting shape:* one container (`deployment/render/Dockerfile`, `render.yaml`): `supervise.py` runs FastAPI on `127.0.0.1:8000` (private) and Next.js on `$PORT`; Next proxies `/api` (same-origin browser traffic). A process exit stops the other and exits non-zero (Render restarts); SIGTERM exits 0. Measured at the free limits (0.1 CPU, 512 MB) with PostgreSQL: healthy after about 45 s including migration, about 120 MB idle. Health check `/api/health` does not query the database, so platform health checks never wake Neon. One backend worker. HSTS is sent by Next (`proxy.ts`) in production; CSP unchanged.
*Trusted proxy:* Render's edge sets client-address headers; the API trusts one configured header (`VEYRSEC_CLIENT_IP_HEADER`: `cf-connecting-ip` on Render, `x-real-ip` behind our Nginx) and never uvicorn's forwarded headers. Render's own documentation does not state this guarantee (re-read 2026-12-02), so it was tested live (WALKTHROUGH section 16): Render's ingress is Cloudflare, which rejects a client-supplied `CF-Connecting-IP` outright (error 1000, never reaches the app), and rotating `X-Forwarded-For`/`X-Real-IP`/`True-Client-IP` never moved the bucket (429 at exactly request 241 of a 240/min limit). Not provable from one egress address: that the header reaches the app as the per-client address rather than being absent (then all clients would share the TCP-peer bucket: an availability limit, not a bypass).

*Live deployment (verified 2026-12-02):* https://veyrsec.onrender.com; `/api/health/ready` reports the database and seed hash; data survived a free-tier idle period (consistent with an external database, not proof of it: direct inspection of Neon and a controlled manual redeploy are the conclusive checks, still owner actions; see WALKTHROUGH 17.12).
*PostgreSQL compatibility (SQLAlchemy + psycopg 3, `postgres://` URLs normalised, TLS from the URL):* (1) SQLite serialised writers with `BEGIN IMMEDIATE`; PostgreSQL has no global write lock, so write sessions lock the attempt row (`SELECT ... FOR UPDATE` in `owned_attempt`) and every save, evidence open, review view and submit for one attempt serializes in READ COMMITTED, with the existing guarded `UPDATE ... WHERE revision` as a second check. (2) The SQLite immutability triggers have PL/pgSQL twins in migration 0001 (same messages `attempt_submitted`, `result_immutable`; 8 triggers). (3) Session settings `TIME ZONE UTC` and `lock_timeout` (= `sqlite_busy_timeout_ms`); a lock timeout maps to 503 `DATABASE_BUSY`. (4) Pool of 5 (+2) per engine, `pool_pre_ping`, recycle 240 s, 30 s connect timeout for a waking Neon compute. (5) A session advisory lock serializes migrate+seed during overlapping deploys. (6) Use Neon's **direct** connection string: a transaction pooler would break row and advisory locks. Unchanged: schema, API, scoring, rubric 1.0.0, scenarios 1.0.0/1.0.1.
*Verified on PostgreSQL 17 (local container, real connections, independent transactions):* the whole backend suite (106 tests) including concurrent saves (exactly one wins), no lost updates, concurrent submits (one identical result), save-versus-submit race, rollback on failure, immutability by API and by database trigger, plus `tests/test_postgres.py` (row-lock waiting, lock timeout to 503, recovery after all connections were killed, restart persistence, migration downgrade/upgrade round trip). Not yet run against Neon itself.
*Alternative (Docker host + Nginx, e.g. AWS):* `deployment/docker-compose.yml` keeps SQLite on a named volume; `deployment/nginx/veyrsec.conf.example` adds TLS, HSTS and header overwriting. Rehearsed locally in Phase 05 (WALKTHROUGH section 14); backup is a copy of `/data/veyrsec.db`.

## 10. Explicitly avoided
Microservices, Kubernetes, Redis, RAG/vector DB, multi-agent, paid AI, websockets, SIEM features, admin dashboard, analytics, subscriptions, big UI kits, state libraries.

## 11. Candidate walkthrough answers
*Why Next+FastAPI:* required; logic in one typed backend. *Why SQLAlchemy/SQLite:* required ORM; fewest moving parts for a single-host app, portable by URL. *Monolith:* one deployable, one transaction scope. *Deterministic scoring:* reproducible, auditable, matches Vivoki's stance. *Not all-AI:* cost, non-determinism, explainability. *What fails:* browser offline (retry, preserved edits), concurrent tabs (409), crash mid-submit (transaction rollback), host reboot (volume + restart policy). *At scale:* Postgres, private rubric service, queue for AI/human review, cohort reporting.

## 12. Frontend as built (Phase 03)
Routes: `/` briefing (server component fetches the scenario card; client `StartPanel` resumes or starts); `/attempt/[id]/{vault,triage,inbox,review,summary}` share one layout that mounts a single client `AttemptProvider`, so navigation never reloads state. State: `lib/attempt-state.ts` (`AttemptStore` + `useSyncExternalStore`; **deviation from D7's useReducer**, because async saves must drop stale replies; still no library). Every decision/response/note is a slot: clean, dirty, saving, saved, error, conflict, invalid or incomplete. One request per slot in flight; debounce 800 ms for text and 250 ms for choices; "Saved" only after a 2xx; an edit made during a request stays dirty and resends with the new revision; 409 STALE_REVISION offers use-server or keep-mine; 409 ATTEMPT_SUBMITTED flips to read-only; network/5xx keeps edits with Retry (and retries on the browser `online` event); `beforeunload` warns on unsaved work. Submit flushes first, refuses while anything is unconfirmed, and lists unfinished local-only decisions (the API accepts a decision only once every single-choice field is set); those are not submitted unless completed or discarded. Backend state stays authoritative: completeness from `GET /attempts/{id}` and `/review`, scores only from `/result`. The cookie is HttpOnly and never read by JS; the browser calls only same-origin `/api` (Next rewrite; `API_INTERNAL_URL` is read **at build time**). Deploy note: a rewrite forwards the upstream Host header, so the API CSRF check needs `VEYRSEC_ALLOWED_ORIGINS` to list the public origin (Nginx preserving Host avoids this in Phase 05).
