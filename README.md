# VeyrSec

Investigate. Evaluate. Respond.

An interactive Cybersecurity & Compliance skills assessment sandbox, proposed for Vivoki. A candidate investigates a fictional incident (“Operation Glass Ledger”) using an Evidence Vault, a Triage Workspace and a Stakeholder Inbox, reviews the work, submits once, and receives a deterministic, rule-based score across three skills with per-criterion feedback. All scenario data is synthetic; nothing is sent externally. VeyrSec is a candidate-built proposal, not an official Vivoki product.

**Deployment status:** not yet deployed. The AWS deployment is **BLOCKED on authorized access** (see [Deploy](#deploy-to-the-employer-aws-instance)). Verified deployment URL: _none yet_. The full stack has been built and exercised in Docker locally, including a production-mode rehearsal behind Nginx with TLS.

## Candidate workflow
Briefing → Evidence Vault (open items, take notes, tag findings) → Triage (structured findings and response actions) → Inbox (stakeholder replies) → Review (what is unanswered) → Submit once → Results (score, feedback, rubric version). Work autosaves; a reload resumes the attempt; a submitted result is immutable.

## Stack
Next.js 16 (React 19, TypeScript 6, Tailwind 4) · FastAPI · SQLAlchemy 2 + Alembic · SQLite (WAL, one worker) · Playwright and pytest · Docker Compose. Exact versions: `frontend/package-lock.json`, `backend/requirements.lock`.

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
cd frontend; npx playwright install firefox webkit   # then run the three specs above with a Firefox/WebKit project added to a copy of playwright.config.ts
```
Scoring is checked against independent fixtures (`scenarios/glass-ledger/fixtures/expected.json`): 100 / 53 / 0 / 24 / 96.

## Deploy to the employer AWS instance
Prerequisites (none confirmed yet, so nothing has been contacted): SSH user and key authorized for `13.220.125.42`; OS, CPU, RAM and disk; existing services and Nginx layout; ports 80/443 availability; permission to install or use Docker; a DNS name pointing at the instance and a valid certificate (for example certbot). Do not use a bare IP: production requires HTTPS and Secure cookies.

1. Back up first: `docker run --rm -v veyrsec_veyrsec-data:/data -v "$PWD":/b alpine cp /data/veyrsec.db /b/veyrsec-backup.db` (a copy while idle; for a hot copy use `sqlite3 /data/veyrsec.db ".backup ..."`). Rollback = redeploy the previous image tag and restore that file.
2. Copy `deployment/.env.example` to `deployment/.env` and set `VEYRSEC_ENVIRONMENT=production`, `VEYRSEC_COOKIE_SECURE=true`, `VEYRSEC_ALLOWED_ORIGINS=["https://<host>"]`, `VEYRSEC_CLIENT_IP_HEADER=x-real-ip`. No secrets are needed.
3. `cd deployment; docker compose -p veyrsec up -d --build`. The web container listens on `127.0.0.1:3000` only.
4. Add `deployment/nginx/veyrsec.conf.example` as a **new** file in the host Nginx (set host name and certificate paths), `nginx -t`, reload. It redirects HTTP, sends HSTS, and overwrites `X-Real-IP` and `X-Forwarded-For`. Do not edit existing server blocks.
5. Smoke test: `GET /api/health/ready` returns ready; a full assessment scores 100 for the fixture answers; `/api/docs` returns 404; the cookie is `Secure; HttpOnly`.

Production refuses to start unless Secure cookies are on and every allowed origin is `https://`.

## Architecture in brief
Browser → Nginx (TLS, overwrites client-address headers) → Next.js (UI and same-origin `/api` proxy, nonce CSP) → FastAPI (validated assessment state, scoring) → SQLite. FastAPI owns scoring; the client never sends points. Twelve tables, one result per attempt, optimistic revisions per answer slot, atomic submit. Full detail: [Architecture.md](docs/Architecture.md).

Important decisions: SQLite with one worker (simple, transactional, adequate for a sandbox; the rate limiter is per process); anonymous ownership token in an HttpOnly cookie instead of accounts (no personal data); deterministic rubric instead of AI scoring (explainable, reproducible); nonce-based CSP; production configuration gate.

## Known limitations
- The three skill definitions are **provisional** until the employer confirms them. Rubric 1.0.0.
- Choices are recognition-based, and written prose (inbox replies, notes) is **stored but not automatically scored**; this is disclosed in every result.
- SQLite and an in-process rate limiter assume a single worker. PostgreSQL is untested.
- `style-src` keeps `'unsafe-inline'` (React inline styles).
- WebKit was tested through Playwright, which is not Safari. No screen-reader walkthrough and no real touch devices. Automated axe checks only.
- No live deployment yet.

## Documents
- Authority: [rules.md](docs/rules.md) · [PRD.md](docs/PRD.md) · [Architecture.md](docs/Architecture.md) (**database schema**, API, transactions, deployment) · [Design.md](docs/Design.md) · [phases.md](docs/phases.md)
- [ASSESSMENT.md](docs/ASSESSMENT.md): **scoring logic**, skills, rubric weights, partial credit, versioning, examples · [WALKTHROUGH.md](docs/WALKTHROUGH.md) implementation tour and verification log · [RESEARCH.md](docs/RESEARCH.md) · [SESSION_HANDOFF.md](docs/SESSION_HANDOFF.md)
- Presentation: [presentation/Vivoki-Introduction.pptx](presentation/Vivoki-Introduction.pptx) (editable, with speaker notes) and [PDF copy](presentation/Vivoki-Introduction.pdf)
- Scenario data: `scenarios/glass-ledger/`. Submission summary: [docs/SUBMISSION.md](docs/SUBMISSION.md). Agent entrypoints: CLAUDE.md, AGENTS.md.
- The employer PDF in `docs/` is employer material and is git-ignored; it still exists in earlier remote history. Keep the repository private until the owner decides.
