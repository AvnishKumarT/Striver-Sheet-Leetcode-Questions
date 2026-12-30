"""
Generate a self-contained `problems.html` from `problems.json`.

The page lists every problem grouped by step → lecture. The title links to
the first available external URL in this priority order:

    practice_url (LeetCode / GFG / Coding Ninjas) → article_url → plus_problem_url

Client-side JS adds:
    - a search box that filters by title
    - difficulty chips (All / Easy / Medium / Hard)
    - collapsible step sections
    - collapsible lecture sections
    - green highlighting for completed sections

No build step, no server. Double-click problems.html to open.
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
DEFAULT_PROBLEMS = HERE / "problems.json"
DEFAULT_OUTPUT = HERE / "problems.html"
DEFAULT_PROGRESS = HERE / "progress.json"


PAGE_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Striver A2Z Problems</title>
<style>
  :root {{
    color-scheme: dark light;
    --bg: #0e1116;
    --panel: #161b22;
    --border: #2a313c;
    --text: #e6edf3;
    --muted: #8b949e;
    --link: #58a6ff;
    --link-hover: #79b8ff;
    --easy: #2ea043;
    --medium: #d29922;
    --hard: #f85149;
    --complete-bg: #1a3c1a;
    --complete-summary: #3fb950;
  }}
  @media (prefers-color-scheme: light) {{
    :root {{
      --bg: #ffffff;
      --panel: #f6f8fa;
      --border: #d0d7de;
      --text: #1f2328;
      --muted: #57606a;
      --link: #0969da;
      --link-hover: #0550ae;
      --complete-bg: #e6f4ea;
      --complete-summary: #08664b;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 1.5rem;
    font: 14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
  }}
  header {{
    max-width: 1100px;
    margin: 0 auto 1rem;
    display: flex;
    flex-wrap: wrap;
    gap: 0.75rem;
    align-items: baseline;
  }}
  header h1 {{ margin: 0; font-size: 1.25rem; }}
  header .meta {{ color: var(--muted); font-size: 0.85rem; }}
  main {{ max-width: 1100px; margin: 0 auto; }}
  .controls {{
    display: flex;
    gap: 0.5rem;
    flex-wrap: wrap;
    margin-bottom: 1rem;
    align-items: center;
  }}
  input[type="search"] {{
    flex: 1;
    min-width: 200px;
    padding: 0.5rem 0.75rem;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 6px;
    color: var(--text);
    font: inherit;
  }}
  .chip {{
    padding: 0.4rem 0.8rem;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 999px;
    cursor: pointer;
    color: var(--text);
    font: inherit;
  }}
  .chip.active {{ border-color: var(--link); color: var(--link); }}
  details.step {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    margin-bottom: 0.75rem;
  }}
  .step-complete {{
    display: none;
    margin-left: 0.5rem;
    color: var(--complete-summary);
    font-weight: 600;
  }}
  details.step.complete > summary .step-complete {{
    display: inline-block;
  }}
  details.step.complete {{
    background: var(--complete-bg);
    border-color: var(--complete-summary);
  }}
  details.step.complete > summary .step-progress,
  details.lecture.complete > summary .lecture-progress {{
    color: var(--complete-summary);
    font-weight: 600;
  }}
  details.step > summary {{
    padding: 0.75rem 1rem;
    cursor: pointer;
    list-style: none;
    font-weight: 600;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 1rem;
    min-height: 44px;
  }}
  details.step > summary .step-meta {{
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin-left: auto;
    white-space: nowrap;
  }}
  details.step > summary::-webkit-details-marker {{ display: none; }}
  details.step > summary::before {{
    content: '▸';
    margin-right: 0.5rem;
    transition: transform 0.15s;
    display: inline-block;
    color: var(--muted);
  }}
  details.step[open] > summary::before {{ transform: rotate(90deg); }}
  .step-count {{ color: var(--muted); font-weight: 400; font-size: 0.85rem; white-space: nowrap; }}
  .step-progress {{ color: var(--muted); font-size: 0.8rem; margin-left: 0.5rem; white-space: nowrap; }}
  details.step > details.lecture {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 6px;
    margin: 0.5rem 0 0.5rem 1.5rem;
  }}
  details.step > details.lecture.complete {{
    background: var(--complete-bg);
    border-color: var(--complete-summary);
  }}
  details.lecture > summary {{
    padding: 0.5rem 0.75rem;
    cursor: pointer;
    list-style: none;
    font-weight: 500;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.9rem;
    min-height: 36px;
  }}
  details.lecture > summary::-webkit-details-marker {{ display: none; }}
  details.lecture > summary::before {{
    content: '▸';
    transition: transform 0.15s;
    display: inline-block;
    color: var(--muted);
    flex-shrink: 0;
  }}
  details.lecture[open] > summary::before {{ transform: rotate(90deg); }}
  .lecture-lecture {{ color: var(--muted); font-size: 0.85rem; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .lecture-progress {{ color: var(--muted); font-size: 0.8rem; white-space: nowrap; flex-shrink: 0; }}
  .lecture-content {{ padding: 0.5rem 0 0.75rem 0; }}
  .lecture h3 {{
    margin: 0;
    font-size: 0.95rem;
    color: var(--muted);
    font-weight: 500;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0 0 0 0.5rem;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.9rem;
  }}
  td {{
    padding: 0.4rem 0.5rem;
    border-bottom: 1px solid var(--border);
    vertical-align: middle;
  }}
  td.idx-col {{
    width: 3rem;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }}
  td.diff {{
    width: 5rem;
    text-align: right;
  }}
  td.extras {{
    width: 12rem;
    text-align: right;
    font-size: 0.8rem;
  }}
  td.solved-col {{
    width: 2.5rem;
    text-align: center;
  }}
  /* ── solved checkbox ── */
  .solved-cb {{
    appearance: none;
    -webkit-appearance: none;
    width: 1.1rem;
    height: 1.1rem;
    border: 2px solid var(--border);
    border-radius: 4px;
    background: transparent;
    cursor: pointer;
    position: relative;
    transition: background 0.15s, border-color 0.15s;
    vertical-align: middle;
  }}
  .solved-cb:hover {{
    border-color: var(--easy);
  }}
  .solved-cb:checked {{
    background: var(--easy);
    border-color: var(--easy);
  }}
  .solved-cb:checked::after {{
    content: '';
    position: absolute;
    left: 2px;
    top: -1px;
    width: 5px;
    height: 9px;
    border: 2px solid #fff;
    border-top: none;
    border-left: none;
    transform: rotate(45deg);
  }}
  tr.problem.is-solved > td:nth-child(3) > a,
  tr.problem.is-solved > td:nth-child(3) > span.no-link {{
    opacity: 0.5;
    text-decoration: line-through;
    text-decoration-color: var(--easy);
  }}
  a {{ color: var(--link); text-decoration: none; }}
  a:hover {{ color: var(--link-hover); text-decoration: underline; }}
  .diff-badge {{
    display: inline-block;
    padding: 0.1rem 0.55rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    color: white;
  }}
  .diff-badge.easy {{ background: var(--easy); }}
  .diff-badge.medium {{ background: var(--medium); }}
  .diff-badge.hard {{ background: var(--hard); }}
  .extras a {{ margin-left: 0.5rem; color: var(--muted); }}
  .extras a:hover {{ color: var(--link); }}
  tr.hidden, .lecture-content.hidden, details.step.hidden, details.lecture.hidden {{ display: none; }}
  .host {{ color: var(--muted); font-size: 0.75rem; margin-left: 0.4rem; }}
  .no-link {{ color: var(--muted); font-style: italic; }}
  .no-link-tag {{
    margin-left: 0.5rem;
    font-size: 0.7rem;
    color: var(--muted);
    border: 1px solid var(--border);
    padding: 0 0.4rem;
    border-radius: 4px;
  }}
  /* ── link button ── */
  .btn-link {{
    background: none;
    border: 1px solid var(--border);
    border-radius: 4px;
    color: var(--muted);
    cursor: pointer;
    font-size: 0.75rem;
    padding: 0.15rem 0.4rem;
    transition: color 0.15s, border-color 0.15s;
    white-space: nowrap;
  }}
  .btn-link:hover {{ color: var(--link); border-color: var(--link); }}
  .btn-link.linked {{ color: #3fb950; border-color: #3fb950; }}
  /* ── modal ── */
  #link-overlay {{
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(0,0,0,0.65);
    z-index: 1000;
    align-items: center;
    justify-content: center;
  }}
  #link-overlay.open {{ display: flex; }}
  #link-modal {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 1.5rem;
    width: min(480px, 94vw);
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
    box-shadow: 0 8px 32px rgba(0,0,0,0.5);
  }}
  #link-modal h2 {{ margin: 0; font-size: 1rem; }}
  #link-modal .problem-name {{ color: var(--muted); font-size: 0.85rem; margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  #link-url {{
    padding: 0.5rem 0.75rem;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 6px;
    color: var(--text);
    font: inherit;
    width: 100%;
  }}
  #link-url:focus {{ outline: none; border-color: var(--link); }}
  .modal-actions {{ display: flex; gap: 0.5rem; justify-content: flex-end; }}
  .btn-save {{
    padding: 0.45rem 1rem;
    background: var(--link);
    color: #fff;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    font: inherit;
    font-weight: 600;
  }}
  .btn-save:hover {{ opacity: 0.85; }}
  .btn-save:disabled {{ opacity: 0.5; cursor: not-allowed; }}
  .btn-cancel {{
    padding: 0.45rem 1rem;
    background: none;
    border: 1px solid var(--border);
    border-radius: 6px;
    color: var(--text);
    cursor: pointer;
    font: inherit;
  }}
  .btn-cancel:hover {{ border-color: var(--muted); }}
  /* ── floating push panel ── */
  #push-panel {{
    position: fixed;
    bottom: 1.25rem;
    right: 1.25rem;
    z-index: 900;
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 0.4rem;
  }}
  #push-status {{
    font-size: 0.75rem;
    color: var(--muted);
    text-align: right;
    max-width: 240px;
  }}
  #btn-push {{
    padding: 0.55rem 1.1rem;
    background: #238636;
    color: #fff;
    border: 1px solid #2ea043;
    border-radius: 8px;
    cursor: pointer;
    font: inherit;
    font-weight: 600;
    font-size: 0.9rem;
    display: flex;
    align-items: center;
    gap: 0.4rem;
    box-shadow: 0 4px 14px rgba(35,134,54,0.35);
    transition: opacity 0.15s;
  }}
  #btn-push:hover {{ opacity: 0.88; }}
  #btn-push:disabled {{ opacity: 0.45; cursor: not-allowed; }}
  /* ── offline banner ── */
  #offline-banner {{
    display: none;
    position: fixed;
    top: 0; left: 0; right: 0;
    background: #6e4b08;
    color: #f0c070;
    text-align: center;
    padding: 0.45rem;
    font-size: 0.82rem;
    z-index: 2000;
  }}
  /* ── status toast ── */
  #toast {{
    position: fixed;
    bottom: 5rem;
    right: 1.25rem;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.6rem 1rem;
    font-size: 0.85rem;
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.25s;
    max-width: 300px;
    z-index: 950;
  }}
  #toast.show {{ opacity: 1; }}
  #toast.success {{ border-color: #2ea043; color: #3fb950; }}
  #toast.error {{ border-color: #f85149; color: #f85149; }}
  /* ── notes modal ── */
  #notes-overlay {{
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(0,0,0,0.65);
    z-index: 1000;
    align-items: center;
    justify-content: center;
  }}
  #notes-overlay.open {{ display: flex; }}
  #notes-modal {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 1.5rem;
    width: min(520px, 94vw);
    max-height: 80vh;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
    box-shadow: 0 8px 32px rgba(0,0,0,0.5);
  }}
  #notes-modal h2 {{ margin: 0; font-size: 1rem; }}
  #notes-modal .problem-name {{ color: var(--muted); font-size: 0.85rem; margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  #notes-text {{
    padding: 0.5rem 0.75rem;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 6px;
    color: var(--text);
    font: inherit;
    font-size: 0.9rem;
    width: 100%;
    min-height: 120px;
    resize: vertical;
  }}
  #notes-text:focus {{ outline: none; border-color: var(--link); }}
  /* ── sheet status bar ── */
  #sheet-status-bar {{
    position: fixed;
    bottom: 10rem;
    right: 1.25rem;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.75rem 1rem;
    font-size: 0.85rem;
    z-index: 950;
    max-width: 300px;
  }}
</style>
</head>
<body>
<div id="offline-banner">⚠ API server offline — run <code>python api_server.py</code> to enable manual linking and GitHub push.</div>
<div id="toast"></div>
<!-- ── link modal ── -->
<div id="link-overlay" role="dialog" aria-modal="true" aria-labelledby="modal-title">
  <div id="link-modal">
    <h2 id="modal-title">Link Practice URL</h2>
    <p class="problem-name" id="modal-problem-name"></p>
    <input id="link-url" type="url" placeholder="https://leetcode.com/problems/…" autocomplete="off">
    <div class="modal-actions">
      <button class="btn-cancel" id="modal-cancel">Cancel</button>
      <button class="btn-save" id="modal-save">Save</button>
    </div>
  </div>
</div>
<!-- ── notes modal ── -->
<div id="notes-overlay" role="dialog" aria-modal="true" aria-labelledby="notes-title">
  <div id="notes-modal">
    <h2 id="notes-title">Notes</h2>
    <p class="problem-name" id="notes-problem-name"></p>
    <textarea id="notes-text" placeholder="Write your notes here…"></textarea>
    <div class="modal-actions">
      <button class="btn-cancel" id="notes-cancel">Cancel</button>
      <button class="btn-save" id="notes-save">Save Notes</button>
    </div>
  </div>
</div>
<!-- ── sheet status bar ── -->
<div id="sheet-status-bar"></div>
<!-- ── floating push panel ── -->
<div id="push-panel">
  <div id="push-status"></div>
  <button id="btn-push" title="Commit problems.json + problems.html and push to origin/main">
    🚀 Push to GitHub
  </button>
</div>
<header>
  <h1>Striver A2Z DSA Sheet</h1>
  <span class="meta">{total_problems} problems · {with_link} linked ({pct_link}%) · <span id="solved-count">0 solved</span> · {total_lectures} lectures · 18 steps · scraped {scraped_at}</span>
</header>
<main>
  <div class="controls">
    <input id="q" type="search" placeholder="Filter by title…" autocomplete="off" autofocus>
    <button class="chip filter-chip active" data-filter="all">All</button>
    <button class="chip filter-chip" data-filter="unsolved">Unsolved</button>
    <button class="chip diff-chip active" data-diff="all">All</button>
    <button class="chip diff-chip" data-diff="Easy">Easy</button>
    <button class="chip diff-chip" data-diff="Medium">Medium</button>
    <button class="chip diff-chip" data-diff="Hard">Hard</button>
  </div>
  {body_html}
</main>
<script>
(() => {{
  /* ── filter ── */
  const q = document.getElementById('q');
  const filterChips = document.querySelectorAll('.filter-chip');
  const diffChips = document.querySelectorAll('.diff-chip');
  let activeDiff = 'all';
  let activeFilter = 'all';

  const applyFilter = () => {{
    const term = q.value.trim().toLowerCase();
    const filterUnsolved = activeFilter === 'unsolved';
    document.querySelectorAll('tr.problem').forEach(tr => {{
      const title = tr.dataset.title;
      const diff = tr.dataset.diff;
      const isSolved = tr.classList.contains('is-solved');
      const titleOk = !term || title.includes(term);
      const diffOk = activeDiff === 'all' || diff === activeDiff;
      const filterOk = !filterUnsolved || !isSolved;
      tr.classList.toggle('hidden', !(titleOk && diffOk && filterOk));
    }});
    document.querySelectorAll('details.lecture').forEach(lec => {{
      const any = lec.querySelectorAll('tr.problem:not(.hidden)').length > 0;
      lec.classList.toggle('hidden', !any);
    }});
    document.querySelectorAll('details.step').forEach(step => {{
      const any = step.querySelectorAll('details.lecture:not(.hidden)').length > 0 ||
                  step.querySelectorAll('tr.problem:not(.hidden)').length > 0;
      step.classList.toggle('hidden', !any);
      if (any && term) step.open = true;
    }});
  }};

  q.addEventListener('input', applyFilter);
  filterChips.forEach(c => c.addEventListener('click', () => {{
    filterChips.forEach(x => x.classList.remove('active'));
    c.classList.add('active');
    activeFilter = c.dataset.filter;
    applyFilter();
  }}));
  diffChips.forEach(c => c.addEventListener('click', () => {{
    diffChips.forEach(x => x.classList.remove('active'));
    c.classList.add('active');
    activeDiff = c.dataset.diff;
    applyFilter();
  }}));

  /* ── solved checkboxes — persisted in localStorage ── */
  const SOLVED_KEY = 'striver_solved_pids';
  const UNSOLVED_KEY = 'striver_unsolved_pids';

  function loadIdSet(key) {{
    try {{ return new Set(JSON.parse(localStorage.getItem(key) || '[]').map(String)); }}
    catch {{ return new Set(); }}
  }}

  function saveIdSet(key, set) {{
    localStorage.setItem(key, JSON.stringify([...set]));
  }}

  function applySolvedState(tr, solved) {{
    tr.classList.toggle('is-solved', solved);
    const cb = tr.querySelector('.solved-cb');
    if (cb) cb.checked = solved;
  }}

  const solvedSet = loadIdSet(SOLVED_KEY);
  const unsolvedOverrides = loadIdSet(UNSOLVED_KEY);

  // Restore state on page load
  document.querySelectorAll('tr.problem').forEach(tr => {{
    const pid = tr.dataset.pid;
    if (!pid) return;
    const serverSolved = tr.dataset.solved === 'true';
    let isSolved = false;
    if (unsolvedOverrides.has(pid)) {{
      isSolved = false;
    }} else if (solvedSet.has(pid) || serverSolved) {{
      isSolved = true;
      solvedSet.add(pid);
    }}
    applySolvedState(tr, isSolved);
  }});
  saveIdSet(SOLVED_KEY, solvedSet);

  // Handle checkbox changes
  document.querySelectorAll('.solved-cb').forEach(cb => {{
    cb.addEventListener('change', async () => {{
      const pid = cb.dataset.pid;
      const solved = cb.checked;
      const tr = cb.closest('tr');
      applySolvedState(tr, solved);

      if (solved) {{
        solvedSet.add(pid);
        unsolvedOverrides.delete(pid);
      }} else {{
        solvedSet.delete(pid);
        if (tr.dataset.solved === 'true') unsolvedOverrides.add(pid);
      }}
      saveIdSet(SOLVED_KEY, solvedSet);
      saveIdSet(UNSOLVED_KEY, unsolvedOverrides);

      // Update section counts, completion status, and active filters
      updateSectionCompletion(tr);
      updateSolvedCount();
      updateStatusBar();
      applyFilter();

      // also sync to server when API is available
      if (apiOnline) {{
        try {{
          await fetch(API + '/api/solved', {{
            method: 'PATCH',
            headers: {{'Content-Type': 'application/json'}},
            body: JSON.stringify({{problem_id: parseInt(pid, 10), solved}})
          }});
        }} catch(_) {{}}
      }}
    }});
  }});

  /* ── update section progress counts & completion status ── */
  function updateLectureProgress(lec) {{
    const totalProblems = lec.querySelectorAll('input.solved-cb').length;
    const solvedProblems = lec.querySelectorAll('input.solved-cb:checked').length;
    const unsolvedProblems = totalProblems - solvedProblems;
    const isComplete = totalProblems > 0 && solvedProblems === totalProblems;
    lec.classList.toggle('complete', isComplete);
    lec.dataset.complete = isComplete ? 'true' : 'false';
    const progressEl = lec.querySelector(':scope > summary .lecture-progress');
    if (progressEl) {{
      progressEl.textContent = solvedProblems + '/' + totalProblems + ' solved · ' + unsolvedProblems + ' unsolved';
    }}
  }}

  function updateStepProgress(step) {{
    const totalProblems = step.querySelectorAll('input.solved-cb').length;
    const solvedProblems = step.querySelectorAll('input.solved-cb:checked').length;
    const unsolvedProblems = totalProblems - solvedProblems;
    const isComplete = totalProblems > 0 && solvedProblems === totalProblems;
    step.classList.toggle('complete', isComplete);
    step.dataset.complete = isComplete ? 'true' : 'false';
    const progressEl = step.querySelector(':scope > summary .step-progress');
    if (progressEl) {{
      progressEl.textContent = solvedProblems + '/' + totalProblems + ' solved';
    }}
    const countEl = step.querySelector(':scope > summary .step-count');
    if (countEl) {{
      countEl.textContent = unsolvedProblems + ' unsolved';
    }}
  }}

  function updateSectionCompletion(tr) {{
    const lectureDetails = tr.closest('details.lecture');
    if (lectureDetails) updateLectureProgress(lectureDetails);

    const stepDetails = tr.closest('details.step');
    if (stepDetails) updateStepProgress(stepDetails);
  }}

  // Initialize progress counts & completion status on page load
  function updateAllSectionCompletion() {{
    document.querySelectorAll('details.lecture').forEach(updateLectureProgress);
    document.querySelectorAll('details.step').forEach(updateStepProgress);
  }}
  updateAllSectionCompletion();

  /* update solved-counter in header if element exists */
  function updateSolvedCount() {{
    const el = document.getElementById('solved-count');
    const total = document.querySelectorAll('input.solved-cb').length;
    const solved = document.querySelectorAll('input.solved-cb:checked').length;
    if (el) el.textContent = solved + ' solved · ' + (total - solved) + ' unsolved';
  }}
  updateSolvedCount();

  /* ── notes modal ── */
  const notesOverlay = document.getElementById('notes-overlay');
  const notesName    = document.getElementById('notes-problem-name');
  const notesText    = document.getElementById('notes-text');
  const notesSaveBtn = document.getElementById('notes-save');
  const notesCancelBtn = document.getElementById('notes-cancel');
  let currentNotesPid = null;

  function openNotesModal(btn) {{
    currentNotesPid = parseInt(btn.dataset.pid, 10);
    const tr = btn.closest('tr');
    notesName.textContent = tr ? tr.dataset.fullTitle : '';
    notesText.value = localStorage.getItem('striver_notes_' + currentNotesPid) || '';
    notesOverlay.classList.add('open');
    notesText.focus();
  }}

  function closeNotesModal() {{
    notesOverlay.classList.remove('open');
    currentNotesPid = null;
  }}

  notesOverlay.addEventListener('click', e => {{ if (e.target === notesOverlay) closeNotesModal(); }});
  notesCancelBtn.addEventListener('click', closeNotesModal);
  document.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeNotesModal(); }});

  notesSaveBtn.addEventListener('click', () => {{
    if (currentNotesPid) {{
      localStorage.setItem('striver_notes_' + currentNotesPid, notesText.value);
      showToast('Notes saved');
    }}
    closeNotesModal();
  }});

  // wire up notes buttons
  document.querySelectorAll('.notes-btn').forEach(btn => {{
    btn.addEventListener('click', () => openNotesModal(btn));
  }});

  /* ── sheet status bar ── */
  const statusBar = document.getElementById('sheet-status-bar');
  function updateStatusBar() {{
    const stepProgresses = {{}};
    document.querySelectorAll('details.step').forEach(step => {{
      const stepNo = parseInt(step.dataset.stepNo) || 0;
      const total = step.querySelectorAll('input.solved-cb').length;
      const solved = step.querySelectorAll('input.solved-cb:checked').length;
      stepProgresses[stepNo] = {{ total, solved }};
    }});
    const totalSolved = Object.values(stepProgresses).reduce((sum, p) => sum + p.solved, 0);
    const totalAll = Object.values(stepProgresses).reduce((sum, p) => sum + p.total, 0);
    const overallPct = totalAll > 0 ? Math.round(100 * totalSolved / totalAll) : 0;

    const pctVal = {pct_link};
    const linkedCount = {with_link};
    const totalProblems = {total_problems};

    statusBar.innerHTML =
      '<div style="font-weight:600;margin-bottom:0.25rem;">Sheet Progress</div>' +
      '<div>Solved: <strong>' + totalSolved + '/' + totalAll + '</strong> (' + overallPct + '%)</div>' +
      '<div style="font-size:0.75rem;color:var(--muted);margin-top:0.25rem;">' +
        linkedCount + '/' + totalProblems + ' linked · ' + pctVal + '%</div>';
  }}

  // Initialize status bar
  updateStatusBar();

  /* ── API helpers ── */
  const API = 'http://127.0.0.1:5050';
  let apiOnline = false;

  async function checkApi() {{
    try {{
      const r = await fetch(API + '/api/health', {{signal: AbortSignal.timeout(1500)}});
      apiOnline = r.ok;
    }} catch {{
      apiOnline = false;
    }}
    document.getElementById('offline-banner').style.display = apiOnline ? 'none' : 'block';
  }}
  checkApi();
  setInterval(checkApi, 10000);

  /* ── toast ── */
  let toastTimer;
  function showToast(msg, type='success') {{
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.className = 'show ' + type;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.className = '', 3500);
  }}

  /* ── modal ── */
  const overlay  = document.getElementById('link-overlay');
  const modalName= document.getElementById('modal-problem-name');
  const urlInput = document.getElementById('link-url');
  const saveBtn  = document.getElementById('modal-save');
  const cancelBtn= document.getElementById('modal-cancel');
  let currentPid = null;
  let currentBtn = null;

  function openModal(btn) {{
    if (!apiOnline) {{ showToast('API server offline — run python api_server.py', 'error'); return; }}
    currentPid = parseInt(btn.dataset.pid, 10);
    currentBtn = btn;
    const tr = btn.closest('tr');
    modalName.textContent = tr ? tr.dataset.fullTitle : '';
    urlInput.value = btn.dataset.url || '';
    overlay.classList.add('open');
    urlInput.focus();
    urlInput.select();
  }}

  function closeModal() {{
    overlay.classList.remove('open');
    currentPid = null;
    currentBtn = null;
  }}

  overlay.addEventListener('click', e => {{ if (e.target === overlay) closeModal(); }});
  cancelBtn.addEventListener('click', closeModal);
  document.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeModal(); }});

  saveBtn.addEventListener('click', async () => {{
    const url = urlInput.value.trim();
    saveBtn.disabled = true;
    saveBtn.textContent = 'Saving…';
    try {{
      const r = await fetch(API + '/api/link', {{
        method: 'PATCH',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{problem_id: currentPid, url}})
      }});
      const data = await r.json();
      if (r.ok) {{
        // update button appearance inline
        currentBtn.dataset.url = url;
        currentBtn.textContent = url ? '✏ linked' : '🔗';
        currentBtn.classList.toggle('linked', !!url);
        // update title cell link inline without full reload
        const td = currentBtn.closest('tr').querySelector('td:nth-child(3)');
        if (td) {{
          const nameEl = td.querySelector('a, span.no-link');
          const name = nameEl ? nameEl.textContent : '';
          const existingNotesBtn = td.querySelector('.notes-btn');
          if (url) {{
            td.innerHTML = `<a href="${{url}}" target="_blank" rel="noopener">${{name}}</a> `;
          }} else {{
            td.innerHTML = `<span class="no-link">${{name}}</span><span class="no-link-tag">no external link</span> `;
          }}
          // re-append the link button
          const newBtn = document.createElement('button');
          newBtn.className = 'btn-link' + (url ? ' linked' : '');
          newBtn.dataset.pid = currentPid;
          newBtn.dataset.url = url;
          newBtn.title = 'Set / change practice URL';
          newBtn.textContent = url ? '✏ linked' : '🔗';
          newBtn.addEventListener('click', () => openModal(newBtn));
          td.appendChild(newBtn);
          if (existingNotesBtn) {{
            td.appendChild(document.createTextNode(' '));
            td.appendChild(existingNotesBtn);
          }}
        }}
        showToast(url ? '✓ URL saved — regenerated HTML' : '✓ URL cleared');
        closeModal();
        document.getElementById('push-status').textContent = 'Unsaved changes — push to deploy.';
      }} else {{
        showToast(data.error || 'Error saving', 'error');
      }}
    }} catch(e) {{
      showToast('Could not reach API server', 'error');
    }} finally {{
      saveBtn.disabled = false;
      saveBtn.textContent = 'Save';
    }}
  }});

  urlInput.addEventListener('keydown', e => {{ if (e.key === 'Enter') saveBtn.click(); }});

  // wire up all link buttons
  document.querySelectorAll('.btn-link').forEach(btn => {{
    btn.addEventListener('click', () => openModal(btn));
  }});

  /* ── push to GitHub ── */
  const pushBtn    = document.getElementById('btn-push');
  const pushStatus = document.getElementById('push-status');

  pushBtn.addEventListener('click', async () => {{
    if (!apiOnline) {{ showToast('API server offline', 'error'); return; }}
    pushBtn.disabled = true;
    pushBtn.textContent = '⏳ Pushing…';
    pushStatus.textContent = '';
    try {{
      const r = await fetch(API + '/api/push', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, body: '{{}}'}} );
      const data = await r.json();
      if (r.ok) {{
        showToast('✓ Pushed to origin/main — Vercel deploying…');
        pushStatus.textContent = 'Last push: ' + new Date().toLocaleTimeString();
      }} else {{
        showToast(data.error || 'Push failed', 'error');
        pushStatus.textContent = 'Push failed — check console';
        console.error(data.error);
      }}
    }} catch(e) {{
      showToast('Could not reach API server', 'error');
    }} finally {{
      pushBtn.disabled = false;
      pushBtn.textContent = '🚀 Push to GitHub';
    }}
  }});
}})();
</script>
</body>
</html>
"""


