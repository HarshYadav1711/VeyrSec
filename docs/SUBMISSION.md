# SUBMISSION.md — summary for the employer (draft; not sent)

**Project:** VeyrSec, an interactive Cybersecurity & Compliance skills assessment sandbox (scenario “Operation Glass Ledger”), proposed for Vivoki. A candidate-built proposal, not an official Vivoki product.

| Deliverable | Status | Where |
|---|---|---|
| GitHub repository | Exists, private (`origin`); owner decides sharing | `git remote -v`; give the employer read access or an archive |
| Functional interactive sandbox | Complete; runs locally and in Docker | README “Run locally” |
| Hosted deployment | Employer authorized Render or Vercel instead of AWS. **Live: https://veyrsec.onrender.com** (Render free + Neon free PostgreSQL), verified 2026-12-02 (WALKTHROUGH section 16) | README “Deploy”; `render.yaml`; `deployment/render/` |
| README (architecture, setup) | Complete | README.md |
| Database schema documentation | Complete (12 tables) | docs/Architecture.md section 3 |
| Scoring logic documentation | Complete | docs/ASSESSMENT.md |
| Professional Vivoki presentation | Complete, 11 slides, speaker notes | presentation/Vivoki-Introduction.pptx and .pdf |

**Deployed URL:** https://veyrsec.onrender.com. Free tier: the first visit after 15 idle minutes wakes the service (measured 28 s; allow up to about a minute, Neon also wakes on first query). Live results: 100 / 53 / 24 outcomes reproduced; 13 browser tests passed against the URL.

**To try it now:** `cd deployment; docker compose -p veyrsec up -d --build`, open http://localhost:3000, press “Start assessment”. Expected scores for the fixture answers are 100 (excellent) and 53 (partial).

**Disclosures:** the three skill definitions are provisional; written prose is stored but not automatically scored; all data is synthetic; the Vivoki and IWIL Ignite parent/child relationship is candidate-provided, not publicly verified. The employer PDF is git-ignored but still present in an earlier remote commit.
