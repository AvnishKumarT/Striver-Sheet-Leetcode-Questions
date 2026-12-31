(() => {
  /* ── helpers ── */
  const API = 'http://127.0.0.1:5050';
  const SOLVED_KEY = 'striver_solved_pids';
  const UNSOLVED_KEY = 'striver_unsolved_pids';
  let apiOnline = false;
  let apiFeatures = new Set();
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

  function loadIdSet(key) {
    try {
      const raw = localStorage.getItem(key);
      if (raw === null) return null;
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return new Set();
      return new Set(parsed.map(String));
    } catch {
      return new Set();
    }
  }

  function saveIdSet(key, set) {
    try {
      localStorage.setItem(key, JSON.stringify([...set]));
      return true;
    } catch {
      showToast('Could not save progress to browser storage', 'error');
      return false;
    }
  }

  function loadStoredSolved() {
    return loadIdSet(SOLVED_KEY);
  }

  function saveStoredSolved(set) {
    return saveIdSet(SOLVED_KEY, set);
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

  /* ── filter & expand/collapse all ── */
  const q = document.getElementById('q');
  const filterChips = document.querySelectorAll('.filter-chip');
  const diffChips = document.querySelectorAll('.diff-chip');
  const notesFilterBtn = document.getElementById('btn-notes-filter');
  const emptyState = document.getElementById('empty-state');
  const toggleAllBtn = document.getElementById('btn-toggle-all');
  let activeDiff = 'all';
  let activeFilter = 'all';
  let onlyWithNotes = false;

  const NOTES_PREFIX = 'striver_notes_';

  function getStoredNote(pid) {
    try {
      const val = localStorage.getItem(NOTES_PREFIX + pid);
      if (val !== null) return val;
    } catch {}
    const tr = document.querySelector('tr.problem[data-pid="' + pid + '"]');
    return tr && tr.dataset.notes ? tr.dataset.notes : '';
  }

  function setStoredNote(pid, text) {
    try {
      if (text.trim()) localStorage.setItem(NOTES_PREFIX + pid, text);
      else localStorage.removeItem(NOTES_PREFIX + pid);
      return true;
    } catch {
      showToast('Could not save notes to browser storage', 'error');
      return false;
    }
  }

  function hasNoteForRow(tr) {
    const pid = tr.dataset.pid;
    return Boolean(pid && getStoredNote(pid).trim().length > 0);
  }

  const applyFilter = ({ expandMatches = false } = {}) => {
    const term = q.value.trim().toLowerCase();
    let visibleCount = 0;

    document.querySelectorAll('tr.problem').forEach(tr => {
      const title = tr.dataset.title || '';
      const diff = tr.dataset.diff || '';
      const cb = tr.querySelector('input.solved-cb');
      const isSolved = cb ? cb.checked : tr.classList.contains('is-solved');
      const titleOk = !term || title.includes(term);
      const diffOk = activeDiff === 'all' || diff === activeDiff;
      const filterOk =
        activeFilter === 'all' ||
        (activeFilter === 'solved' && isSolved) ||
        (activeFilter === 'unsolved' && !isSolved);
      const notesOk = !onlyWithNotes || hasNoteForRow(tr);
      const visible = titleOk && diffOk && filterOk && notesOk;
      tr.classList.toggle('hidden', !visible);
      const next = tr.nextElementSibling;
      if (next && next.classList.contains('notes-row')) {
        next.classList.toggle('hidden', !visible);
      }
      if (visible) visibleCount += 1;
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

    if (emptyState) emptyState.classList.toggle('show', visibleCount === 0);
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
  if (notesFilterBtn) {
    notesFilterBtn.addEventListener('click', () => {
      onlyWithNotes = !onlyWithNotes;
      notesFilterBtn.classList.toggle('active', onlyWithNotes);
      notesFilterBtn.setAttribute('aria-pressed', String(onlyWithNotes));
      applyFilter();
    });
  }

  if (toggleAllBtn) {
    toggleAllBtn.addEventListener('click', () => {
      const steps = [...document.querySelectorAll('details.step:not(.hidden)')];
      const anyOpen = steps.some(s => s.open);
      const targetOpen = !anyOpen;
      steps.forEach(s => { s.open = targetOpen; });
      document.querySelectorAll('details.lecture:not(.hidden)').forEach(l => { l.open = targetOpen; });
      toggleAllBtn.textContent = targetOpen ? 'Collapse All' : 'Expand All';
    });
  }

  /* ── progress calculation & visual bars ── */
  function computeProgress(container) {
    const total = container.querySelectorAll('input.solved-cb').length;
    const solved = container.querySelectorAll('input.solved-cb:checked').length;
    const unsolved = total - solved;
    const pct = total > 0 ? Math.round((1000 * solved) / total) / 10 : 0;
    const isComplete = total > 0 && solved === total;
    return { total, solved, unsolved, pct, isComplete };
  }

  function updateLectureProgress(lec) {
    const { total, solved, unsolved, pct, isComplete } = computeProgress(lec);
    lec.classList.toggle('complete', isComplete);
    const progressEl = lec.querySelector(':scope > summary .lecture-progress');
    if (progressEl) {
      progressEl.textContent = solved + '/' + total + ' solved · ' + unsolved + ' left';
    }
    const barFill = lec.querySelector(':scope > summary .lecture-bar-fill');
    if (barFill) {
      barFill.style.width = pct + '%';
    }
  }

  function updateStepProgress(step) {
    const { total, solved, unsolved, pct, isComplete } = computeProgress(step);
    step.classList.toggle('complete', isComplete);
    const progressEl = step.querySelector(':scope > summary .step-progress');
    if (progressEl) {
      progressEl.textContent = solved + '/' + total + ' solved';
    }
    const countEl = step.querySelector(':scope > summary .step-count');
    if (countEl) {
      countEl.textContent = unsolved + ' left';
    }
    const barFill = step.querySelector(':scope > summary .step-bar-fill');
    if (barFill) {
      barFill.style.width = pct + '%';
    }
  }

  function updateSectionCompletion(tr) {
    const lectureDetails = tr.closest('details.lecture');
    if (lectureDetails) updateLectureProgress(lectureDetails);
    const stepDetails = tr.closest('details.step');
    if (stepDetails) updateStepProgress(stepDetails);
  }

  function updateSheetDashboard() {
    const { total, solved, unsolved, pct } = computeProgress(document);
    const solvedEl = document.getElementById('solved-count');
    if (solvedEl) solvedEl.textContent = solved + ' / ' + total + ' solved';
    const leftEl = document.getElementById('sheet-left-count');
    if (leftEl) leftEl.textContent = unsolved + ' left';
    const pctEl = document.getElementById('sheet-pct');
    if (pctEl) pctEl.textContent = pct.toFixed(1) + '%';
    const barFill = document.getElementById('sheet-bar-fill');
    if (barFill) barFill.style.width = pct + '%';
    const progressBar = document.getElementById('sheet-progressbar');
    if (progressBar) progressBar.setAttribute('aria-valuenow', String(solved));

    // Easy / Medium / Hard breakdown
    const diffs = { Easy: [0, 0], Medium: [0, 0], Hard: [0, 0] };
    document.querySelectorAll('tr.problem').forEach(tr => {
      const d = tr.dataset.diff;
      if (!diffs[d]) return;
      diffs[d][1] += 1;
      const cb = tr.querySelector('input.solved-cb');
      if (cb && cb.checked) diffs[d][0] += 1;
    });
    const easyEl = document.getElementById('diff-easy-stat');
    if (easyEl) easyEl.textContent = diffs.Easy[0] + '/' + diffs.Easy[1];
    const medEl = document.getElementById('diff-medium-stat');
    if (medEl) medEl.textContent = diffs.Medium[0] + '/' + diffs.Medium[1];
    const hardEl = document.getElementById('diff-hard-stat');
    if (hardEl) hardEl.textContent = diffs.Hard[0] + '/' + diffs.Hard[1];
  }

  function updateAllProgress() {
    document.querySelectorAll('details.lecture').forEach(updateLectureProgress);
    document.querySelectorAll('details.step').forEach(updateStepProgress);
    updateSheetDashboard();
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

  // Initial load: merge browser localStorage with baked solved attributes
  // (respecting explicit user unchecks in UNSOLVED_KEY, pruning stale overrides).
  let solvedSet = loadStoredSolved() || new Set();
  let unsolvedOverrides = loadIdSet(UNSOLVED_KEY) || new Set();
  document.querySelectorAll('tr.problem').forEach(tr => {
    const pid = tr.dataset.pid;
    if (!pid) return;
    const serverSolved = tr.dataset.solved === 'true';
    if (!serverSolved) {
      unsolvedOverrides.delete(pid);
    } else if (!unsolvedOverrides.has(pid)) {
      solvedSet.add(pid);
    }
  });
  saveStoredSolved(solvedSet);
  saveIdSet(UNSOLVED_KEY, unsolvedOverrides);
  applySolvedSetToDom(solvedSet);

  // Wire up checkbox changes
  document.querySelectorAll('input.solved-cb').forEach(cb => {
    cb.addEventListener('change', async () => {
      const pid = cb.dataset.pid;
      const solved = cb.checked;
      const tr = cb.closest('tr');
      if (!pid || !tr) return;

      const prevSolved = !solved;
      const hadOverride = unsolvedOverrides.has(pid);
      applySolvedState(tr, solved);
      if (solved) {
        solvedSet.add(pid);
        unsolvedOverrides.delete(pid);
      } else {
        solvedSet.delete(pid);
        if (tr.dataset.solved === 'true') unsolvedOverrides.add(pid);
      }
      saveStoredSolved(solvedSet);
      saveIdSet(UNSOLVED_KEY, unsolvedOverrides);

      updateSectionCompletion(tr);
      updateSheetDashboard();
      if (activeFilter !== 'all') applyFilter();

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
          tr.dataset.solved = solved ? 'true' : 'false';
          if (!solved) {
            unsolvedOverrides.delete(pid);
            saveIdSet(UNSOLVED_KEY, unsolvedOverrides);
          }
        } catch (err) {
          applySolvedState(tr, prevSolved);
          if (prevSolved) solvedSet.add(pid);
          else solvedSet.delete(pid);
          if (hadOverride) unsolvedOverrides.add(pid);
          else unsolvedOverrides.delete(pid);
          saveStoredSolved(solvedSet);
          saveIdSet(UNSOLVED_KEY, unsolvedOverrides);
          updateSectionCompletion(tr);
          updateSheetDashboard();
          if (activeFilter !== 'all') applyFilter();
          showToast(err && err.message ? err.message : 'Failed to sync progress', 'error');
        }
      }
    });
  });

  /* ── inline per-question notes drawer ── */
  function updateNoteIndicator(tr) {
    const pid = tr.dataset.pid;
    const btn = tr.querySelector('.notes-btn');
    if (!pid || !btn) return;
    const note = getStoredNote(pid);
    const hasNote = note.trim().length > 0;
    btn.classList.toggle('has-notes', hasNote);
    btn.textContent = hasNote ? '📝 Notes' : '📝';
    const preview = hasNote ? note.trim().split('\n')[0].slice(0, 80) : 'Add notes';
    btn.title = preview;
  }

  function refreshAllNoteIndicators() {
    let count = 0;
    document.querySelectorAll('tr.problem').forEach(tr => {
      updateNoteIndicator(tr);
      if (hasNoteForRow(tr)) count += 1;
    });
    if (notesFilterBtn) {
      notesFilterBtn.textContent = '📝 Notes (' + count + ')';
    }
  }

  function closeInlineNotes(tr) {
    const next = tr.nextElementSibling;
    if (next && next.classList.contains('notes-row')) {
      next.parentNode.removeChild(next);
    }
    const btn = tr.querySelector('.notes-btn');
    if (btn) btn.setAttribute('aria-expanded', 'false');
  }

  async function persistNote(pid, text, tr, statusEl, saveBtnEl) {
    const savedLocally = setStoredNote(pid, text);
    tr.dataset.notes = text;
    updateNoteIndicator(tr);
    refreshAllNoteIndicators();
    if (onlyWithNotes) applyFilter();

    if (apiOnline) {
      if (apiFeatures.size > 0 && !apiFeatures.has('notes')) {
        if (statusEl) {
          statusEl.textContent = 'Saved in browser (restart api_server.py for file sync)';
          statusEl.className = 'notes-drawer-status saved';
        }
        showToast('✓ Saved in browser — restart python api_server.py to sync to progress.json');
        return;
      }
      if (saveBtnEl) saveBtnEl.disabled = true;
      try {
        const r = await fetch(API + '/api/notes', {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ problem_id: parseInt(pid, 10), notes: text }),
        });
        if (r.status === 404) {
          if (statusEl) {
            statusEl.textContent = 'Saved in browser (restart api_server.py for file sync)';
            statusEl.className = 'notes-drawer-status saved';
          }
          showToast('✓ Saved in browser — restart python api_server.py to sync to progress.json');
          return;
        }
        if (!r.ok) {
          let errMsg = 'Saved locally, but server sync failed';
          try {
            const data = await r.json();
            if (data && data.error) errMsg = data.error;
          } catch {}
          throw new Error(errMsg);
        }
        if (statusEl) {
          statusEl.textContent = text.trim() ? 'Saved & synced to progress.json' : 'Cleared & synced';
          statusEl.className = 'notes-drawer-status saved';
        }
        showToast(text.trim() ? '✓ Notes saved' : '✓ Notes cleared');
      } catch (err) {
        // If fetch failed due to network error, refresh API status pill
        if (err && err.name === 'TypeError') {
          apiOnline = false;
          updateApiPill();
          if (statusEl) {
            statusEl.textContent = text.trim() ? 'Saved in browser storage' : 'Cleared';
            statusEl.className = 'notes-drawer-status saved';
          }
          showToast(text.trim() ? '✓ Notes saved in browser' : '✓ Notes cleared');
          return;
        }
        if (statusEl) {
          statusEl.textContent = 'Saved in browser (sync failed)';
          statusEl.className = 'notes-drawer-status dirty';
        }
        showToast(err && err.message ? err.message : 'Failed to sync notes', 'error');
      } finally {
        if (saveBtnEl) saveBtnEl.disabled = false;
      }
    } else if (savedLocally) {
      if (statusEl) {
        statusEl.textContent = text.trim() ? 'Saved in browser storage' : 'Cleared';
        statusEl.className = 'notes-drawer-status saved';
      }
      showToast(text.trim() ? '✓ Notes saved' : '✓ Notes cleared');
    }
  }

  function toggleInlineNotes(btn) {
    const tr = btn.closest('tr');
    if (!tr) return;
    const existing = tr.nextElementSibling;
    if (existing && existing.classList.contains('notes-row')) {
      closeInlineNotes(tr);
      return;
    }

    const pid = tr.dataset.pid;
    const fullTitle = tr.dataset.fullTitle || '';
    const initialNote = getStoredNote(pid);

    const notesRow = document.createElement('tr');
    notesRow.className = 'notes-row';
    notesRow.dataset.pid = pid;

    const td = document.createElement('td');
    td.setAttribute('colspan', '5');

    const drawer = document.createElement('div');
    drawer.className = 'notes-drawer';

    const header = document.createElement('div');
    header.className = 'notes-drawer-header';
    const titleSpan = document.createElement('span');
    titleSpan.className = 'notes-drawer-title';
    titleSpan.textContent = 'Notes · ' + fullTitle;
    const statusSpan = document.createElement('span');
    statusSpan.className = 'notes-drawer-status';
    statusSpan.textContent = initialNote.trim() ? 'Saved' : 'No notes yet';
    header.appendChild(titleSpan);
    header.appendChild(statusSpan);

    const textarea = document.createElement('textarea');
    textarea.className = 'notes-textarea';
    textarea.placeholder = 'Add key intuition, time/space complexity, edge cases, or approach notes…';
    textarea.value = initialNote;
    textarea.setAttribute('aria-label', 'Notes for ' + fullTitle);

    const footer = document.createElement('div');
    footer.className = 'notes-drawer-footer';
    const hint = document.createElement('span');
    hint.className = 'notes-hint';
    hint.textContent = 'Ctrl+Enter to save · Esc to close';

    const actions = document.createElement('div');
    actions.className = 'notes-actions';

    const clearBtn = document.createElement('button');
    clearBtn.type = 'button';
    clearBtn.className = 'btn-danger-ghost';
    clearBtn.textContent = 'Clear';

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'btn-notes-close';
    closeBtn.textContent = 'Close';

    const saveNotesBtn = document.createElement('button');
    saveNotesBtn.type = 'button';
    saveNotesBtn.className = 'btn-notes-save';
    saveNotesBtn.textContent = 'Save Notes';

    actions.appendChild(clearBtn);
    actions.appendChild(closeBtn);
    actions.appendChild(saveNotesBtn);
    footer.appendChild(hint);
    footer.appendChild(actions);

    drawer.appendChild(header);
    drawer.appendChild(textarea);
    drawer.appendChild(footer);
    td.appendChild(drawer);
    notesRow.appendChild(td);

    // Insert directly after the problem row
    if (tr.parentNode) {
      tr.parentNode.insertBefore(notesRow, tr.nextSibling);
    }
    btn.setAttribute('aria-expanded', 'true');

    textarea.addEventListener('input', () => {
      statusSpan.textContent = 'Unsaved changes';
      statusSpan.className = 'notes-drawer-status dirty';
    });
    textarea.addEventListener('keydown', e => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        saveNotesBtn.click();
      } else if (e.key === 'Escape') {
        e.preventDefault();
        closeInlineNotes(tr);
      }
    });
    saveNotesBtn.addEventListener('click', () => {
      persistNote(pid, textarea.value, tr, statusSpan, saveNotesBtn);
    });
    clearBtn.addEventListener('click', () => {
      textarea.value = '';
      persistNote(pid, '', tr, statusSpan, saveNotesBtn);
    });
    closeBtn.addEventListener('click', () => closeInlineNotes(tr));

    textarea.focus();
  }

  document.querySelectorAll('.notes-btn').forEach(btn => {
    btn.addEventListener('click', () => toggleInlineNotes(btn));
  });
  refreshAllNoteIndicators();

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
        if (entry && typeof entry.notes === 'string' && entry.notes.trim().length > 0) {
          setStoredNote(pid, entry.notes);
        }
      }
      // Merge server progress into browser localStorage (never wipe browser-only solved items)
      for (const pid of serverSet) {
        if (!unsolvedOverrides.has(pid)) {
          solvedSet.add(pid);
        }
      }
      saveStoredSolved(solvedSet);
      applySolvedSetToDom(solvedSet);
      refreshAllNoteIndicators();
      serverHydrated = true;
    } catch {}
  }

  function updateApiPill() {
    const pill = document.getElementById('api-status-pill');
    const pillText = document.getElementById('api-status-text');
    if (pill) pill.classList.toggle('online', apiOnline);
    if (pillText) pillText.textContent = apiOnline ? 'API connected' : 'Local browser storage';
  }

  async function checkApi() {
    try {
      const r = await fetch(API + '/api/health', { signal: AbortSignal.timeout(1500) });
      apiOnline = r.ok;
      if (r.ok) {
        try {
          const info = await r.json();
          apiFeatures = new Set(Array.isArray(info && info.features) ? info.features : []);
        } catch {
          apiFeatures = new Set();
        }
      } else {
        apiFeatures = new Set();
      }
    } catch {
      apiOnline = false;
      apiFeatures = new Set();
    }
    updateApiPill();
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

    btn.dataset.url = url;
    btn.textContent = url ? '✏ linked' : '🔗';
    btn.classList.toggle('linked', Boolean(url));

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
    if (!apiOnline) { showToast('Run python api_server.py to push to GitHub', 'error'); return; }
    pushBtn.disabled = true;
    pushBtn.textContent = 'Pushing…';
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
        pushStatus.textContent = 'Pushed ' + new Date().toLocaleTimeString();
      } else {
        showToast((data && data.error) || 'Push failed', 'error');
        pushStatus.textContent = 'Push failed';
        console.error(data && data.error);
      }
    } catch {
      showToast('Could not reach API server', 'error');
    } finally {
      pushBtn.disabled = false;
      pushBtn.textContent = 'Push to GitHub';
    }
  });
})();
