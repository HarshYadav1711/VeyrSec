# Architecture.md — VeyrSec technical baseline

**Status:** Phase 01 decisions, 2026-12-01. Versions are *candidates verified against registries on 2026-12-01* (RESEARCH.md §5) and become facts only when Phase 02 installs and locks them.

## 1. Decision record
| # | Decision | Why | Alternatives / trade-offs |
|---|---|---|---|
| D1 | Next.js (App Router) + strict TypeScript | Required. Server components for shell/briefing; small client components for interactive workspaces | Vite SPA violates requirement |
| D2 | FastAPI + Pydantic v2 | Required backend; typed contracts, auto OpenAPI | Next route handlers for logic would split business rules across two runtimes |
| D3 | SQLAlchemy 2.x ORM + Alembic | Required ORM; reproducible schema | Raw SQL: less portable; Alembic adds a tool but gives auditable migrations |
| D4 | **SQLite (WAL) by default**; PostgreSQL only if AWS host already provides it or workers >1 on separate hosts | Single-host, low write rate (one candidate ≈ dozens of small writes), no DB port to expose, file-volume backup is trivial, atomic submit via `BEGIN IMMEDIATE` + `UNIQUE(results.attempt_id)`. SQLAlchemy keeps Postgres a URL change | Postgres: better concurrent writers, row locks, but extra container/credentials/ports/backup and attack surface for no measurable need. *Changes at scale:* many concurrent candidates, multiple app hosts, reporting queries → Postgres |
| D5 | Modular monolith, one backend process (uvicorn, 1–2 workers) | Smallest thing that meets all requirements; easy walkthrough | Microservices/queues add ops with no benefit |
| D6 | Deterministic pure scoring engine; rubric as versioned data | Reproducible, manually checkable, explainable; matches Vivoki's “rules, not AI alone” | LLM scoring: opaque, costly, non-reproducible |
| D7 | Native `fetch` + one `AttemptProvider` (useReducer) | One shared state object per attempt; no state library needed | Redux/Zustand/React Query: extra deps for ~10 endpoints |
| D8 | Same-origin `/api` (Next rewrite in dev, Nginx in prod) | No CORS, simpler cookies/CSRF | Cross-origin API needs CORS + credentialed cookies |
| D9 | Ownership by random capability cookie | No accounts needed; no PII | Full auth: unjustified; trade-off: cookie lost = attempt not resumable (disclosed) |
| D10 | Tailwind 4 + CSS variables, Geist (OFL), Lucide (ISC), system serif for headings | Tokens-first, tiny, licensed | Component libraries: weight, template look |
| D11 | npm + `package-lock.json`; backend `requirements.txt` with exact pins (+ `requirements-dev.txt`) | One mechanism each, works on any host | uv/poetry: nicer but one more tool on AWS |

**Candidate versions (verify at install):** Node 24 LTS · Next 16.4.x · React 19.3.x · **TypeScript 6.0.x** (7.0.2 is newest but typescript-eslint peer is `<6.1`) · Tailwind 4.3.x · geist 1.9.x · lucide-react 1.85.x · Playwright 1.65.x · ESLint (10.x if eslint-config-next supports it, else 9.x) · Python 3.13 · FastAPI 0.165 · Pydantic 2.14 · SQLAlchemy 2.1.x (fall back to 2.0.x if Alembic/driver friction) · Alembic 1.20 · Uvicorn 0.55 · pytest 9.2 · httpx 0.29. No prerelease/RC/beta; no paid services; no analytics or external scripts.

## 2. Structure
```
frontend/  app/(briefing, attempt/[id]/{vault,triage,inbox,review,summary})  features/{vault,triage,inbox,review,summary}  components/ui  lib/{api,attempt-state}  styles/tokens.css
backend/   app/{main.py, api/, core/(config,security), db/(session,models), schemas/, services/(attempts,submit), scoring/(engine,feedback), scenarios/(loader)}  migrations/  tests/
scenarios/glass-ledger/  scenario.json  evidence/  messages.json  rubric.v1.json (server-only key)  fixtures/expected.json
deployment/  docker-compose.yml  nginx.conf  .env.example   (only when Phase 02/05 need it)
docs/
```
Rules: business rules only in `backend/app/services` and `scoring`; React components render and send decisions, never compute points; shared UI primitives only when used ≥2 times.

## 3. Data model (11 tables)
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
Errors: `{"error":{"code","message","fields?"}}`; 401/404 for missing/other-owner attempts (404 to avoid existence leaks), 409 `STALE_REVISION` (returns current record) or `ATTEMPT_SUBMITTED`, 422 validation, 413/429 limits. Schemas: `extra="forbid"`, string length caps, enum fields, ≤5 evidence IDs. Candidate serializers are separate models that cannot include rubric data.

