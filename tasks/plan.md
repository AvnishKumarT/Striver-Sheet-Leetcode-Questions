# Implementation Plan: Striver A2Z Sheet — Quality Hardening, YouTube Enrichment, Progress Bars & Notes

## Overview

Harden the Striver A2Z sheet viewer and local API server based on the Senior Engineer code review of commit `1849289`, enrich the remaining 73 problems missing YouTube tutorial links from Striver's TakeUForward playlists / YouTube, upgrade the UI with complete-sheet and per-section progress bars plus a cleaner aesthetic, and add a rich per-question notes section persisted to both `localStorage` and `progress.json`. Every task ships in its own verified atomic commit, and every UI task requires user screenshot approval before committing and pushing.

## Architecture Decisions

- **Decompose `generate_html.py` into `viewer/` assets**: Move CSS (`viewer/styles.css`), JS (`viewer/app.js`), and HTML shell (`viewer/template.html`) out of the 908-line Python template string. `generate_html.py` remains the single-file builder that inlines these assets into self-contained `problems.html` (zero runtime dependencies, double-click `file://` and Vercel static deployment continue working unchanged).
- **Safe DOM manipulation & URL validation**: Validate `http://`/`https://` schemes in both `api_server.py` and `generate_html.py`. Replace `td.innerHTML` with DOM node construction (`createElement` / `textContent`) to eliminate DOM XSS and preserve `<span class="host">`, `.btn-link`, and `.notes-btn`.
- **Decouple live progress persistence from static HTML regeneration**: Expose `GET /api/progress`, `PATCH /api/solved`, and `PATCH /api/notes` in `api_server.py` using atomic file writes (`tmp` + `os.replace`) instead of rewriting 585 KB `problems.html` synchronously on every click.
- **Screenshot approval gates**: Use headless Chrome (`Start-Process -Wait`) to capture deterministic desktop (1440×950) and mobile (390×844) screenshots before and after every UI change and obtain explicit user approval before committing and pushing.

## Task List

### Phase 1: Code Review Remediation, Modularization & Tests
- [x] Task 1: Address Senior Engineer Code Review findings, decompose `generate_html.py` into `viewer/`, harden `api_server.py`, and add automated tests (`tests/`).

### Checkpoint 1: Foundation & Quality Gate
- [x] All Python and Node DOM unit/integration tests pass
- [x] `problems.html` builds cleanly (progress-free by default)
- [x] Committed and pushed as Commit 1

### Phase 2: YouTube Video Enrichment
- [ ] Task 2: Enrich the 73 problems missing `youtube_url` in `problems.json` using `_codolio_sheet.json` + Striver TakeUForward playlists / relevant YouTube tutorials, validate all URLs, and regenerate `problems.html`.

### Checkpoint 2: Data Integrity Gate
- [ ] All newly added URLs validated (`youtube.com` / `youtu.be` format, non-broken)
- [ ] Tests pass and coverage report verified
- [ ] Committed and pushed as Commit 2

### Phase 3: Visual Progress Bars & Aesthetic UI Upgrade
- [ ] Task 3: Redesign header, controls, complete-sheet progress dashboard bar, per-step and per-lecture visual progress bars (`14/15 solved · 1 left`), symmetrical cards, YouTube link pills, and responsive layout.

### Checkpoint 3: Visual UI Approval Gate
- [ ] Capture BEFORE vs AFTER screenshots (desktop 1440px, mobile 390px, dark/light mode)
- [ ] Present screenshots to user and receive explicit approval
- [ ] All tests pass; committed and pushed as Commit 3

### Phase 4: Per-Question Notes Section
- [ ] Task 4: Build an inline expandable per-question Notes section with visual note-presence indicators, `PATCH /api/notes` persistence to `progress.json` + `localStorage` fallback, and notes filter/revision support.

### Checkpoint 4: Final UI Approval & Verification Gate
- [ ] Capture screenshots showing note indicators and expanded inline notes panel
- [ ] Present screenshots to user and receive explicit approval
- [ ] Full test suite passes; committed and pushed as Commit 4

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Personal `progress.json` baked into publicly pushed `problems.html` on Vercel | High | Confirm user preference (keep Vercel progress-free + local `GET /api/progress` vs baked personal progress) before Task 1 commit |
| Missing YouTube tutorials for niche Striver Plus / theory items | Med | Match from `_codolio_sheet.json` first, then Striver official A2Z playlist, then best relevant YouTube tutorial; log any unverified/fallback sources clearly |
| UI changes accidentally regress visual polish or responsiveness | Med | Capture headless Chrome screenshots at 1440px and 390px (dark + light) and require explicit user confirmation before committing |
| OneDrive file locking during writes to `progress.json` / `problems.html` | Med | Use atomic temp-file + `os.replace` writes in `api_server.py` and avoid rewriting `problems.html` on every click |

## Open Questions

1. **Personal progress on deployed Vercel site (`problems.html`)**: Currently `.gitignore` excludes `progress.json`, yet `problems.html` baked in 79 solved items when committed to `origin/main`. Should the committed/deployed `problems.html` be **progress-free** (recommended — using `localStorage` on Vercel and live `GET /api/progress` locally), or do you intentionally want your `progress.json` baked into the deployed Vercel page?
