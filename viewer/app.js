(() => {
  /* ── helpers ── */
  const API = 'http://127.0.0.1:5050';
  const SOLVED_KEY = 'striver_solved_pids';
  let apiOnline = false;
  let serverHydrated = false;

  function isSafeHttpUrl(raw) {
    if (!raw) return true;
    try {
      const parsed = new URL(raw);
      return (parsed.protocol === 'http:' || parsed.protocol === 'https:') && Boolean(parsed.hostname);
    } catch {
      return false;
    }
  }

  function hostLabel(url) {
    if (!url) return '';
    const u = url.toLowerCase();
    if (u.includes('leetcode.com')) return 'LeetCode';
    if (u.includes('geeksforgeeks.org')) return 'GFG';
    if (u.includes('naukri.com') || u.includes('codingninjas')) return 'CN';
    if (u.includes('hackerrank.com')) return 'HackerRank';
    if (u.includes('interviewbit.com')) return 'InterviewBit';
    if (u.includes('spoj.com')) return 'SPOJ';
    return '';
  }

  function loadStoredSolved() {
    try {
      const raw = localStorage.getItem(SOLVED_KEY);
      if (raw === null) return null;
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return new Set();
      return new Set(parsed.map(String));
    } catch {
      return new Set();
    }
  }

  function saveStoredSolved(set) {
    try {
      localStorage.setItem(SOLVED_KEY, JSON.stringify([...set]));
      return true;
    } catch {
      showToast('Could not save progress to browser storage', 'error');
      return false;
    }
  }

  /* ── toast ── */
  let toastTimer;
  function showToast(msg, type = 'success') {
    const t = document.getElementById('toast');
    if (!t) return;
    t.textContent = msg;
    t.className = 'show ' + type;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.className = ''; }, 3500);
  }

  /* ── filter ── */
  const q = document.getElementById('q');
  const filterChips = document.querySelectorAll('.filter-chip');
  const diffChips = document.querySelectorAll('.diff-chip');
  let activeDiff = 'all';
  let activeFilter = 'all';

  const applyFilter = ({ expandMatches = false } = {}) => {
    const term = q.value.trim().toLowerCase();
    const filterUnsolved = activeFilter === 'unsolved';
    document.querySelectorAll('tr.problem').forEach(tr => {
      const title = tr.dataset.title || '';
      const diff = tr.dataset.diff || '';
      const cb = tr.querySelector('input.solved-cb');
      const isSolved = cb ? cb.checked : tr.classList.contains('is-solved');
      const titleOk = !term || title.includes(term);
      const diffOk = activeDiff === 'all' || diff === activeDiff;
      const filterOk = !filterUnsolved || !isSolved;
      tr.classList.toggle('hidden', !(titleOk && diffOk && filterOk));
    });
    document.querySelectorAll('details.lecture').forEach(lec => {
      const any = lec.querySelectorAll('tr.problem:not(.hidden)').length > 0;
      lec.classList.toggle('hidden', !any);
    });
    document.querySelectorAll('details.step').forEach(step => {
      const any = step.querySelectorAll('details.lecture:not(.hidden)').length > 0;
      step.classList.toggle('hidden', !any);
      if (expandMatches && any && term) step.open = true;
    });
  };

  q.addEventListener('input', () => applyFilter({ expandMatches: true }));
  filterChips.forEach(c => c.addEventListener('click', () => {
    filterChips.forEach(x => x.classList.remove('active'));
    c.classList.add('active');
    activeFilter = c.dataset.filter;
    applyFilter();
  }));
  diffChips.forEach(c => c.addEventListener('click', () => {
    diffChips.forEach(x => x.classList.remove('active'));
    c.classList.add('active');
    activeDiff = c.dataset.diff;
    applyFilter();
  }));

  /* ── progress calculation ── */
  function computeProgress(container) {
    const total = container.querySelectorAll('input.solved-cb').length;
    const solved = container.querySelectorAll('input.solved-cb:checked').length;
    const unsolved = total - solved;
    const isComplete = total > 0 && solved === total;
    return { total, solved, unsolved, isComplete };
  }

  function updateLectureProgress(lec) {
    const { total, solved, unsolved, isComplete } = computeProgress(lec);
    lec.classList.toggle('complete', isComplete);
    const progressEl = lec.querySelector(':scope > summary .lecture-progress');
    if (progressEl) {
      progressEl.textContent = solved + '/' + total + ' solved · ' + unsolved + ' unsolved';
    }
  }

  function updateStepProgress(step) {
    const { total, solved, unsolved, isComplete } = computeProgress(step);
    step.classList.toggle('complete', isComplete);
    const progressEl = step.querySelector(':scope > summary .step-progress');
    if (progressEl) {
      progressEl.textContent = solved + '/' + total + ' solved';
    }
    const countEl = step.querySelector(':scope > summary .step-count');
    if (countEl) {
      countEl.textContent = unsolved + ' unsolved';
    }
  }

  function updateSectionCompletion(tr) {
    const lectureDetails = tr.closest('details.lecture');
    if (lectureDetails) updateLectureProgress(lectureDetails);
    const stepDetails = tr.closest('details.step');
    if (stepDetails) updateStepProgress(stepDetails);
  }

  function updateSolvedCount() {
    const el = document.getElementById('solved-count');
    if (!el) return;
    const { total, solved, unsolved } = computeProgress(document);
    el.textContent = solved + ' solved · ' + unsolved + ' unsolved';
  }

  const statusBar = document.getElementById('sheet-status-bar');
  function updateStatusBar() {
    if (!statusBar) return;
    const { total, solved } = computeProgress(document);
    const overallPct = total > 0 ? Math.round(100 * solved / total) : 0;
    const linkedCount = document.body.dataset.withLink || '0';
    const totalProblems = document.body.dataset.totalProblems || String(total);
    const pctVal = document.body.dataset.pctLink || '0';

    statusBar.innerHTML =
      '<div style="font-weight:600;margin-bottom:0.25rem;">Sheet Progress</div>' +
      '<div>Solved: <strong>' + solved + '/' + total + '</strong> (' + overallPct + '%)</div>' +
      '<div style="font-size:0.75rem;color:var(--muted);margin-top:0.25rem;">' +
        linkedCount + '/' + totalProblems + ' linked · ' + pctVal + '%</div>';
  }

  function updateAllProgress() {
    document.querySelectorAll('details.lecture').forEach(updateLectureProgress);
    document.querySelectorAll('details.step').forEach(updateStepProgress);
    updateSolvedCount();
    updateStatusBar();
  }

  /* ── solved state management ── */
  function applySolvedState(tr, solved) {
    tr.classList.toggle('is-solved', solved);
    const cb = tr.querySelector('input.solved-cb');
    if (cb) cb.checked = solved;
  }

  function applySolvedSetToDom(set) {
    document.querySelectorAll('tr.problem').forEach(tr => {
      const pid = tr.dataset.pid;
      applySolvedState(tr, Boolean(pid && set.has(pid)));
    });
    updateAllProgress();
    applyFilter();
  }

  // Initial load: use localStorage if initialized; otherwise seed from any static data-solved attrs.
  let solvedSet = loadStoredSolved();
  if (solvedSet === null) {
    solvedSet = new Set();
    document.querySelectorAll('tr.problem').forEach(tr => {
      if (tr.dataset.pid && tr.dataset.solved === 'true') {
        solvedSet.add(tr.dataset.pid);
      }
    });
    if (solvedSet.size > 0) saveStoredSolved(solvedSet);
  }
  applySolvedSetToDom(solvedSet);

  // Wire up checkbox changes
  document.querySelectorAll('input.solved-cb').forEach(cb => {
    cb.addEventListener('change', async () => {
      const pid = cb.dataset.pid;
      const solved = cb.checked;
      const tr = cb.closest('tr');
      if (!pid || !tr) return;

      const prevSolved = !solved;
      applySolvedState(tr, solved);
      if (solved) solvedSet.add(pid);
      else solvedSet.delete(pid);
      saveStoredSolved(solvedSet);

      updateSectionCompletion(tr);
      updateSolvedCount();
      updateStatusBar();
      if (activeFilter === 'unsolved') applyFilter();

      if (apiOnline) {
        try {
          const r = await fetch(API + '/api/solved', {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ problem_id: parseInt(pid, 10), solved }),
          });
          if (!r.ok) {
            let errMsg = 'Failed to save progress';
            try {
              const data = await r.json();
              if (data && data.error) errMsg = data.error;
            } catch {}
            throw new Error(errMsg);
          }
        } catch (err) {
          // Roll back UI + localStorage on server sync failure
          applySolvedState(tr, prevSolved);
          if (prevSolved) solvedSet.add(pid);
          else solvedSet.delete(pid);
          saveStoredSolved(solvedSet);
          updateSectionCompletion(tr);
          updateSolvedCount();
          updateStatusBar();
          if (activeFilter === 'unsolved') applyFilter();
          showToast(err && err.message ? err.message : 'Failed to sync progress', 'error');
        }
      }
    });
  });

  /* ── notes modal ── */
  const notesOverlay = document.getElementById('notes-overlay');
  const notesName = document.getElementById('notes-problem-name');
  const notesText = document.getElementById('notes-text');
  const notesSaveBtn = document.getElementById('notes-save');
  const notesCancelBtn = document.getElementById('notes-cancel');
  let currentNotesPid = null;

  function openNotesModal(btn) {
    currentNotesPid = parseInt(btn.dataset.pid, 10);
    const tr = btn.closest('tr');
    notesName.textContent = tr ? tr.dataset.fullTitle : '';
    try {
      notesText.value = localStorage.getItem('striver_notes_' + currentNotesPid) || '';
    } catch {
      notesText.value = '';
    }
    notesOverlay.classList.add('open');
    notesText.focus();
  }

  function closeNotesModal() {
    notesOverlay.classList.remove('open');
    currentNotesPid = null;
  }

  notesOverlay.addEventListener('click', e => { if (e.target === notesOverlay) closeNotesModal(); });
  notesCancelBtn.addEventListener('click', closeNotesModal);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeNotesModal(); });

  notesSaveBtn.addEventListener('click', () => {
    if (currentNotesPid) {
      try {
        localStorage.setItem('striver_notes_' + currentNotesPid, notesText.value);
        showToast('Notes saved');
      } catch {
        showToast('Could not save notes to browser storage', 'error');
      }
    }
    closeNotesModal();
  });

  document.querySelectorAll('.notes-btn').forEach(btn => {
    btn.addEventListener('click', () => openNotesModal(btn));
  });

  /* ── API health + live progress hydration ── */
  async function hydrateFromServer() {
    try {
      const r = await fetch(API + '/api/progress', { signal: AbortSignal.timeout(2000) });
      if (!r.ok) return;
      const data = await r.json();
      if (!data || typeof data !== 'object') return;
      const serverSet = new Set();
      for (const [pid, entry] of Object.entries(data)) {
        if (entry && entry.status === 'solved') serverSet.add(String(pid));
        if (entry && typeof entry.notes === 'string' && entry.notes.length > 0) {
          try { localStorage.setItem('striver_notes_' + pid, entry.notes); } catch {}
        }
      }
      solvedSet = serverSet;
      saveStoredSolved(solvedSet);
      applySolvedSetToDom(solvedSet);
      serverHydrated = true;
    } catch {}
  }

  async function checkApi() {
    try {
      const r = await fetch(API + '/api/health', { signal: AbortSignal.timeout(1500) });
      apiOnline = r.ok;
    } catch {
      apiOnline = false;
    }
    const banner = document.getElementById('offline-banner');
    if (banner) banner.style.display = apiOnline ? 'none' : 'block';
    if (apiOnline && !serverHydrated) {
      await hydrateFromServer();
    }
  }
  checkApi();
  setInterval(checkApi, 10000);

  /* ── link modal (safe DOM updates, no innerHTML XSS) ── */
  const overlay = document.getElementById('link-overlay');
  const modalName = document.getElementById('modal-problem-name');
  const urlInput = document.getElementById('link-url');
  const saveBtn = document.getElementById('modal-save');
  const cancelBtn = document.getElementById('modal-cancel');
  let currentPid = null;
  let currentBtn = null;

  function openModal(btn) {
    if (!apiOnline) { showToast('API server offline — run python api_server.py', 'error'); return; }
    currentPid = parseInt(btn.dataset.pid, 10);
    currentBtn = btn;
    const tr = btn.closest('tr');
    modalName.textContent = tr ? tr.dataset.fullTitle : '';
    urlInput.value = btn.dataset.url || '';
    overlay.classList.add('open');
    urlInput.focus();
    urlInput.select();
  }

  function closeModal() {
    overlay.classList.remove('open');
    currentPid = null;
    currentBtn = null;
  }

  function updateTitleCellSafely(tr, btn, url) {
    const td = tr ? tr.querySelector('td.title-col') : null;
    if (!td) return;
    const titleText = tr.dataset.fullTitle || '';
    const notesBtn = td.querySelector('.notes-btn');

    // Update existing button in place
    btn.dataset.url = url;
    btn.textContent = url ? '✏ linked' : '🔗';
    btn.classList.toggle('linked', Boolean(url));

    // Rebuild cell children purely via DOM APIs (zero innerHTML)
    const nodes = [];
    if (url) {
      const a = document.createElement('a');
      a.href = url;
      a.target = '_blank';
      a.rel = 'noopener';
      a.textContent = titleText;
      nodes.push(a);
      const hLabel = hostLabel(url);
      if (hLabel) {
        const hostSpan = document.createElement('span');
        hostSpan.className = 'host';
        hostSpan.textContent = hLabel;
        nodes.push(hostSpan);
      }
    } else {
      const span = document.createElement('span');
      span.className = 'no-link';
      span.textContent = titleText;
      nodes.push(span);
      const tag = document.createElement('span');
      tag.className = 'no-link-tag';
      tag.textContent = 'no external link';
      nodes.push(tag);
    }
    nodes.push(document.createTextNode(' '));
    nodes.push(btn);
    if (notesBtn) {
      nodes.push(document.createTextNode(' '));
      nodes.push(notesBtn);
    }

    while (td.firstChild) td.removeChild(td.firstChild);
    nodes.forEach(n => td.appendChild(n));
  }

  overlay.addEventListener('click', e => { if (e.target === overlay) closeModal(); });
  cancelBtn.addEventListener('click', closeModal);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

  saveBtn.addEventListener('click', async () => {
    const url = urlInput.value.trim();
    if (!isSafeHttpUrl(url)) {
      showToast('URL must start with http:// or https://', 'error');
      return;
    }
    saveBtn.disabled = true;
    saveBtn.textContent = 'Saving…';
    try {
      const r = await fetch(API + '/api/link', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ problem_id: currentPid, url }),
      });
      const data = await r.json();
      if (r.ok) {
        const tr = currentBtn ? currentBtn.closest('tr') : null;
        updateTitleCellSafely(tr, currentBtn, url);
        showToast(url ? '✓ URL saved — regenerated HTML' : '✓ URL cleared');
        closeModal();
        const pushStatus = document.getElementById('push-status');
        if (pushStatus) pushStatus.textContent = 'Unsaved changes — push to deploy.';
      } else {
        showToast((data && data.error) || 'Error saving', 'error');
      }
    } catch {
      showToast('Could not reach API server', 'error');
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = 'Save';
    }
  });

  urlInput.addEventListener('keydown', e => { if (e.key === 'Enter') saveBtn.click(); });

  document.querySelectorAll('.btn-link:not(.notes-btn)').forEach(btn => {
    btn.addEventListener('click', () => openModal(btn));
  });

  /* ── push to GitHub ── */
  const pushBtn = document.getElementById('btn-push');
  const pushStatus = document.getElementById('push-status');

  pushBtn.addEventListener('click', async () => {
    if (!apiOnline) { showToast('API server offline', 'error'); return; }
    pushBtn.disabled = true;
    pushBtn.textContent = '⏳ Pushing…';
    pushStatus.textContent = '';
    try {
      const r = await fetch(API + '/api/push', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: '{}',
      });
      const data = await r.json();
      if (r.ok) {
        showToast('✓ Pushed to origin/main — Vercel deploying…');
        pushStatus.textContent = 'Last push: ' + new Date().toLocaleTimeString();
      } else {
        showToast((data && data.error) || 'Push failed', 'error');
        pushStatus.textContent = 'Push failed — check console';
        console.error(data && data.error);
      }
    } catch {
      showToast('Could not reach API server', 'error');
    } finally {
      pushBtn.disabled = false;
      pushBtn.textContent = '🚀 Push to GitHub';
    }
  });
})();
