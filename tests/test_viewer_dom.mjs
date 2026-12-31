/**
 * End-to-end DOM behavioral test suite for generated problems.html / viewer/app.js.
 * Run with: node tests/test_viewer_dom.mjs
 */
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const html = fs.readFileSync(path.join(ROOT, 'problems.html'), 'utf8');
const scriptMatch = html.match(/<script>([\s\S]*?)<\/script>/);
if (!scriptMatch) throw new Error('No <script> tag found in problems.html');
const scriptCode = scriptMatch[1];

// Syntax check
new vm.Script(scriptCode);

class ClassList {
  constructor(initial = '') {
    this.set = new Set(initial.split(/\s+/).filter(Boolean));
  }
  add(...cs) { cs.forEach(c => this.set.add(c)); }
  remove(...cs) { cs.forEach(c => this.set.delete(c)); }
  contains(c) { return this.set.has(c); }
  toggle(c, force) {
    if (force === undefined) {
      if (this.set.has(c)) { this.set.delete(c); return false; }
      this.set.add(c); return true;
    }
    if (force) this.set.add(c); else this.set.delete(c);
    return !!force;
  }
}

class TextNode {
  constructor(text) {
    this.nodeType = 3;
    this.textContent = String(text);
    this.parentNode = null;
    this.children = [];
  }
}

