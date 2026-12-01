# INTERVIEW_PREP.md — project-specific questions and accurate answers

Grounded in the code as of 2026-12-02; deeper detail in `docs/WALKTHROUGH.md` (sections cited as W17.x). Answers are written to be said in your own words. **They are not a script, and reading them is not the same as understanding the code.** Do not claim anything below as personal experience you do not have. The project was built with AI coding assistance (Claude Code); if asked, say so plainly and describe how the work was checked (Q36).

## A. Fundamentals
**Q1. What is VeyrSec in two sentences?**
A browser sandbox where a candidate plays a cybersecurity and compliance analyst through one synthetic incident, makes evidence-based decisions and replies to three colleagues, and then receives a deterministic, explained 0-100 score. It was built as a proposal for Vivoki; it is not a Vivoki product, and the three skills are provisional definitions.

**Q2. What does the candidate actually do, and what is scored?**
Four workspaces: Evidence Vault (read ten synthetic items, keep notes), Triage (four findings plus one case decision), Inbox (three stakeholder messages: choices plus a written reply), Review/submit. Scored: classifications, which evidence is cited, containment/policy/escalation choices, and the communication choices (A 40, B 35, C 25). Not scored: written prose, activity, time, number of clicks.

**Q3. Why is it called "recognition-based" and why does that matter?**
Every scored answer is picked from options or from the evidence list, so it measures recognising good judgement more than producing it. A strong guesser can do better than they should. It is a screening aid and conversation starter, not a certification; the result screen says so.

**Q4. Why not use an LLM to score everything?**
Because the number has to be reproducible, auditable and defensible: same answers, same score, forever, with every point traceable to a rubric atom. An LLM is non-deterministic, costs money per attempt, can be steered by candidate prose (prompt injection), and is hard to justify to a candidate who disputes a score. An LLM could reasonably draft *coaching text* about the written reply for a human reviewer; I would not let it set the score. (W17.5)

**Q5. What limitations does the assessment have?**
Recognition-based choices; one scenario; ten evidence items; provisional skill definitions and weights not psychometrically validated; prose stored but unscored; the key is in a public repo; no identity verification or proctoring; synthetic data only. All but the repo are disclosed in the product or docs. (W17.1)

## B. Practical implementation
**Q6. Walk me through what happens when a candidate saves a decision.**
`attempt-state.ts` marks the slot dirty and waits 250 ms (800 ms for text), then `PUT /api/attempts/{id}/decisions/F1` with `base_revision`. FastAPI checks origin/CSRF and rate, opens one write transaction, finds the attempt by cookie hash, validates the payload against that finding's own schema, checks contradictions and that cited evidence exists and was opened, compares the revision, updates, replaces evidence links, appends a journal row, commits. The UI shows "Saved" only after a 2xx. (W17.11 trace 4)

**Q7. How do dynamic finding forms work?**
The backend sends each finding's `field_schema`; `triage-workspace.tsx` maps field kinds (`choice`, `multi`, `evidence`, `text`) to radio groups, checkbox groups, an evidence picker and a textarea. The same schema builds the Pydantic validator on the server, so UI and validation cannot drift.

**Q8. Explain `attempt-state.ts` simply.**
It is one small store per attempt. Each editable thing is a "slot" with what the user sees, what the server last confirmed, a revision number, a status and a local version counter. Edits are debounced; only one request per slot is in flight; if the user types while a save is in flight, the reply for the older version does not overwrite the newer text and does not mark it saved, and a fresh save goes out with the new revision. It also handles conflict, network errors, expired sessions, submit and best-effort save on page exit. (W17.2)

**Q9. How is the frontend state shared across pages?**
`app/attempt/[id]/layout.tsx` mounts the shell and `AttemptProvider` once; the store lives in `useState` there and is read through `useSyncExternalStore`, so moving between Vault, Triage and Inbox does not reload or lose it.

**Q10. Why server and client components?**
Pages that only need data (briefing) render on the server and ship HTML without a loading flash; interactive workspaces are client components because they use state, timers and browser events. The boundary is as low as possible to keep the JavaScript small.

## C. Architecture
**Q11. Why not microservices?**
One FastAPI process owns all state and scoring; one database; one small team; a handful of write requests per candidate. Splitting scoring or auth into services would add network failures, deployment and consistency problems with no scaling need. The seams are already clean (routes → services → pure scoring engine), so extraction is possible later. The two processes in the Render container (Next and FastAPI) are separated for the framework boundary, not as microservices.

**Q12. Why FastAPI + Next.js rather than one framework?**
Python for the rubric/validation work (Pydantic, SQLAlchemy, Alembic) and a React framework for the UI; same-origin `/api` rewrite means no CORS and first-party cookies. Cost: two runtimes in one container.

**Q13. Why is the rubric data and not code?**
So labels, points and explanations change as a reviewed data file with a version and hash, without editing the engine. Cost: a typo in the data could hide; mitigated by `validate_definition` and an independent reference scorer tested on 3,000 random states. (W17.5)

