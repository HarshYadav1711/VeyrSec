# VeyrSec

Investigate. Evaluate. Respond.

An interactive Cybersecurity & Compliance skills assessment sandbox, proposed for Vivoki. A candidate investigates a fictional incident (“Operation Glass Ledger”) using an Evidence Vault, a Triage Workspace and a Stakeholder Inbox, reviews the work, submits once, and receives a deterministic, rule-based score across three skills with per-criterion feedback. All scenario data is synthetic; nothing is sent externally. VeyrSec is a candidate-built proposal, not an official Vivoki product.

**Deployment status:** the employer authorized Render or Vercel instead of the AWS instance, so the target is **Render (free web service) + Neon (free PostgreSQL)**. It is **live and verified at https://veyrsec.onrender.com** (2026-12-02): 13 browser tests pass against it (100, 53 and 24 outcomes included), HTTPS/cookie/CSP/HSTS/CSRF checks pass, and data survived a free-tier idle period (consistent with, but not proof of, Neon; see the owner checks in WALKTHROUGH 17.12; details: docs/WALKTHROUGH.md section 16). The first visit after 15 idle minutes takes roughly 30 s to wake (measured 28 s); see [Deploy](#deploy-render--neon-free-tier).

## Candidate workflow
Briefing → Evidence Vault (open items, take notes, tag findings) → Triage (structured findings and response actions) → Inbox (stakeholder replies) → Review (what is unanswered) → Submit once → Results (score, feedback, rubric version). Work autosaves; a reload resumes the attempt; a submitted result is immutable.

## Stack
Next.js 16 (React 19, TypeScript 6, Tailwind 4) · FastAPI · SQLAlchemy 2 + Alembic · SQLite for local development (WAL) and PostgreSQL (psycopg 3) for the deployment · one backend worker · Playwright and pytest · Docker. Exact versions: `frontend/package-lock.json`, `backend/requirements.lock`.

