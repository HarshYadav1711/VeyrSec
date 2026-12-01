# rules.md — Non-negotiable engineering and agent rules

**Project:** VeyrSec | **Baseline:** 2026-12-01 | **Status:** proposed project authority, subject to owner approval

## 1. Authority and context lock
The original cybersecurity editorial project used five authority documents. Preserve their order: `rules.md` → `PRD.md` → `Architecture.md` → `Design.md` → `phases.md`. The employer assignment and explicit user instructions take precedence over all project documents. `ASSESSMENT.md` defines the domain and rubric within the PRD; `RESEARCH.md` records evidence and uncertainty, not permission to expand scope. `SESSION_HANDOFF.md` is a status record, not a source of new requirements. If authorities conflict, report the conflict; do not pick an interpretation silently.

At a new session, establish context lock: current phase, scope, stack, design, rubric version, Git status, permitted files, open decisions and exit criteria. Read the five authorities once when first establishing context; afterward read changed/relevant sections and the latest handoff rather than dumping unchanged files repeatedly. Never mistake VeyrSec for a marketing site, real security operations platform, exploit environment, quiz generator or AI agent product. It is an interactive professional assessment.

## 2. Change control
| Class | Authority |
|---|---|
| GREEN | Implement specified features, fix verified defects, apply approved tokens, add necessary tests and accessibility corrections. |
| YELLOW | Small compliant layout/copy adjustments, localized reuse and implementation choices within the phase; document material choices. |
| RED | Changes to skill definitions, weights, assessment semantics, major design, dependencies outside the approved stack, architecture, authentication/security model, deployment scope, collection of personal data, external services, or unrelated files require owner approval. |

Complete all independent authorized work before reporting a blocker. Stop only on a consequential unresolved decision, unsafe operation, missing authority, or phase boundary. Do not invent micro-phases or require approval for routine GREEN tasks. Never silently rewrite approved authorities; propose changes, obtain approval where required and update the relevant document.

## 3. Optimization contract
- Discover Ponytail (prefer full mode where available and appropriate), Caveman and applicable installed skills; inspect actual instructions and use them where useful. Do not install or invent commands. Inventory once; update only when changed.
- Optimize total tokens, context, elapsed time, tool calls, model usage, subagents and cost. Never reduce correctness, security, depth of required research, testing, accessibility, maintainability, performance, functionality or visual quality to meet a token budget.
- Use the least expensive capable model: Haiku for simple search/inspection, Sonnet for routine engineering, Opus for difficult rubric/architecture/security/debugging decisions. These are routing preferences, not assumptions about model access. Avoid repeated model switches. Escalate when risk or complexity warrants it.
- Search symbols and relevant paths; read only necessary context after the initial discovery. Batch independent operations, parallelize safely, restrict tool output, inspect actual failures and reuse verified results. Do not rerun identical failed commands without a reason. Do not run full suites after every small change; run focused checks, then consolidated regression at each meaningful phase boundary.
- Default to one primary agent per phase. Use independent Codex review for high-risk scoring/security or specific hard defects, not duplicate implementation. Cursor can make targeted UI fixes. Avoid concurrent edits to the same files and unnecessary agent orchestration.
- Prefer small, readable, correct implementations, reuse existing components and functions, avoid speculative abstractions and architecture changes. Concise reporting must not hide trade-offs or limitations.
- Keep handoff current and compact. Use references, not repeated transcripts. One prompt per phase by default; no artificial checkpoints.

## 4. Dependency and service policy
Verify stable compatible, supported versions and peer compatibility before installing; use supported LTS runtimes. No alpha/beta/canary/RC, deprecated/EOL dependency, or forced peer conflict by default. Record why each meaningful dependency is needed, alternatives, license and version. Use one frontend package manager/lockfile and one reproducible backend dependency mechanism. Do not delete lockfiles to fix errors. Do not introduce external scripts, trackers, analytics, hidden network calls, paid API credits, mandatory paid/card-gated services or paid plugins. Local core functionality must run without paid infrastructure. The employer-provided AWS instance is an explicit deployment exception, not authorization to provision billable resources. Existing authorized coding subscriptions are not runtime dependencies.

## 5. Product, content and visual integrity
Follow the PRD and design tokens. No arbitrary sections, copied competitor layouts, generic AI dashboard, excessive gradient/glow/glass, fake terminal, decorative charts or unlicensed assets. References inform individual patterns; document source/license for any reused code/assets. Prefer original synthetic evidence, specific copy and clear hierarchy. Never invent company claims, screenshots, customer counts, metrics, completed work or test outcomes. No fake controls, placeholder success, fake saved state, fabricated evidence or hardcoded assessment scores. Mark simulated content; do not perform real cyberattack or send real stakeholder mail.

## 6. Code comprehension, data flow and security
Use typed, understandable code and meaningful names; narrow browser/client boundaries where possible. Use native fetch and simple shared attempt state before considering another state/data library. FastAPI owns validated assessment state and scoring; the client never controls points or trusts its own IDs without backend validation. No unsafe HTML rendering, eval, hardcoded secrets, sensitive browser storage, leaked credentials, bypassed types/lint or suppressed security warnings. Use parameterized ORM access, per-attempt access control, request limits appropriate to deployment, safe rendering, CSRF protection where applicable, and transaction-safe submission. Preserve synthetic data only; avoid collecting unnecessary PII.

## 7. Accessibility, performance and quality
Semantic HTML, proper headings, real controls, labels, keyboard access, visible focus, contrast, reduced motion and responsive operation are required. No hiding critical tasks to fix mobile. CSS first for motion, assets optimized, narrow client boundaries; measure before optimizing. Review actual rendered desktop/tablet/mobile screens. Test correct, incorrect, partial and adversarial outcomes, stale updates, duplicate submissions, access isolation, interrupted save and persistence. Report actual commands, results and limitations; never equate a build with production readiness.

## 8. Git, deployment and phase workflow
Inspect status/branch before edits; preserve user changes. No automatic stage, commit, push, merge, switch, deletion, destructive operations, or infrastructure changes without explicit authorization. Provide a suggested commit message only. Never access/scan employer infrastructure without authorized access. Do not expose database ports or disrupt other services. Follow `phases.md`: Read → Plan → Implement → Verify → Report → Stop. At phase end give PASS/PARTIAL/BLOCKED, relevant files, meaningful decisions, commands/results, deviations, blockers and next phase. Stop before the next phase. Do not claim PASS for unverified requirements.