**Q14. How do scenario versions work?**
Each scenario version is a row with a content hash; an attempt is pinned to the scenario and rubric version it started with. Editing a published version changes its hash, and the app refuses to start; you publish a new version instead. 1.0.1 only reworded options and both versions are seeded.

## D. Debugging
**Q15. A bug found only by running it?**
Real example from Phase 05: the web container lacked `API_INTERNAL_URL` at runtime (it was only a build ARG), so the server-rendered briefing fell back to `127.0.0.1:8000` and showed "service not reachable". Found by running the containers, fixed by promoting the ARG to runtime ENV. Another: Compose passed unset variables as `""`, which crashed settings parsing; `env_ignore_empty=True` fixed it.

**Q16. How would you debug a user report "my answer vanished"?**
Check the response codes in the request log by request id (route template, status, ms; no bodies by design). Look at the attempt's `action_events` journal (it keeps every decision payload by revision). Distinguish unsent text (tab closed within the debounce), a 409 conflict, a 5xx during a cold start, or an expired cookie. The UI states for each are different on purpose.

## E. Security
**Q17. How do you prevent candidates from changing their scores?**
The client never sends points (`extra="forbid"` rejects them); scoring runs server-side from stored rows; one result row per attempt with a SHA-256 of the exact input; after submit the database itself refuses writes to the attempt's records and the result (triggers). A person with database credentials could still alter data; that is outside this model.

**Q18. How are attempts protected from other candidates?**
A random 256-bit cookie; only its SHA-256 is stored; every route looks the attempt up by id **and** token hash; missing or not-yours both return 404 so ids cannot be probed.

**Q19. Explain HttpOnly, Secure, SameSite, CSRF.**
HttpOnly: scripts cannot read the cookie. Secure: sent only over HTTPS. SameSite=Lax: not sent on cross-site POST/PUT. CSRF: a malicious site making your browser send a request with your cookie; stopped by SameSite, an Origin check on every mutating route, and requiring JSON content type. (W17.6)

**Q20. What is the CSP doing?**
A per-request nonce allows only our own scripts (`script-src 'self' 'nonce-…' 'strict-dynamic'`), so injected inline script would not run. Known limit: `style-src 'unsafe-inline'` because React emits `style=""`.

**Q21. What are you not guaranteeing?**
Unsent text surviving a tab close; per-client rate-limit isolation proven from several networks; protection from database-credential holders; secrecy of the key (the repo is public); defence against someone who holds the victim's cookie. Also two unfixed observations: two GET routes record a journal event outside the CSRF guard, and two simultaneous cookie-less first requests can create two attempts (W17.3).

**Q22. Is it a problem that the repo contains the rubric?**
For a demonstration, no; for a real hiring product, yes: keep rubrics outside the public tree, rotate scenarios and add attempt-level anti-sharing measures. I would disclose it rather than hide it.

## F. Databases
**Q23. Why not PostgreSQL from the beginning?**
The first deployment target was one host with Docker, one writer and a handful of writes per candidate; SQLite with WAL gave zero setup for reviewers and tests, and no database port to expose. When Render's ephemeral disk made SQLite unusable for hosting, PostgreSQL support was added and verified.

**Q24. Why does changing `DATABASE_URL` alone not establish compatibility?**
Because the app relies on dialect-specific behaviour: SQLite `BEGIN IMMEDIATE` serialises writers but Postgres has no such lock (so write sessions lock the attempt row with `SELECT … FOR UPDATE`); trigger syntax differs; time-zone, JSON, FK and pool behaviour differ; and the URL scheme must be `postgresql+psycopg://`. The same tests were run on both engines (106 on PostgreSQL 17) plus Postgres-only tests. Neon-specific behaviour was verified only live, not in a controlled redeploy. (W17.4)

**Q25. List the tables.**
Content: `scenario_versions`, `rubric_versions`, `evidence_items`, `findings`, `stakeholder_messages`. Candidate: `attempts`, `decisions`, `evidence_links`, `responses`, `notes`, `action_events`, `results`. Twelve total.

**Q26. Why JSON payloads for decisions?**
Each finding has a different set of fields; a column per field would be noisy and change with every scenario. Evidence references are the part with real relational constraints, so they sit in `evidence_links` with foreign keys.

## G. Concurrency
**Q27. What happens when two requests update the same attempt?**
Writers are serialised (SQLite write lock, Postgres row lock). The second sees the changed revision and gets 409 `STALE_REVISION` with the current record, unless its content equals what is stored (then a no-op 200). The update is also conditional on the revision, so no update is lost even if the lock failed. The UI offers "Use server version" / "Keep mine". (W17.7)

**Q28. What if a save and the final submission happen simultaneously?**
Both need the same lock. If submit wins, the save gets 409 `ATTEMPT_SUBMITTED` and the UI turns read-only; if the save wins, it is included in the snapshot that submit scores. There is no state where a result is computed from half the data; a test checks the stored snapshot against the final records and a replay.

**Q29. What does idempotent mean here?**
Repeating a request has no extra effect: identical saves are no-ops without a revision bump, a second submit returns the stored result, and starting with a live cookie resumes the attempt. That makes retries after a lost response safe.

