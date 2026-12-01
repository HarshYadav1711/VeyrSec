# SESSION_HANDOFF.md

**Date:** 2026-12-02 · **Phase 05:** **PARTIAL**. Hosting changed by employer authorization (AWS dropped; "you can deploy the project on vercel or render") to **Render free web service + Neon free PostgreSQL**. Engineering is done and verified locally; the public deployment awaits the owner's dashboard steps and a Git push.

**Repo:** `main` at `a9091f8` (earlier Phase 04/05 work, committed by the owner). The PostgreSQL and Render changes below are **uncommitted**. Suggested commit: `feat: add PostgreSQL support and Render single-container deployment`.

**Verified:** pytest SQLite 100 (+6 PostgreSQL-only skipped); pytest on PostgreSQL 17 106; fixtures 100/53/0/24/96 on both; typecheck, lint, build clean; Chrome Playwright 15; Firefox+WebKit 26 (earlier in Phase 05); Docker Compose stack; Nginx TLS rehearsal; Render image run at 0.1 CPU / 512 MB on PostgreSQL behind TLS with 11 browser tests passing; clean stop (0) and crash exit (non-zero). Details: WALKTHROUGH 14-15, Architecture 9.
**Not verified:** Neon itself, Render itself, live URL, Render's client-IP header behaviour (docs silent; must be tested live), live screenshots, restart persistence on Render, real 200% zoom, screen reader, Safari.

**Owner actions (no secrets in chat or Git):** (1) commit and push (repo stays private); install the Render GitHub app for this repo only. (2) Neon: project `veyrsec`, PG 17, AWS US East 1, copy the DIRECT (non-pooled) connection string. (3) Render: New > Blueprint > repo > paste the string into `VEYRSEC_DATABASE_URL` > Apply (free, Virginia). (4) Send the `https://...onrender.com` URL; the live verification list in WALKTHROUGH 15 then runs, and if `cf-connecting-ip` does not resist spoofing, `client_ip` (one function) is adapted before finishing. Alternatively connect a browser extension to the signed-in browser.
**Other open:** employer PDF still in commit `d9a9c2f` on `origin/main` (repo private; purge undecided); RESEARCH Q1 (skills) and Q6 (parent/child wording).
**Accepted limitations:** recognition-based choices; prose stored but unscored; skills provisional; `style-src 'unsafe-inline'`; per-process rate limiter; free-tier cold starts (about 1 min).
