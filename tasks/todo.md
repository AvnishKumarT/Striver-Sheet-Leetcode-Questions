# Task Breakdown: Striver A2Z Sheet Improvements

## Task 1: Address Senior Engineer Code Review Findings & Decompose Viewer

**Description:** Resolve all Critical and Required findings from the Senior Software Engineer review of commit `1849289`. Decompose `generate_html.py` into `viewer/styles.css`, `viewer/app.js`, `viewer/template.html`, and a lean `generate_html.py`. Fix DOM XSS and URL scheme validation, switch `api_server.py` to atomic writes + `GET /api/progress` without synchronous HTML regeneration on checkbox clicks, replace the split-brain `localStorage` state machine with a clean state contract, and add automated Python + Node DOM tests.

**Acceptance criteria:**
- [x] `http`/`https` URL validation enforced in both `api_server.py` and `generate_html.py`; `td.innerHTML` replaced with safe DOM APIs preserving `<span class="host">`, `.btn-link`, and `.notes-btn`
- [x] `generate_html.py` decomposed into `viewer/styles.css`, `viewer/app.js`, `viewer/template.html` (<300 lines in `generate_html.py`) and builds a self-contained `problems.html`
- [x] `api_server.py` uses atomic writes (`tmp` + `os.replace`), validates `problem_id` (rejecting `bool`/unknown IDs), exposes `GET /api/progress`, and decouples `_apply_solved` from `_regen_html`
- [x] Clean solved-state reconciliation (no permanent tombstone/resurrection bugs, guarded `localStorage.setItem`, error toast + rollback on failed `PATCH`)
- [x] Automated test suite (`tests/test_sheet.py` + `tests/test_viewer_dom.mjs`) covers counts, XSS/URL validation, API atomic writes/error paths, and state reconciliation

**Verification:**
- [x] Tests pass: `python -m unittest discover -s tests` and `node tests/test_viewer_dom.mjs`
- [x] Build succeeds: `python generate_html.py`
- [x] Manual check: Verified progress-free build & clean DOM behavior

**Dependencies:** User confirmation on Open Question #1 (public vs baked progress in `problems.html`)

**Files likely touched:**
- `generate_html.py`
- `viewer/styles.css`
- `viewer/app.js`
- `viewer/template.html`
- `api_server.py`
- `tests/test_sheet.py`
- `tests/test_viewer_dom.mjs`

**Estimated scope:** Medium (5-7 files)

---

## Checkpoint: After Task 1
- [ ] All unit & DOM tests pass
- [ ] `problems.html` builds cleanly and matches baseline visually
- [ ] Separate atomic commit & push to `origin/main`

---

## Task 2: Attach Missing YouTube Videos from Striver Playlists & YouTube

**Description:** Audit all 73 problems in `problems.json` currently missing `youtube_url`. First harvest verified YouTube links from `_codolio_sheet.json` using normalized/fuzzy title matching, then search Striver's official TakeUForward A2Z YouTube playlists (and relevant YouTube tutorials where no Striver video exists) to populate the remaining problems. Validate every URL and record provenance.

**Acceptance criteria:**
- [x] All matchable missing problems in `problems.json` populated with valid Striver (or best relevant YouTube) video URLs (73/73 added -> 474/474 = 100% coverage)
- [x] Every `youtube_url` passes strict `http(s)` YouTube URL validation (`youtube.com` / `youtu.be`) and live YouTube oEmbed verification (HTTP 200 + title match)
- [x] Enrichment script is repeatable and idempotent (`enrich_youtube_urls.py`)
- [x] `problems.html` regenerated with updated YouTube links

**Verification:**
- [x] Tests pass: `python -m unittest discover -s tests` and YouTube URL audit script confirms valid URLs & 474/474 coverage
- [x] Build succeeds: `python generate_html.py`
- [x] Manual check: Cross-verified every single video title & channel via YouTube oEmbed API (rejected and replaced 6 broken/mismatched links)

**Dependencies:** Task 1

**Files likely touched:**
- `enrich_youtube_urls.py`
- `problems.json`
- `problems.html`