## Run locally
Requires Python 3.13 and Node 24 LTS.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```
Startup applies Alembic migrations and seeds the published scenario versions (idempotent: a restart changes nothing). The SQLite file defaults to `backend/data/veyrsec.db`; override with `VEYRSEC_DATABASE_URL`. Development API docs: http://127.0.0.1:8000/api/docs (disabled in production).

```powershell
cd frontend
npm ci
npm run dev
```
Open http://localhost:3000. `/api/*` is proxied to `API_INTERNAL_URL` (default `http://127.0.0.1:8000`).

### Or with Docker
```powershell
cd deployment
docker compose -p veyrsec up -d --build
```
Open http://localhost:3000 (the API container publishes no port). Data lives in the named volume `veyrsec_veyrsec-data`. Stop with `docker compose -p veyrsec down` (add `-v` only to delete the data).

## Tests
```powershell
cd backend; .\.venv\Scripts\python -m pytest -p no:warnings
cd frontend; npm run typecheck; npm run lint; npm run build
cd frontend; $env:PW_CHANNEL='chrome'; npx playwright test      # uses installed Chrome; run after the build
# PostgreSQL: docker run -d --name veyr-pg -e POSTGRES_PASSWORD=pgtest -e POSTGRES_DB=veyr -p 127.0.0.1:55432:5432 postgres:17-alpine
cd backend; $env:VEYRSEC_TEST_PG_URL='postgresql://postgres:pgtest@127.0.0.1:55432/veyr'; .\.venv\Scripts\python -m pytest -p no:warnings   # the shared suite plus tests/test_postgres.py on PostgreSQL
cd frontend; npx playwright install firefox webkit   # then run the three specs above with a Firefox/WebKit project added to a copy of playwright.config.ts
```
Scoring is checked against independent fixtures (`scenarios/glass-ledger/fixtures/expected.json`): 100 / 53 / 0 / 24 / 96.

## Deploy (Render + Neon, free tier)
**Why:** Render's free filesystem is ephemeral, so SQLite cannot hold assessment data there. Neon's free PostgreSQL is persistent (1 GB per project, compute scales to zero after 5 minutes idle; checked 2026-12-02 at [neon.com/faqs/free-plan-limits-and-quotas](https://neon.com/faqs/free-plan-limits-and-quotas)). Render's own free Postgres expires 30 days after creation, so it is not used. A paid Render service with a persistent disk would keep SQLite but is not free ([render.com/docs/free](https://render.com/docs/free)). Cost: **$0**.

**Architecture:** one Render web service, one container ([deployment/render/Dockerfile](deployment/render/Dockerfile)): `supervise.py` starts FastAPI on `127.0.0.1:8000` (private) and Next.js on Render's `$PORT`; Next proxies `/api` to FastAPI, so the browser stays same-origin. Either process dying stops the container so Render restarts it; SIGTERM stops both cleanly. Blueprint: [render.yaml](render.yaml).

**Manual steps (dashboards; no secrets go through chat or Git):**
1. Commit and push the repository (it is currently public; see docs/SUBMISSION.md before changing that). In Render, install the GitHub app for this repository only.
2. Neon: new project `veyrsec`, PostgreSQL 17, region AWS US East 1 (N. Virginia). Copy the **direct** connection string (turn "Connection pooling" off): the app uses row locks and an advisory lock that a transaction pooler breaks.
3. Render: New > Blueprint > this repository > paste the Neon string into `VEYRSEC_DATABASE_URL` > Apply. Free plan, region Virginia.
4. First start runs the Alembic migration and seeds both scenario versions (idempotent). Health check: `/api/health` (no database access, so it does not wake Neon).

**Free-tier limits:** the service spins down after 15 minutes without traffic and takes about a minute to wake; Neon also wakes on the first query (a few seconds). 512 MB RAM and 0.1 CPU: measured idle about 120 MB and 45 s to healthy at those limits. Render may restart it at any time. Nothing pings the service to prevent this.

**Environment (see render.yaml):** `VEYRSEC_ENVIRONMENT=production`, `VEYRSEC_COOKIE_SECURE=true`, `VEYRSEC_ALLOWED_ORIGINS` (defaults to Render's `RENDER_EXTERNAL_URL`, an https origin), `VEYRSEC_CLIENT_IP_HEADER=cf-connecting-ip`, `VEYRSEC_DATABASE_URL` (secret). Production refuses to start without Secure cookies and https origins.

### Alternative: any Docker host with Nginx (for example the AWS instance)
Not deployed (no access was ever confirmed). Compose files in `deployment/` keep SQLite on a named volume; add `deployment/nginx/veyrsec.conf.example` as a new file in the host Nginx (it sends HSTS and overwrites `X-Real-IP`; set `VEYRSEC_CLIENT_IP_HEADER=x-real-ip`). Back up first by copying `/data/veyrsec.db`; rollback is the previous image plus that file.

## Architecture in brief
Browser → TLS edge (Render, or Nginx) → Next.js (UI and same-origin `/api` proxy, nonce CSP) → FastAPI (validated assessment state, scoring) → SQLite locally, PostgreSQL (Neon) when deployed. FastAPI owns scoring; the client never sends points. Twelve tables, one result per attempt, optimistic revisions per answer slot, atomic submit. Full detail: [Architecture.md](docs/Architecture.md).

Important decisions: one worker (the rate limiter is per process); SQLite locally and PostgreSQL deployed, with the same guarantees rebuilt per engine (`BEGIN IMMEDIATE` vs a `FOR UPDATE` row lock on the attempt, triggers on both); anonymous ownership token in an HttpOnly cookie instead of accounts (no personal data); deterministic rubric instead of AI scoring (explainable, reproducible); nonce-based CSP; production configuration gate.

## Known limitations
- The three skill definitions are **provisional** until the employer confirms them. Rubric 1.0.0.
- Choices are recognition-based, and written prose (inbox replies, notes) is **stored but not automatically scored**; this is disclosed in every result.
- An in-process rate limiter assumes a single worker. Free hosting cold-starts after 15 idle minutes.
- `style-src` keeps `'unsafe-inline'` (React inline styles).
- WebKit was tested through Playwright, which is not Safari. No screen-reader walkthrough and no real touch devices. Automated axe checks only.
- No live deployment yet.

## Documents
- Authority: [rules.md](docs/rules.md) · [PRD.md](docs/PRD.md) · [Architecture.md](docs/Architecture.md) (**database schema**, API, transactions, deployment) · [Design.md](docs/Design.md) · [phases.md](docs/phases.md)
- [ASSESSMENT.md](docs/ASSESSMENT.md): **scoring logic**, skills, rubric weights, partial credit, versioning, examples · [WALKTHROUGH.md](docs/WALKTHROUGH.md) implementation tour and verification log · [RESEARCH.md](docs/RESEARCH.md) · [SESSION_HANDOFF.md](docs/SESSION_HANDOFF.md)
- Presentation: [presentation/Vivoki-Introduction.pptx](presentation/Vivoki-Introduction.pptx) (editable, with speaker notes) and [PDF copy](presentation/Vivoki-Introduction.pdf)
- Explaining the project: [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md) (section 17), [docs/INTERVIEW_PREP.md](docs/INTERVIEW_PREP.md), [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).
- Scenario data: `scenarios/glass-ledger/`. Submission summary: [docs/SUBMISSION.md](docs/SUBMISSION.md). Agent entrypoints: CLAUDE.md, AGENTS.md.
- The employer PDF in `docs/` is employer material and is git-ignored; it still exists in earlier remote history. The repository is currently **public** (verified 2026-12-02), so the PDF is retrievable from that commit; the owner must decide between making the repo private and rewriting history (options in docs/SUBMISSION.md). History was not rewritten.