**Q30. Why a single backend worker?**
The rate limiter is in process memory; SQLite has one writer anyway; the free instance has 512 MB / 0.1 CPU. Data correctness would survive more workers (the database serialises), but rate limits would be per worker.

## H. Deployment
**Q31. Why was AWS replaced by Render?**
The employer's AWS instance never had confirmed access or scope; I could not and should not probe it. The employer then said Vercel or Render was acceptable, so I used Render (free) plus Neon (free PostgreSQL), because Render's free disk is ephemeral.

**Q32. What is `supervise.py` for?**
Render's free tier exposes one public port per service, so one container runs both Next.js (on `$PORT`) and FastAPI (on 127.0.0.1:8000). The supervisor starts both, exits non-zero if either dies so Render restarts it, and forwards SIGTERM for a clean stop. (W17.9)

**Q33. What happens if Neon becomes unavailable?**
Requests fail with 5xx/503 after at most a 30 s connect or lock wait; the UI keeps unsent edits with a Retry button; committed data is untouched; when Neon returns, the pool's ping and recycle recover connections. The liveness check does not touch the database, so Render does not restart the service for a database outage.

**Q34. Cold starts?**
The free service sleeps after ~15 idle minutes; the next visit took 27.9 s (measured), up to about a minute; Neon also wakes on the first query. I disclose it in the submission rather than pinging the site to hide it.

**Q35. Can you prove the live app uses Neon?**
Not completely from outside. Data survived an idle period, which is consistent with an external database but is not conclusive. The conclusive checks need the dashboards: a SQL query in Neon showing the attempts, and a manual Render redeploy followed by resuming an existing attempt. Those are listed as owner actions (W17.12).

## I. Testing
**Q36. How did you verify the generated code?**
Be factual, and only claim what you personally did or can explain. What the project contains: the scoring expectations (100/53/0/24/96) were hand-calculated from the rubric document before becoming fixtures; an independent naive scorer written from the document is compared with the engine on 3,000 random states; concurrency, rollback, persistence-after-`kill -9` and ownership tests run on both databases; browser tests ran in Chrome, Firefox, WebKit and against the live URL; real defects (the `API_INTERNAL_URL` build/runtime gap, empty Compose variables, a spoofable client-IP header) were found by running the system, not by reading code. Tests prove the specified cases, not fairness or production readiness. Say that AI assistance wrote much of the code, and that you can open and explain the files that matter (that is what the walkthrough and practice list are for); if you cannot yet explain a part, say so and say you would trace it.

**Q37. What do your tests not cover?**
Mutation testing (not done), Safari proper, screen readers, true 200% zoom, real devices, high load, multiple instances, a Render redeploy and a Neon dashboard check, and rate limiting from several networks.

**Q38. What is the 3,000-state parity test?**
A second, deliberately naive implementation of the rubric written from the document, not the JSON; random answer states (some fields missing); the two must agree on totals and every criterion. It catches rubric typos. It cannot catch a mistake both share.

## J. UI/UX
**Q39. Why this design?**
"Editorial Security Desk": calm, paper surfaces with charcoal chrome, serif headings, mono for evidence, one accent colour. It treats the task as analyst reading and judgement, not a dashboard. Status is never colour-only; motion is minimal and respects reduced motion; mobile gets a bottom tab bar rather than hiding tasks.

**Q40. Which accessibility checks were done?**
axe at eight widths (clean), keyboard path, visible focus, reduced motion, a 640 px proxy for zoom, 320 px reflow. Not done: screen-reader walkthrough, true 200% zoom, Safari.

## K. Scalability and hindsight
**Q41. How would you scale to thousands of candidates?**
Writes are per attempt and small, and Postgres row locks only serialise one attempt's writes, so the database is not the first limit. First changes: run several API workers or instances behind a load balancer; move rate limiting to a shared store or the edge; use a paid Postgres with pooling (re-validating the advisory-lock and `FOR UPDATE` assumptions with a session-aware pooler); cache the immutable scenario reads; move journal/analytics off the hot path; add monitoring. Load testing first, because I have not measured it.

**Q42. Which technical decisions would you reconsider for a real hiring platform?**
Keep the rubric private and rotate scenarios; add authentication and recovery instead of an anonymous cookie (and a data-protection review); give the rubric a validation study and multiple scenarios; use CSRF protection on the two write-on-GET routes (make them POSTs); a shared rate limiter; a nonce-based style CSP; human review workflow for prose, possibly LLM-assisted but never deciding the score; accessibility testing with real assistive technology; observability and backups.

**Q43. What would you not change?**
Server-authoritative scoring, versioned immutable content, snapshot-hash results, database-level immutability after submit, and honest save states.

## Practice list (what to personally rehearse)
1. Explain `attempt-state.ts` flush/stale-response logic without notes (Q8).
2. Draw the save transaction on both databases (Q27, Q24).
3. Compute the 53 example by hand (W17.5).
4. State what the live-persistence evidence does and does not prove (Q35).
5. Say the limitations list (Q5, Q21, Q37) without being asked.