**Estimated scope:** Medium (3 files)

---

## Checkpoint: After Task 2
- [ ] YouTube coverage report reviewed and verified
- [ ] All tests pass
- [ ] Separate atomic commit & push to `origin/main`

---

## Task 3: Visual Progress Bars & Smooth Aesthetic UI Upgrade

**Description:** Redesign the viewer UI in `viewer/styles.css`, `viewer/template.html`, and `viewer/app.js` following `frontend-ui-engineering` principles: add a full-sheet progress bar dashboard at the top (removing the overlapping floating status box), add sleek per-step and per-lecture progress bars showing `14/15 solved · 1 left` with smooth green completion transitions, separate status vs difficulty filter chips cleanly, add Expand/Collapse All, fix lecture margins and step arrow alignment, and elevate YouTube links to crisp pills.

**Acceptance criteria:**
- [x] Complete-sheet progress bar dashboard at top shows `X / 474 solved · Y left (Z%)` + Easy/Medium/Hard breakdown with zero overlap over table rows
- [x] Every Step and every Lecture displays a live visual progress bar + `solved/total` + `left` count that updates smoothly on every checkbox click
- [x] Clean segmented controls (`Status`: All / Solved / Unsolved, `Difficulty`: All / Easy / Medium / Hard, plus Expand/Collapse All)
- [x] Symmetrical cards, aligned step/lecture headers, crisp YT/Article/Plus pills, dark & light mode WCAG AA contrast, responsive at 390px and 1440px

**Verification:**
- [x] Tests pass: `python -m unittest discover -s tests` and `node tests/test_viewer_dom.mjs`
- [x] Build succeeds: `python generate_html.py`
- [x] Manual check: Captured BEFORE & AFTER screenshots (1440px desktop + 390px mobile) and received user approval

**Dependencies:** Task 1, Task 2

**Files likely touched:**
- `viewer/styles.css`
- `viewer/template.html`
- `viewer/app.js`
- `generate_html.py`
- `problems.html`

**Estimated scope:** Medium (4-5 files)

---

## Checkpoint: After Task 3 (UI Approval Gate)
- [ ] User reviewed desktop + mobile screenshots and confirmed they like the UI
- [ ] All tests pass
- [ ] Separate atomic commit & push to `origin/main`

---

## Task 4: Per-Question Notes Section with Inline Drawer & Persistence

**Description:** Upgrade per-question notes into a polished, accessible inline notes section below each problem row (toggleable via a dedicated Notes button with a clear indicator when notes exist). Persist notes to both `localStorage` and `progress.json` via a new `PATCH /api/notes` endpoint in `api_server.py`, hydrate from `GET /api/progress` when local server is running, and add a filter/indicator to easily review questions with notes.

**Acceptance criteria:**
- [x] Clicking a question's Notes button smoothly opens an inline notes editor/viewer right under that question (keyboard accessible, Esc to close, Ctrl+Enter to save)
- [x] Questions with saved notes show a distinct visual indicator on the Notes button
- [x] Notes persist to `localStorage` offline and sync to `progress.json` via `PATCH /api/notes` when `api_server.py` is online (atomic write, error toast on failure)
- [x] Automated tests cover `PATCH /api/notes`, `GET /api/progress` note hydration, and inline UI state

**Verification:**
- [x] Tests pass: `python -m unittest discover -s tests` and `node tests/test_viewer_dom.mjs`
- [x] Build succeeds: `python generate_html.py`
- [x] Manual check: Captured screenshots showing note indicators and expanded inline notes panel and received user approval

**Dependencies:** Task 1, Task 3

**Files likely touched:**
- `api_server.py`
- `viewer/styles.css`
- `viewer/app.js`
- `viewer/template.html`
- `generate_html.py`
- `problems.html`
- `tests/test_sheet.py`
- `tests/test_viewer_dom.mjs`

**Estimated scope:** Medium (5-7 files)

---

## Checkpoint: Final (UI Approval Gate)
- [ ] User reviewed screenshots of the Notes section and confirmed approval
- [ ] Full automated test suite passes
- [ ] Separate atomic commit & push to `origin/main`
