# VeyrSec

Investigate. Evaluate. Respond.

Interactive Cybersecurity & Compliance skills assessment sandbox proposed for Vivoki: a candidate investigates a fictional incident (“Operation Glass Ledger”) using an Evidence Vault, Triage Workspace and Stakeholder Inbox, then receives a deterministic, rule-based score across three skills.

**Current status:** Phase 01 (research, specification, design) complete as documentation. **No application code exists yet; there is no setup command or live URL.** Planned stack: Next.js + FastAPI + SQLAlchemy + SQLite, deployed to the employer's AWS host.

## Documents
- [rules.md](docs/rules.md) governance and optimization · [PRD.md](docs/PRD.md) requirements and traceability · [Architecture.md](docs/Architecture.md) stack, schema, API, security · [Design.md](docs/Design.md) visual system · [phases.md](docs/phases.md) six-phase plan
- Supporting: [RESEARCH.md](docs/RESEARCH.md) · [ASSESSMENT.md](docs/ASSESSMENT.md) (scenario, evidence, rubric) · [SESSION_HANDOFF.md](docs/SESSION_HANDOFF.md)
- Agent entrypoints: CLAUDE.md, AGENTS.md. The employer PDF is kept in `docs/`; confirm permission before publishing it.

All scenario data is synthetic. Setup, schema and scoring documentation will be finalized with the implementation (Phases 02–05).