## 5. Lifecycle, concurrency, scoring
`IN_PROGRESS → SUBMITTED`. **Save:** verify cookie→attempt, status, validate payload and evidence (exists in pinned scenario, opened by this attempt, contradictions rule), compare `base_revision` to row revision; identical content = 200 no-op; else update row, bump revision, append event, one transaction. **Submit:** `BEGIN IMMEDIATE`; if result exists return it; load state; compute completeness (incomplete needs `confirm_incomplete`); run engine; insert result with snapshot+hash; set SUBMITTED; commit. Failure rolls everything back. **Scoring engine:** `score(rubric_definition, state) -> Result`, no I/O, integer arithmetic, unit-tested against ASSESSMENT.md §8; replay test re-scores `state_snapshot` and must equal stored values. Feedback strings live in the rubric file keyed by atom+tier.

## 6. Security (proportionate)
| Threat | Control |
|---|---|
| Unauthorized attempt access / IDOR | 256-bit random token in HttpOnly, SameSite=Lax cookie (Secure when HTTPS), only its hash stored; every route checks owner; others get 404 |
| Score manipulation | server-only scoring; `extra=forbid`; no points in any request/response before submit |
| Cross-attempt/foreign evidence | IDs resolved within the attempt's pinned scenario version; opened-evidence rule |
| Injection | SQLAlchemy parameterised queries only; no string-built SQL |
| XSS / unsafe content | React escaping; evidence and notes rendered as text/`<pre>`/table cells; no `dangerouslySetInnerHTML`; strict CSP header (self-only, no inline script) via Nginx/Next headers |
| CSRF | SameSite cookie + Origin/Host check on mutating routes + JSON content-type only |
| Duplicate/race | revision check, unique constraints, `BEGIN IMMEDIATE` submit |
| Abuse | body limit 64 KB; Nginx `limit_req`; cap of attempts per IP/hour (config) |
| Secrets | `.env` only on host; `.env.example` committed; no secrets in bundle/logs |
| PII | none required; optional `candidate_label` only if Q5 says so; evidence is synthetic |
| Transport | HTTP-only IP deployment cannot set `Secure`; options are a domain + Let's Encrypt or an IP-address certificate (availability **unverified**); otherwise disclose, since the data is synthetic and cookies carry no personal data |
**Demonstration limit:** the rubric and key live in a public repo; production hiring use would need private rubric storage, per-candidate randomised variants and monitoring. Not implemented and not claimed.

## 7. Reliability
Autosave: debounce ≈800 ms; UI shows *Saved* only after a 2xx; failure keeps local edits, shows *Not saved — Retry*, and blocks submit until clean; 409 shows the server version with “keep mine / use server” choice. Reload resumes from `GET /attempts/current`. Backend restart: SQLite file on a volume; migrations run at start; seed is idempotent. Health endpoints for Docker `healthcheck`; `restart: unless-stopped`; structured JSON logs without payload bodies.

## 8. Testing
Unit: engine vs §8 fixtures, evidence-set function, validation rules. Integration (real SQLite file): migration up/down, ownership isolation, invalid/foreign/unopened evidence, stale revision, no-op PUT, duplicate and concurrent submit (threads), rollback on engine failure, restart persistence, replay reproducibility, no key leakage (grep API JSON and built JS for rubric markers). Browser (Playwright): excellent run =100, partial=53, resume after reload, offline save failure, 375 and 1440 layouts, keyboard-only run; axe. No coverage-percent target.

## 9. Deployment (provisional — no access this phase)
Target IP 13.220.125.42 (PDF). **Needed from owner before Phase 05:** SSH/access method and authorization, OS/arch, CPU/RAM/disk, existing services and ports (80/443 free?), Docker availability, domain/TLS, outbound access, permission to install Docker/Nginx, who owns rollback. Plan: Docker Compose (`web`, `api`, `nginx`), SQLite volume, `.env` secrets, only 80/443 exposed, `restart: unless-stopped`, health checks, JSON logs with rotation, external browser smoke test, `sqlite3 .backup` before upgrades, rollback = previous image tags + backup restore. Fall back to systemd + venv + `next start` if Docker is not permitted. No scanning of the IP; nothing was contacted in Phase 01.

## 10. Explicitly avoided
Microservices, Kubernetes, Redis, RAG/vector DB, multi-agent, paid AI, websockets, SIEM features, admin dashboard, analytics, subscriptions, big UI kits, state libraries.

## 11. Candidate walkthrough answers
*Why Next+FastAPI:* required; logic in one typed backend. *Why SQLAlchemy/SQLite:* required ORM; fewest moving parts for a single-host app, portable by URL. *Monolith:* one deployable, one transaction scope. *Deterministic scoring:* reproducible, auditable, matches Vivoki's stance. *Not all-AI:* cost, non-determinism, explainability. *What fails:* browser offline (retry, preserved edits), concurrent tabs (409), crash mid-submit (transaction rollback), host reboot (volume + restart policy). *At scale:* Postgres, private rubric service, queue for AI/human review, cohort reporting.