def _h(s: str | None) -> str:
    return html.escape(s) if s else ""


def _host(url: str) -> str:
    """Return a short host label like 'leetcode' or 'gfg' for the link."""
    if not url:
        return ""
    u = url.lower()
    if "leetcode.com" in u:
        return "LeetCode"
    if "geeksforgeeks.org" in u:
        return "GFG"
    if "naukri.com" in u or "codingninjas" in u:
        return "CN"
    if "hackerrank.com" in u:
        return "HackerRank"
    if "interviewbit.com" in u:
        return "InterviewBit"
    if "spoj.com" in u:
        return "SPOJ"
    return ""


def _primary_url(p: dict[str, Any]) -> str | None:
    """Practice URL only — never fall back to takeuforward article."""
    return p.get("practice_url")


def _row_html(idx: int, p: dict[str, Any], solved_pids: set) -> str:
    title = p.get("title") or ""
    diff = p.get("difficulty") or ""
    primary = _primary_url(p)
    host = _host(primary or "")
    if primary:
        title_link = f'<a href="{_h(primary)}" target="_blank" rel="noopener">{_h(title)}</a>'
    else:
        title_link = (
            f'<span class="no-link">{_h(title)}</span>'
            f'<span class="no-link-tag">no external link</span>'
        )

    extras: list[str] = []
    yt = p.get("youtube_url")
    if yt:
        extras.append(f'<a href="{_h(yt)}" target="_blank" rel="noopener">YT</a>')
    art = p.get("article_url")
    if art and art != primary:
        extras.append(f'<a href="{_h(art)}" target="_blank" rel="noopener">Article</a>')
    plus = p.get("plus_problem_url")
    if plus and plus != primary:
        extras.append(f'<a href="{_h(plus)}" target="_blank" rel="noopener">Plus</a>')

    diff_html = (
        f'<span class="diff-badge {diff.lower()}">{_h(diff)}</span>' if diff else ""
    )
    host_html = f'<span class="host">{host}</span>' if host else ""

    pid = p.get("id") or 0
    is_solved = str(pid) in solved_pids
    link_btn_class = "btn-link linked" if primary else "btn-link"
    link_btn_label = "\u270f linked" if primary else "\U0001f517"
    link_btn = (
        f'<button class="{link_btn_class}" data-pid="{pid}"'
        f' data-url="{_h(primary or "")}"'
        f' title="Set / change practice URL">'
        f'{link_btn_label}</button>'
    )

    notes_btn = (
        f'<button class="btn-link notes-btn" data-pid="{pid}"'
        f' title="Add / edit notes">📝</button>'
    )

    solved_cb = (
        f'<input type="checkbox" class="solved-cb" data-pid="{pid}"'
        f' title="Mark as solved" aria-label="Solved"'
        + (' checked' if is_solved else '') + '>'
    )

    row_cls = "problem is-solved" if is_solved else "problem"
    return (
        f'<tr class="{row_cls}" data-title="{_h(title.lower())}"'
        f' data-pid="{pid}"'
        f' data-diff="{_h(diff)}" data-full-title="{_h(title)}"'
        + (' data-solved="true"' if is_solved else '') + '>'
        f'<td class="solved-col">{solved_cb}</td>'
        f'<td class="idx-col">{idx}</td>'
        f"<td>{title_link}{host_html} {link_btn} {notes_btn}</td>"
        f'<td class="extras">{" ".join(extras)}</td>'
        f'<td class="diff">{diff_html}</td>'
        f"</tr>"
    )


