# VeyrSec

Investigate. Evaluate. Respond.

Interactive Cybersecurity & Compliance skills assessment sandbox proposed for Vivoki: a candidate investigates a fictional incident (“Operation Glass Ledger”) using an Evidence Vault, Triage Workspace and Stakeholder Inbox, then receives a deterministic, rule-based score across three skills. All scenario data is synthetic; nothing is sent externally.

**Status (Phase 02):** the backend is complete and tested (API lifecycle, scoring, persistence). The frontend is a foundation only (Next.js shell + same-origin `/api` proxy); the candidate UI is Phase 03. No live deployment yet.

## Run locally
Requires Python 3.13 and Node 24 LTS.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```
Startup applies Alembic migrations and seeds the scenario (idempotent). The SQLite file defaults to `backend/data/veyrsec.db`; override with `VEYRSEC_DATABASE_URL`. API docs: http://127.0.0.1:8000/api/docs.

```powershell
cd frontend
npm ci
npm run dev
```
Open http://localhost:3000. `/api/*` is proxied to `API_INTERNAL_URL` (default `http://127.0.0.1:8000`).

## Verify
```powershell
cd backend; .\.venv\Scripts\python -m pytest
cd frontend; npm run typecheck; npm run lint; npm run build
```
Docker baseline: `deployment/docker-compose.yml` (syntax validated; images not yet built or run).

Configuration (all optional, prefix `VEYRSEC_`): `DATABASE_URL`, `COOKIE_SECURE` (default: follows the request scheme), `ALLOWED_ORIGINS`, `ATTEMPTS_PER_IP_PER_HOUR`, `SQLITE_BUSY_TIMEOUT_MS`. See `deployment/.env.example`. SQLite is the tested database; PostgreSQL is untested.

## Documents
- [rules.md](docs/rules.md) governance · [PRD.md](docs/PRD.md) requirements · [Architecture.md](docs/Architecture.md) stack, schema, API, transactions, security · [Design.md](docs/Design.md) visual system · [phases.md](docs/phases.md) plan
- Supporting: [ASSESSMENT.md](docs/ASSESSMENT.md) scenario, evidence, rubric · [WALKTHROUGH.md](docs/WALKTHROUGH.md) implementation tour · [RESEARCH.md](docs/RESEARCH.md) · [SESSION_HANDOFF.md](docs/SESSION_HANDOFF.md)
- Scenario data: `scenarios/glass-ledger/` (including `fixtures/expected.json`). Agent entrypoints: CLAUDE.md, AGENTS.md. The employer PDF in `docs/` is employer material: confirm permission before publishing the repository.
