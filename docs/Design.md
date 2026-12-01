# Design.md — Editorial Security Desk

**Status:** Phase 01 recommendation, refined by Phase 03 screenshots (section 9), 2026-12-01. Contrast values below were computed (WCAG 2 formula) this phase. Vivoki observations: RESEARCH.md §1 (only the public site could be inspected).

## 1. Direction and why
**Editorial clarity with technical precision. Signal → Insight → Trust.** An analyst's desk, not a SOC wall, a marketing page or a quiz.

| Option | Verdict |
|---|---|
| **Editorial Security Desk** — charcoal-indigo chrome, warm paper work surfaces, restrained cyan, serif page headings, mono for evidence | **Recommended.** Closest to Vivoki's observed language (white/paper surfaces, deep indigo, serif headings, eyebrow labels) while keeping VeyrSec's own identity; best long-reading comfort for logs and policies; cheap to build (tokens + CSS) |
| Security Operations Console — dark everywhere | Reads as SIEM cosplay, weaker for reading policy prose, diverges from Vivoki's light UI, harder contrast work |
| Warm Professional Workspace — neutral, soft | Safe but indistinct; loses the “security” cue |
Decision recorded: one theme (light workspace, dark navigation rail/header). No dark-mode toggle (P2). Charcoal `#1C1C28` already has a blue-violet cast close to Vivoki's indigo `#110045`, so no recolouring is needed.

## 2. Tokens (CSS variables → Tailwind theme)
| Token | Value | Use / verified contrast |
|---|---|---|
| `ink` | #1C1C28 | rail, header |
| `ink-raised` / `ink-soft` | #242433 / #2B2B3C | dark layers |
| `text-on-dark` | #F4F4F1 | 15.3:1 on ink |
| `muted-on-dark` | #AAAAB7 | 7.3:1 on ink |
| `accent` | #1EC1CB | selection/brand **on dark** (7.7:1 on ink); dark text on accent fills 7.7:1; **never text on light (2.0:1)** |
| `accent-strong` | #0B7C85 | links/active on light: 4.55:1 paper, 4.96:1 white |
| `paper` | #F7F5F0 | workspace background |
| `surface` | #FFFFFF | documents, forms, active panes |
| `text` | #242833 | 13.5:1 on paper |
| `muted` | #64707D | 4.64:1 paper, 5.05:1 white (secondary text only) |
| `border` | #D8D8D1 | decorative dividers (1.3:1, never sole indicator) |
| `control-border` | #7C828C | inputs/buttons 3.9:1 white, 3.6:1 paper (WCAG 1.4.11) |
| `success` / `warning` / `danger` / `info` | #237A57 / **#8F5A0E** / #B83D48 / #2A62B8 | text on white ≥5.3:1 (warning darkened from #A66A13 which measured 4.48/4.11 and failed) |
| `focus-light` / `focus-dark` | #1F4FD8 / #5ED8E0 | 2px ring + 2px offset; 6.6:1 / 9.9:1 |
Status/severity always pair colour with text label and icon. Spacing 4/8/12/16/24/32/48. Radius 4 (controls), 8 (panels), 12 (dialogs). Elevation: borders first; one shadow token for overlays only.

## 3. Typography
Headings (page/screen titles only): system serif stack `ui-serif, Georgia, Cambria, "Times New Roman", serif` — zero font cost, echoes Vivoki's editorial headings. UI + prose: **Geist Sans** (npm `geist`, SIL OFL 1.1, self-hosted via `next/font`, no external request). Logs, IDs, timestamps, policy clause IDs: **Geist Mono**. Scale: page title 28–32/1.15, workspace title 20–24, section 16–18, body 14–16/1.5, meta 12–13, logs 12–13/1.45. Tabular numerals for scores/times. Prose measure 55–75ch. Mono is not used for body copy.