def _lecture_html(lec: dict[str, Any], solved_pids: set) -> str:
    problems = lec.get("problems") or []
    rows = "".join(
        _row_html(i, p, solved_pids) for i, p in enumerate(problems, start=1)
    )
    lecture_no = lec.get('lecture_no', 0)
    lecture_title = _h(lec.get('lecture_title') or '')
    n_problems = len(problems)
    n_solved = sum(1 for p in problems if str(p.get('id', '')) in solved_pids)
    n_unsolved = n_problems - n_solved
    is_complete = n_problems > 0 and n_solved == n_problems
    lec_cls = "lecture complete" if is_complete else "lecture"
    return (
        f'<details class="{lec_cls}" data-lecture-no="{lecture_no}"'
        + (' data-complete="true"' if is_complete else '') + ' open>'
        f"<summary>"
        f'<span class="lecture-lecture">Lecture {lecture_no} · {lecture_title}</span>'
        f'<span class="lecture-progress">{n_solved}/{n_problems} solved · {n_unsolved} unsolved</span>'
        f"</summary>"
        f'<div class="lecture-content">'
        f"<table>{rows}</table>"
        f"</div>"
        f"</details>"
    )


def _step_html(step: dict[str, Any], solved_pids: set) -> str:
    lectures = step.get("lectures") or []
    lectures_html = "".join(_lecture_html(l, solved_pids) for l in lectures)
    n_problems = sum(len(l.get("problems") or []) for l in lectures)
    n_solved = sum(
        1 for l in lectures for p in (l.get("problems") or []) if str(p.get('id', '')) in solved_pids
    )
    n_unsolved = n_problems - n_solved
    is_complete = n_problems > 0 and n_solved == n_problems
    step_no = step.get('step_no', 0)
    step_title = _h(step.get('step_title') or '')
    step_cls = "step complete" if is_complete else "step"
    return (
        f'<details class="{step_cls}" open data-step-no="{step_no}"'
        + (' data-complete="true"' if is_complete else '') + '>'
        f"<summary>"
        f"<span>Step {step_no} · {step_title}</span>"
        f'<span class="step-meta">'
        f'<span class="step-progress">{n_solved}/{n_problems} solved</span>'
        f'<span class="step-count">{n_unsolved} unsolved</span>'
        f'<span class="step-complete">✓ Complete</span>'
        f"</span>"
        f"</summary>"
        f"{lectures_html}"
        f"</details>"
    )


