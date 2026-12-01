# SUBMISSION.md — summary and draft message for the employer (draft; not sent)

**Project:** VeyrSec, an interactive Cybersecurity & Compliance skills assessment sandbox (scenario “Operation Glass Ledger”), proposed for Vivoki. A candidate-built proposal, not an official Vivoki product.

| Deliverable | Status | Where |
|---|---|---|
| GitHub repository | Complete. **Currently PUBLIC** (checked 2026-12-02; earlier docs wrongly said private). Owner decision pending, see “Repository confidentiality” | https://github.com/HarshYadav1711/VeyrSec |
| Functional interactive sandbox | Complete; runs locally, in Docker and hosted | README “Run locally” |
| Hosted deployment | Employer authorized Render or Vercel instead of AWS. **Live: https://veyrsec.onrender.com** (Render free + Neon free PostgreSQL), verified 2026-12-02 (WALKTHROUGH 16). Neon use is *consistent with* the idle-survival test; conclusive owner checks in WALKTHROUGH 17.12 | README “Deploy”; `render.yaml`; `deployment/render/` |
| README (architecture, setup) | Complete | README.md |
| Database schema documentation | Complete (12 tables) | docs/Architecture.md section 3; WALKTHROUGH 17.4 |
| Scoring logic documentation | Complete | docs/ASSESSMENT.md; WALKTHROUGH 17.5 |
| Professional Vivoki presentation | Complete, 11 slides, speaker notes | presentation/Vivoki-Introduction.pptx and .pdf |
| Technical walkthrough, interview prep, demo script | Complete (Phase 06) | docs/WALKTHROUGH.md, docs/INTERVIEW_PREP.md, docs/DEMO_SCRIPT.md |

## Draft message (do not send automatically; fill the bracketed parts)
> Subject: VeyrSec: Cybersecurity & Compliance assessment sandbox: submission
>
> Hi [name],
>
> Here is my submission for the Interactive Skills Assessment Sandbox.
>
> **Live application:** https://veyrsec.onrender.com (deployed on Render's free tier as you suggested, with a Neon PostgreSQL database). Please note the free tier sleeps after about 15 minutes idle, so the first visit can take 30 to 60 seconds to wake; later visits are fast.
> **Source code:** https://github.com/HarshYadav1711/VeyrSec [access: public / “I have invited [employer GitHub username] as a collaborator”, whichever is true when you send]
> **Vivoki presentation:** `presentation/Vivoki-Introduction.pptx` and `.pdf` in the repository (11 slides with speaker notes).
> **Documentation:** README (setup and architecture), `docs/Architecture.md` (database schema), `docs/ASSESSMENT.md` (scoring logic), `docs/WALKTHROUGH.md` (technical walkthrough).
>
> **What it is:** a candidate plays a cybersecurity and compliance analyst through one synthetic incident, “Operation Glass Ledger”: an Evidence Vault, a Triage workspace, a Stakeholder Inbox and a Review/Submit step. Progress is saved on the server and survives reloads; submission produces a deterministic, explained score from versioned scoring rules.
> **Honest notes:** the three skill definitions and their weights are my provisional working definitions, not confirmed by Vivoki. Written replies are stored but deliberately not scored automatically; the scored communication part uses chosen positions. All data is synthetic. The assessment is recognition-based and covers one scenario. I verified the live deployment from one network; I have not tested Safari or a screen reader.
> **To try it:** open the URL, press “Start assessment”. To run locally: `cd deployment; docker compose -p veyrsec up -d --build`, then open http://localhost:3000 (README has the non-Docker steps).
>
> Happy to walk through the code live.
>
> [name]

## Facts to keep consistent
- Expected fixture scores: 100 (excellent), 53 (partial), 24 (incomplete), 96 (one evidence omitted), 0 (valid but wrong). Live: 100 / 53 / 24 reproduced by 13 browser tests (2026-12-02).
- Cold start: 28 s measured, “up to about a minute” promised. Nothing pings the service.
- Do not claim: Vivoki's confirmed skills, the IWIL Ignite parent/child relationship (candidate-provided), customers or statistics, Safari/screen-reader/200%-zoom verification, per-client rate-limit isolation from several networks, or that survival after idle “proves” Neon.

## Repository confidentiality (owner decision required; nothing was changed)
- The GitHub repo is **public**. The employer assignment PDF (git-ignored now) was committed in `d9a9c2f` and is still retrievable unauthenticated from that commit (HTTP 200 verified 2026-12-02). Our docs also name the employer's AWS IP in `docs/PRD.md`, `docs/Architecture.md` and WALKTHROUGH. The repo also exposes the rubric and expected scores (inherent to a public demo).
- Options, least to most invasive: (1) make the repo private before sending, which stops public access immediately but does not erase copies already fetched or the commit from the repo's own history: `gh repo edit HarshYadav1711/VeyrSec --visibility private --accept-visibility-change-consequences`, then add the employer as a collaborator; Render's GitHub app must keep access. (2) Also remove the PDF from history (`git filter-repo --path "docs/Cybersecurity & Compliance — Interactive Skills Assessment Sandbox.pdf" --invert-paths`, force-push, ask GitHub Support to purge cached views); this rewrites commit ids and breaks clones and the Render link and was **not** done. (3) Ask the employer whether the PDF and a public repo are acceptable. Recommended: (1) and (3) before sending.
- Render deploys from the repository, so making it private needs the Render GitHub app to retain access; check after the change that a redeploy still works.