class Elem {
  constructor(tag, attrs = {}, parent = null) {
    this.nodeType = 1;
    this.tagName = tag.toUpperCase();
    this.attrs = { ...attrs };
    this.id = attrs.id || '';
    this.classList = new ClassList(attrs.class || '');
    this.dataset = {};
    for (const [k, v] of Object.entries(attrs)) {
      if (k.startsWith('data-')) {
        const camel = k.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
        this.dataset[camel] = v;
      }
    }
    this.checked = 'checked' in attrs;
    this.value = attrs.value || '';
    this.href = attrs.href || '';
    this.target = attrs.target || '';
    this.rel = attrs.rel || '';
    this.disabled = false;
    this._text = '';
    this._innerHTML = '';
    this.style = {};
    this.open = 'open' in attrs;
    this.parentNode = parent;
    this.children = [];
    this.listeners = {};
    if (parent) parent.children.push(this);
  }
  get className() { return [...this.classList.set].join(' '); }
  set className(v) { this.classList = new ClassList(String(v || '')); }
  get firstChild() { return this.children[0] || null; }
  get nextSibling() {
    if (!this.parentNode) return null;
    const i = this.parentNode.children.indexOf(this);
    return i >= 0 ? (this.parentNode.children[i + 1] || null) : null;
  }
  get nextElementSibling() {
    if (!this.parentNode) return null;
    const i = this.parentNode.children.indexOf(this);
    for (let j = i + 1; j < this.parentNode.children.length; j += 1) {
      if (this.parentNode.children[j].nodeType === 1) return this.parentNode.children[j];
    }
    return null;
  }
  insertBefore(node, refNode) {
    if (node.parentNode) {
      const oldIdx = node.parentNode.children.indexOf(node);
      if (oldIdx !== -1) node.parentNode.children.splice(oldIdx, 1);
    }
    node.parentNode = this;
    if (!refNode) {
      this.children.push(node);
    } else {
      const idx = this.children.indexOf(refNode);
      if (idx === -1) this.children.push(node);
      else this.children.splice(idx, 0, node);
    }
    return node;
  }
  get textContent() {
    if (this.children.length === 0) return this._text;
    return this.children.map(c => c.textContent).join('');
  }
  set textContent(v) {
    this.children = [];
    this._text = String(v);
  }
  set innerHTML(v) { this._innerHTML = String(v); }
  get innerHTML() { return this._innerHTML; }
  appendChild(node) {
    if (node.parentNode) {
      const idx = node.parentNode.children.indexOf(node);
      if (idx !== -1) node.parentNode.children.splice(idx, 1);
    }
    node.parentNode = this;
    this.children.push(node);
    return node;
  }
  removeChild(node) {
    const idx = this.children.indexOf(node);
    if (idx !== -1) {
      this.children.splice(idx, 1);
      node.parentNode = null;
    }
    return node;
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] ?? null; }
  addEventListener(ev, fn) { (this.listeners[ev] ||= []).push(fn); }
  async dispatchEvent(ev) {
    for (const fn of (this.listeners[ev] || [])) {
      await fn({ target: this });
    }
  }
  click() { return this.dispatchEvent('click'); }
  focus() {}
  select() {}
  closest(sel) {
    let cur = this;
    while (cur) {
      if (cur.nodeType === 1 && matchesSingle(cur, sel)) return cur;
      cur = cur.parentNode;
    }
    return null;
  }
  querySelectorAll(sel) {
    const out = [];
    const parts = sel.split(',').map(s => s.trim());
    const walk = (node) => {
      for (const ch of node.children) {
        if (ch.nodeType === 1) {
          if (parts.some(p => matchesSelector(ch, p, this))) out.push(ch);
          walk(ch);
        }
      }
    };
    walk(this);
    return out;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

function matchesSingle(el, simple) {
  if (!el || el.nodeType !== 1) return false;
  let rest = simple;
  const notMatches = [...rest.matchAll(/:not\(([^)]+)\)/g)];
  for (const m of notMatches) {
    if (matchesSingle(el, m[1])) return false;
    rest = rest.replace(m[0], '');
  }
  const attrMatches = [...rest.matchAll(/\[([a-zA-Z0-9_-]+)="([^"]*)"\]/g)];
  for (const m of attrMatches) {
    if ((el.attrs[m[1]] ?? '') !== m[2]) return false;
    rest = rest.replace(m[0], '');
  }
  if (rest.includes(':checked')) {
    if (!el.checked) return false;
    rest = rest.replace(':checked', '');
  }
  const tokens = rest.match(/([a-zA-Z0-9_-]+|\.[a-zA-Z0-9_-]+|#[a-zA-Z0-9_-]+)/g) || [];
  for (const t of tokens) {
    if (t.startsWith('.')) { if (!el.classList.contains(t.slice(1))) return false; }
    else if (t.startsWith('#')) { if (el.id !== t.slice(1)) return false; }
    else { if (el.tagName !== t.toUpperCase()) return false; }
  }
  return true;
}

function matchesSelector(el, sel, scopeEl) {
  if (sel.startsWith(':scope > ')) {
    const sub = sel.slice(':scope > '.length);
    const spaceIdx = sub.indexOf(' ');
    if (spaceIdx === -1) return el.parentNode === scopeEl && matchesSingle(el, sub);
    const directSel = sub.slice(0, spaceIdx);
    const descSel = sub.slice(spaceIdx + 1);
    if (!matchesSingle(el, descSel)) return false;
    let p = el.parentNode;
    while (p && p !== scopeEl) {
      if (p.parentNode === scopeEl && matchesSingle(p, directSel)) return true;
      p = p.parentNode;
    }
    return false;
  }
  return matchesSingle(el, sel);
}

function decodeHtmlEntities(str) {
  return str
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#x27;/g, "'");
}

function parseHTML(src) {
  const root = new Elem('DOCUMENT');
  const bodyTagMatch = src.match(/<body([^>]*)>([\s\S]*?)<script>/);
  const bodyAttrs = {};
  const attrRe = /([a-zA-Z0-9_-]+)(?:\s*=\s*"([^"]*)")?/g;
  let am;
  while ((am = attrRe.exec(bodyTagMatch[1] || '')) !== null) {
    bodyAttrs[am[1]] = am[2] !== undefined ? decodeHtmlEntities(am[2]) : '';
  }
  const body = new Elem('body', bodyAttrs, root);
  const voidTags = new Set(['input', 'br', 'hr', 'meta', 'link', 'img']);
  const stack = [body];
  const re = /<!--[\s\S]*?-->|<\/([a-zA-Z0-9]+)\s*>|<([a-zA-Z0-9]+)([^>]*)>|([^<]+)/g;
  let m;
  while ((m = re.exec(bodyTagMatch[2])) !== null) {
    if (m[1]) {
      const closeTag = m[1].toUpperCase();
      while (stack.length > 1 && stack[stack.length - 1].tagName !== closeTag) stack.pop();
      if (stack.length > 1) stack.pop();
    } else if (m[2]) {
      const tag = m[2].toLowerCase();
      const attrs = {};
      let a2;
      const aRe = /([a-zA-Z0-9_-]+)(?:\s*=\s*"([^"]*)")?/g;
      while ((a2 = aRe.exec(m[3] || '')) !== null) {
        attrs[a2[1]] = a2[2] !== undefined ? decodeHtmlEntities(a2[2]) : '';
      }
      const el = new Elem(tag, attrs, stack[stack.length - 1]);
      if (!voidTags.has(tag)) stack.push(el);
    } else if (m[4]) {
      stack[stack.length - 1].appendChild(new TextNode(decodeHtmlEntities(m[4])));
    }
  }
  return { root, body };
}

function runSession(storageBacking, fetchImpl = () => Promise.reject(new Error('offline'))) {
  const { root, body } = parseHTML(html);
  const byId = {};
  const indexIds = (n) => {
    if (n.nodeType === 1 && n.id) byId[n.id] = n;
    n.children.forEach(indexIds);
  };
  indexIds(root);

  const localStorage = {
    getItem: (k) => (k in storageBacking ? storageBacking[k] : null),
    setItem: (k, v) => { storageBacking[k] = String(v); },
    removeItem: (k) => { delete storageBacking[k]; },
  };
  const document = {
    body,
    getElementById: (id) => byId[id] || null,
    querySelectorAll: (s) => root.querySelectorAll(s),
    querySelector: (s) => root.querySelector(s),
    addEventListener: () => {},
    createElement: (t) => new Elem(t),
    createTextNode: (t) => new TextNode(t),
  };
  const sandbox = {
    document,
    localStorage,
    fetch: fetchImpl,
    AbortSignal: { timeout: () => ({}) },
    setInterval: () => 0,
    setTimeout: () => 0,
    clearTimeout: () => {},
    console,
    parseInt,
    Set,
    Array,
    Boolean,
    String,
    Error,
    JSON,
    Object,
    Math,
    Date,
    URL,
  };
  vm.runInNewContext(scriptCode, sandbox);
  return { root, document, localStorage };
}

function assertEq(actual, expected, msg) {
  if (actual !== expected) {
    throw new Error(`FAIL (${msg}): expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
  }
}

const flush = () => new Promise(r => setImmediate(r));

async function main() {
  const bakedSolved = (html.match(/<tr class="problem is-solved"/g) || []).length;
  const totalProblems = (html.match(/<tr class="problem/g) || []).length;
  assertEq(totalProblems, 474, 'total problems is 474');
  assertEq(bakedSolved > 0, true, 'progress.json solved problems are baked into problems.html');

  // TEST 1: Even if browser localStorage previously stored empty [], all baked solved checkboxes are automatically restored & ticked!
  const storage = { striver_solved_pids: '[]' };
  let s = runSession(storage);
  assertEq(s.document.getElementById('solved-count').textContent, `${bakedSolved} / 474 solved`, 'restored baked solved count despite empty localStorage');
  assertEq(s.document.getElementById('sheet-left-count').textContent, `${474 - bakedSolved} left`, 'initial left count');
  const step1 = s.document.querySelectorAll('details.step')[0];
  const lec1 = step1.querySelectorAll('details.lecture')[0];
  const lec2 = step1.querySelectorAll('details.lecture')[1];
  const initStep1Solved = step1.querySelectorAll('input.solved-cb:checked').length;
  const initLec2Solved = lec2.querySelectorAll('input.solved-cb:checked').length;
  assertEq(step1.querySelector(':scope > summary .step-progress').textContent, `${initStep1Solved}/54 solved`, 'step1 initial');
  assertEq(step1.querySelector(':scope > summary .step-count').textContent, `${54 - initStep1Solved} left`, 'step1 left initial');

  // TEST 2: Tick checkboxes in lec2 -> live counts, progress bars, completion highlight, reload persistence
  const lec2Cbs = lec2.querySelectorAll('input.solved-cb');
  assertEq(lec2Cbs.length, 2, 'lec2 has 2 checkboxes');
  for (const cb of lec2Cbs) {
    if (!cb.checked) {
      cb.checked = true;
      await cb.dispatchEvent('change');
    }
  }
  assertEq(lec2.querySelector(':scope > summary .lecture-progress').textContent, '2/2 solved · 0 left', 'lec2 complete');
  assertEq(lec2.querySelector(':scope > summary .lecture-bar-fill').style.width, '100%', 'lec2 bar at 100%');
  assertEq(lec2.classList.contains('complete'), true, 'lec2 complete class ON');
  const expectedStep1After = initStep1Solved + (2 - initLec2Solved);
  assertEq(step1.querySelector(':scope > summary .step-progress').textContent, `${expectedStep1After}/54 solved`, 'step1 after lec2 complete');

  // Reload & verify persistence + uncheck (even if baked!)
  s = runSession(storage);
  const rStep1 = s.document.querySelectorAll('details.step')[0];
  const rLec2 = rStep1.querySelectorAll('details.lecture')[1];
  assertEq(rLec2.classList.contains('complete'), true, 'reloaded lec2 stays complete');
  const rLec2Cbs = rLec2.querySelectorAll('input.solved-cb');
  rLec2Cbs[0].checked = false;
  await rLec2Cbs[0].dispatchEvent('change');
  assertEq(rLec2.classList.contains('complete'), false, 'lec2 incomplete after uncheck');
  assertEq(rLec2.querySelector(':scope > summary .lecture-progress').textContent, '1/2 solved · 1 left', 'lec2 count after uncheck');

  // Unchecking a baked-in solved problem (pid 425 in lec1) persists across reload
  const rLec1 = rStep1.querySelectorAll('details.lecture')[0];
  const r425Cb = rLec1.querySelectorAll('input.solved-cb')[0];
  assertEq(r425Cb.checked, true, 'pid 425 starts ticked');
  r425Cb.checked = false;
  await r425Cb.dispatchEvent('change');
  s = runSession(storage);
  const r425After = s.document.querySelectorAll('details.step')[0].querySelectorAll('details.lecture')[0].querySelectorAll('input.solved-cb')[0];
  assertEq(r425After.checked, false, 'unchecking baked pid 425 persists after reload');

  // TEST 3: Online hydration via GET /api/progress merges (never wipes browser-only solved) + rollback on PATCH error
  // Pick a real unticked problem ID from the baked HTML to act as browser-only solved
  const probeSession = runSession({});
  const untickedRows = probeSession.document.querySelectorAll('tr.problem').filter(r => !r.querySelector('input.solved-cb').checked);
  const browserOnlyPid = untickedRows[0].dataset.pid;
  const rollbackPid = untickedRows[1].dataset.pid;

  const onlineStorage = { striver_solved_pids: JSON.stringify([browserOnlyPid]) };
  let patchShouldFail = true;
  const mockFetch = async (url, opts) => {
    if (url.endsWith('/api/health')) return { ok: true, json: async () => ({ status: 'ok', features: ['progress', 'link', 'solved', 'notes', 'push'] }) };
    if (url.endsWith('/api/progress')) {
      return { ok: true, json: async () => ({ '425': { status: 'solved', notes: 'hello' } }) };
    }
    if (url.endsWith('/api/solved')) {
      if (patchShouldFail) return { ok: false, json: async () => ({ error: 'disk full' }) };
      return { ok: true, json: async () => ({ ok: true }) };
    }
    if (url.endsWith('/api/link')) return { ok: true, json: async () => ({ ok: true }) };
    if (url.endsWith('/api/notes')) return { ok: true, json: async () => ({ ok: true }) };
    return { ok: false, json: async () => ({ error: '404' }) };
  };
  s = runSession(onlineStorage, mockFetch);
  await flush();
  await flush();
  const oStep1 = s.document.querySelectorAll('details.step')[0];
  const oLec1 = oStep1.querySelectorAll('details.lecture')[0];
  const browserOnlyRow = s.document.querySelector(`tr.problem[data-pid="${browserOnlyPid}"]`);
  const rollbackRow = s.document.querySelector(`tr.problem[data-pid="${rollbackPid}"]`);
  assertEq(s.document.querySelector('tr.problem[data-pid="425"]').querySelector('input.solved-cb').checked, true, 'server/baked pid 425 ticked after hydration');
  assertEq(browserOnlyRow.querySelector('input.solved-cb').checked, true, 'browser-only pid preserved (not wiped) by hydration');

  // Failing PATCH rolls back checkbox + counts
  const rollbackCb = rollbackRow.querySelector('input.solved-cb');
  const rollbackLec = rollbackRow.closest('details.lecture');
  const beforeLecText = rollbackLec.querySelector(':scope > summary .lecture-progress').textContent;
  rollbackCb.checked = true;
  await rollbackCb.dispatchEvent('change');
  await flush();
  assertEq(rollbackCb.checked, false, 'failed PATCH rolled back checkbox');
  assertEq(rollbackLec.querySelector(':scope > summary .lecture-progress').textContent, beforeLecText, 'failed PATCH rolled back lecture count');
  assertEq(s.document.getElementById('toast').textContent, 'disk full', 'failed PATCH showed error toast');

  // TEST 4: Inline link modal rejects javascript: URL and safely renders DOM without XSS
  const firstLinkBtn = oLec1.querySelector('.btn-link:not(.notes-btn)');
  await firstLinkBtn.click();
  const urlInput = s.document.getElementById('link-url');
  const saveBtn = s.document.getElementById('modal-save');
  urlInput.value = 'javascript:alert(1)';
  await saveBtn.click();
  assertEq(s.document.getElementById('toast').textContent, 'URL must start with http:// or https://', 'JS blocks javascript: URL');

  urlInput.value = 'https://leetcode.com/problems/two-sum/';
  await saveBtn.click();
  await flush();
  const titleTd = firstLinkBtn.closest('tr').querySelector('td.title-col');
  const anchor = titleTd.querySelector('a');
  assertEq(anchor.href, 'https://leetcode.com/problems/two-sum/', 'anchor href updated safely');
  assertEq(titleTd.querySelector('.host').textContent, 'LeetCode', 'host span preserved/updated');
  assertEq(Boolean(titleTd.querySelector('.notes-btn')), true, 'notes button preserved');

  // TEST 5: Filter chips (All / Solved / Unsolved + Difficulty) & Collapse/Expand All
  const solvedChip = s.document.querySelectorAll('.filter-chip')[1];
  const unsolvedChip = s.document.querySelectorAll('.filter-chip')[2];
  const easyChip = s.document.querySelectorAll('.diff-chip')[1];
  await solvedChip.click();
  const checkedNow = s.document.querySelectorAll('input.solved-cb:checked').length;
  assertEq(s.document.querySelectorAll('tr.problem:not(.hidden)').length, checkedNow, 'Solved filter matches exact checked count');
  await unsolvedChip.click();
  await easyChip.click();
  assertEq(unsolvedChip.classList.contains('active'), true, 'Unsolved chip stays active');
  assertEq(easyChip.classList.contains('active'), true, 'Easy chip active');

  const toggleAllBtn = s.document.getElementById('btn-toggle-all');
  await toggleAllBtn.click();
  assertEq(toggleAllBtn.textContent, 'Expand All', 'Collapse All toggles label to Expand All');
  assertEq(oStep1.open, false, 'Step 1 collapsed');
  await toggleAllBtn.click();
  assertEq(toggleAllBtn.textContent, 'Collapse All', 'Expand All toggles label back');
  assertEq(oStep1.open, true, 'Step 1 expanded');

  // TEST 6: Inline per-question notes drawer, indicators, Notes filter, and clear
  // Reset status/diff filters to All
  await s.document.querySelectorAll('.filter-chip')[0].click();
  await s.document.querySelectorAll('.diff-chip')[0].click();
  const notesFilterBtn = s.document.getElementById('btn-notes-filter');
  assertEq(notesFilterBtn.textContent, '📝 Notes (1)', 'hydrated note count from GET /api/progress');

  const secondRow = oLec1.querySelectorAll('tr.problem')[1];
  const secondNotesBtn = secondRow.querySelector('.notes-btn');
  assertEq(secondNotesBtn.classList.contains('has-notes'), false, 'second row initially has no note');
  await secondNotesBtn.click();
  const notesRow = secondRow.nextElementSibling;
  assertEq(Boolean(notesRow && notesRow.classList.contains('notes-row')), true, 'inline notes drawer inserted below row');
  const ta = notesRow.querySelector('.notes-textarea');
  ta.value = 'Time O(N), Space O(1) — watch edge cases';
  await notesRow.querySelector('.btn-notes-save').click();
  await flush();
  assertEq(secondNotesBtn.classList.contains('has-notes'), true, 'notes button gets .has-notes indicator');
  assertEq(secondNotesBtn.textContent, '📝 Notes', 'notes button label updated');
  assertEq(notesFilterBtn.textContent, '📝 Notes (2)', 'notes filter count incremented to 2');

  // Toggle Notes filter -> shows only the 2 problems with notes
  await notesFilterBtn.click();
  assertEq(s.document.querySelectorAll('tr.problem:not(.hidden)').length, 2, 'Notes filter shows exactly 2 annotated problems');

  // Clear note on second row -> count drops back to 1
  await notesRow.querySelector('.btn-danger-ghost').click();
  await flush();
  assertEq(secondNotesBtn.classList.contains('has-notes'), false, 'cleared note removes .has-notes');
  assertEq(notesFilterBtn.textContent, '📝 Notes (1)', 'notes filter count drops back to 1');

  // TEST 7: Stale api_server.py returning 404 on /api/notes saves gracefully in browser without error toast
  const staleStorage = {};
  const staleFetch = async (url) => {
    if (url.endsWith('/api/health')) return { ok: true, status: 200, json: async () => ({ status: 'ok' }) };
    if (url.endsWith('/api/progress')) return { ok: false, status: 404, json: async () => ({ error: 'not found' }) };
    if (url.endsWith('/api/notes')) return { ok: false, status: 404, json: async () => ({ error: 'not found' }) };
    return { ok: false, status: 404, json: async () => ({ error: 'not found' }) };
  };
  const staleSession = runSession(staleStorage, staleFetch);
  await flush();
  await flush();
  const staleRow = staleSession.document.querySelectorAll('tr.problem')[0];
  await staleRow.querySelector('.notes-btn').click();
  const staleNotesRow = staleRow.nextElementSibling;
  staleNotesRow.querySelector('.notes-textarea').value = 'saved locally even on stale server';
  await staleNotesRow.querySelector('.btn-notes-save').click();
  await flush();
  assertEq(staleSession.document.getElementById('toast').classList.contains('error'), false, '404 on stale server does not show error toast');
  assertEq(staleStorage['striver_notes_' + staleRow.dataset.pid], 'saved locally even on stale server', 'note persisted in localStorage');

  console.log('ALL 7 VIEWER DOM TESTS PASSED!');
}

main().catch(err => {
  console.error(err);
  process.exit(1);
});
