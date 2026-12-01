# SUBMISSION.md — summary for the employer (draft; not sent)

**Project:** VeyrSec, an interactive Cybersecurity & Compliance skills assessment sandbox (scenario “Operation Glass Ledger”), proposed for Vivoki. A candidate-built proposal, not an official Vivoki product.

| Deliverable | Status | Where |
|---|---|---|
| GitHub repository | Exists, private (`origin`); owner decides sharing | `git remote -v`; give the employer read access or an archive |
| Functional interactive sandbox | Complete; runs locally and in Docker | README “Run locally” |
| Hosted deployment | Employer authorized Render or Vercel instead of AWS. Render (free) + Neon (free PostgreSQL) prepared and rehearsed; **public deployment pending** dashboard steps and a push; no URL yet | README “Deploy”; `render.yaml`; `deployment/render/` |
| README (architecture, setup) | Complete | README.md |
| Database schema documentation | Complete (12 tables) | docs/Architecture.md section 3 |
| Scoring logic documentation | Complete | docs/ASSESSMENT.md |
| Professional Vivoki presentation | Complete, 11 slides, speaker notes | presentation/Vivoki-Introduction.pptx and .pdf |

**Deployed URL:** none yet. Fill in after the Render deployment and live smoke test. Free tier: the first visit after 15 idle minutes takes about a minute to wake.

**To try it now:** `cd deployment; docker compose -p veyrsec up -d --build`, open http://localhost:3000, press “Start assessment”. Expected scores for the fixture answers are 100 (excellent) and 53 (partial).

**Disclosures:** the three skill definitions are provisional; written prose is stored but not automatically scored; all data is synthetic; the Vivoki and IWIL Ignite parent/child relationship is candidate-provided, not publicly verified. The employer PDF is git-ignored but still present in an earlier remote commit.