## 4. Layout
Grid: 12 columns ≥1280, 8 at tablet, 4 mobile; 24px gutters (16 mobile). Desktop shell: 72px dark rail (Vault, Triage, Inbox, Review, Summary) + header (case `VS-GL-01 · Operation Glass Ledger`, **SIMULATED** chip, save-state, “Review & submit”). Workspaces are list/detail:
```
Vault   [ filter ▾ search ] │ list (EV-001…) 300px │ viewer (paper doc / mono log table, sticky meta) │ notes + "informs" tags 280px
Triage  [ F1 F2 F3 F4 CASE stepper ] │ finding prompt + fields (main) │ evidence picker (opened items only) + mini viewer
Inbox   threads 300px │ message + structured positions │ draft editor + READY
Review  checklist by workspace · unanswered deep links · pending-save banner · Submit (explicit dialog)
Summary overall /100 + 3 skill cards │ criterion table │ strengths · gaps · recommendations
```
Tablet ≤1024: rail → top tabs; right column becomes a slide-over panel. Mobile ≤640: bottom tab bar (4 workspaces), list → detail with Back, sticky action bar (Save state + Next); log tables scroll inside a labelled container; no hidden task. Briefing: left serif title + case facts, right “Included evidence / Assessed skills” card (mirrors Vivoki's scenario card pattern, original content).

## 5. Components and states
Buttons (primary dark-on-accent or ink; secondary outline; destructive only for submit confirmation as warning style), chips (severity, evidence type, status), segmented control for classification, checkbox groups for actions, evidence picker (chips with IDs, “opened” tick, max-5 counter), data table (logs), document view, message card, dialog (focus trap, Esc, returns focus), toast/live region. Icons: Lucide, always labelled.
Save-state machine: `idle → dirty → saving → saved(time)` · `saving → error(Retry)` · `→ conflict(use server / keep mine)` · `submitted(read-only)`. “Saved” only after 2xx. Offline banner; unsaved edits kept in memory. Loading: skeleton rows; Empty: explains next step; Error: message + retry; Validation: inline, linked to field with `aria-describedby`; incomplete items marked “Not started / Draft / Ready”. After submit all inputs read-only with banner. **No correctness hints before submission**; evidence previews are neutral.

## 6. Motion, accessibility, performance
CSS only: press 100–150 ms, selection 150–200, panel/dialog 150–250, optional score reveal ≤400 ms; no perpetual motion; `prefers-reduced-motion` removes non-essential transitions. WCAG 2.2 AA target: semantic landmarks, one `h1`, labelled controls, visible focus (≥2px), focus not obscured by sticky bars, targets ≥24px (aim 40), keyboard: `j/k` or arrows in lists, `Ctrl/Cmd+S` forces save (also autosave), skip link, live region for save/errors, tables with headers. Performance: server-render shell, client components only for workspaces, fonts self-hosted subset, no animation library, no images except icons.

## 7. Avoid
Neon/hacker styling, fake terminals, gradients/orbs/glass, decorative charts or KPIs, card-grid sameness, copied templates, unlabeled icons, dead controls, surveillance-style indicators.

## 8. Visual acceptance (Phase 03/04)
Real screenshots at 1440, 1280, 1024, 768, 390, 375 for each screen in default, loading, empty, error, conflict, saved and submitted states; check contrast, density, alignment, overflow, focus order, reduced motion, 200% zoom. Record findings by class: beneficial / subjective / conflicts-with-design; only beneficial and compliant changes are applied; no redesign per subjective critique. Tests passing ≠ visual acceptance.

## 9. Phase 03 implementation findings (verified on real screenshots, 1440/1280/1024/768/390)
Implemented as specified: tokens in `frontend/styles/tokens.css` (Tailwind 4 `@theme`), charcoal shell, paper/white surfaces, serif page headings, Geist Sans/Mono, Lucide icons, CSS-only motion. Added tint contrasts computed: success 4.58, warning 4.98, danger 4.61, info 5.04 on their tints; muted text 4.52 on striped paper; all at least 4.5.
**Changes from section 4, decided on screenshots:** (1) below 1024px the rail becomes a bottom tab bar for tablet and mobile alike (one variant, thumb reach); (2) the evidence preview on Triage is a docked column only at 1280 and up, a side dialog below; (3) Vault notes sit beside the viewer at 1280 and up, under it below; (4) Summary uses one overall figure plus three horizontal skill bars (no card grid). **Defects found and fixed:** grid items overflowed the page at 768 and 390 until columns used `minmax(0,1fr)`; a non-wrapping chip overflowed 390; evidence codes wrapped (`EV-` / `001`); the header action wrapped at 768; unselected radio options reserved an empty icon gap. **Not done:** 200% zoom pass, real-device touch testing; dark mode stays P2 by design.