def load_progress(progress_path: Path) -> set:
    """Load solved problem IDs from progress.json."""
    if not progress_path.exists():
        return set()
    try:
        data = json.loads(progress_path.read_text(encoding="utf-8"))
        return {str(pid) for pid, entry in data.items() if entry.get("status") == "solved"}
    except Exception:
        return set()


def build(problems_path: Path, progress_path: Path = DEFAULT_PROGRESS) -> str:
    data = json.loads(problems_path.read_text(encoding="utf-8"))
    solved_pids = load_progress(progress_path)
    body = "".join(_step_html(s, solved_pids) for s in data["steps"])
    total = data["totals"]["problems"]
    with_link = sum(
        1
        for s in data["steps"]
        for l in s["lectures"]
        for p in l["problems"]
        if p.get("practice_url")
    )
    pct = round(100.0 * with_link / total, 1) if total else 0.0
    return PAGE_TEMPLATE.format(
        total_problems=total,
        total_lectures=data["totals"]["lectures"],
        with_link=with_link,
        pct_link=pct,
        scraped_at=_h(data.get("scraped_at", "")),
        body_html=body,
    )


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--problems",
        type=Path,
        default=DEFAULT_PROBLEMS,
        help=f"problems JSON path (default: {DEFAULT_PROBLEMS.name})",
    )
    p.add_argument(
        "--progress",
        type=Path,
        default=DEFAULT_PROGRESS,
        help=f"progress JSON path (default: {DEFAULT_PROGRESS.name})",
    )
    p.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"output HTML path (default: {DEFAULT_OUTPUT.name})",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if not args.problems.exists():
        print(
            f"! {args.problems} not found — run scrape_takeuforward.py first",
            file=sys.stderr,
        )
        return 1
    page = build(args.problems, args.progress)
    args.output.write_text(page, encoding="utf-8")
    print(f"· wrote {args.output} ({len(page):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())