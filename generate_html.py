"""
Generate a self-contained `problems.html` from `problems.json` and `viewer/` assets.

The page lists every problem grouped by step → lecture. Practice URLs are validated
as http(s) links, and CSS/JS from `viewer/` are inlined into a single standalone
HTML file (no build step, no server required — works via file:// or Vercel).

By default, `problems.html` is generated progress-free so personal `progress.json`
is never leaked into version control or public deployments. When `api_server.py` is
running locally, the viewer hydrates live progress via `GET /api/progress`; when
opened statically (e.g. Vercel), progress is stored in browser `localStorage`.
Pass `--progress progress.json` explicitly if you want a local baked snapshot.
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

HERE = Path(__file__).parent
VIEWER_DIR = HERE / "viewer"
DEFAULT_PROBLEMS = HERE / "problems.json"
DEFAULT_PROGRESS = HERE / "progress.json"
DEFAULT_OUTPUT = HERE / "problems.html"


def is_safe_http_url(url: str | None) -> bool:
    """Return True iff `url` is a valid http:// or https:// URL with a network location."""
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _safe_url(url: str | None) -> str | None:
    if not url or not isinstance(url, str):
        return None
    cleaned = url.strip()
    return cleaned if is_safe_http_url(cleaned) else None


def _h(s: str | None) -> str:
    return html.escape(s) if s else ""


def _pid_str(p: dict[str, Any]) -> str:
    pid = p.get("id")
    return str(pid) if pid is not None else ""


def _pct(solved: int, total: int) -> float:
    return round(100.0 * solved / total, 1) if total else 0.0


def _host(url: str) -> str:
    """Return a short host label like 'LeetCode' or 'GFG' for the link."""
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
    """Validated practice URL only — never fall back to takeuforward article."""
    return _safe_url(p.get("practice_url"))


def _row_html(
    idx: int,
    p: dict[str, Any],
    solved_pids: set[str],
    notes_by_pid: dict[str, str],
) -> str:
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
    yt = _safe_url(p.get("youtube_url"))
    if yt:
        extras.append(f'<a class="res-pill yt" href="{_h(yt)}" target="_blank" rel="noopener">\u25b6 YT</a>')
    art = _safe_url(p.get("article_url"))
    if art and art != primary:
        extras.append(f'<a class="res-pill" href="{_h(art)}" target="_blank" rel="noopener">Article</a>')
    plus = _safe_url(p.get("plus_problem_url"))
    if plus and plus != primary:
        extras.append(f'<a class="res-pill" href="{_h(plus)}" target="_blank" rel="noopener">Plus</a>')

    diff_html = (
        f'<span class="diff-badge {diff.lower()}">{_h(diff)}</span>' if diff else ""
    )
    host_html = f'<span class="host">{host}</span>' if host else ""

    pid = _pid_str(p)
    is_solved = bool(pid and pid in solved_pids)
    note_text = notes_by_pid.get(pid, "") if pid else ""
    has_note = bool(note_text.strip())
    link_btn_class = "btn-link linked" if primary else "btn-link"
    link_btn_label = "\u270f linked" if primary else "\U0001f517"
    link_btn = (
        f'<button type="button" class="{link_btn_class}" data-pid="{_h(pid)}"'
        f' data-url="{_h(primary or "")}"'
        f' title="Set / change practice URL">'
        f"{link_btn_label}</button>"
    )

    notes_btn_cls = "btn-link notes-btn has-notes" if has_note else "btn-link notes-btn"
    notes_btn_label = "\U0001f4dd Notes" if has_note else "\U0001f4dd"
    notes_btn = (
        f'<button type="button" class="{notes_btn_cls}" data-pid="{_h(pid)}"'
        f' aria-expanded="false"'
        f' title="Add / view notes">{notes_btn_label}</button>'
    )

    solved_cb = (
        f'<input type="checkbox" class="solved-cb" data-pid="{_h(pid)}"'
        f' title="Mark as solved" aria-label="Solved"'
        + (" checked" if is_solved else "")
        + ">"
    )

    row_cls = "problem is-solved" if is_solved else "problem"
    return (
        f'<tr class="{row_cls}" data-title="{_h(title.lower())}"'
        f' data-pid="{_h(pid)}"'
        f' data-diff="{_h(diff)}" data-full-title="{_h(title)}"'
        + (' data-solved="true"' if is_solved else "")
        + (f' data-notes="{_h(note_text)}"' if has_note else "")
        + ">"
        f'<td class="solved-col">{solved_cb}</td>'
        f'<td class="idx-col">{idx}</td>'
        f'<td class="title-col">{title_link}{host_html} {link_btn} {notes_btn}</td>'
        f'<td class="extras">{"".join(extras)}</td>'
        f'<td class="diff">{diff_html}</td>'
        f"</tr>"
    )


def _lecture_html(
    lec: dict[str, Any],
    solved_pids: set[str],
    notes_by_pid: dict[str, str],
) -> str:
    problems = lec.get("problems") or []
    rows = "".join(
        _row_html(i, p, solved_pids, notes_by_pid) for i, p in enumerate(problems, start=1)
    )
    lecture_no = lec.get("lecture_no", 0)
    lecture_title = _h(lec.get("lecture_title") or "")
    n_problems = len(problems)
    n_solved = sum(1 for p in problems if _pid_str(p) in solved_pids)
    n_left = n_problems - n_solved
    pct = _pct(n_solved, n_problems)
    is_complete = n_problems > 0 and n_solved == n_problems
    lec_cls = "lecture complete" if is_complete else "lecture"
    return (
        f'<details class="{lec_cls}" data-lecture-no="{lecture_no}" open>'
        f"<summary>"
        f'<span class="lecture-lecture">Lecture {lecture_no} · {lecture_title}</span>'
        f'<span class="lecture-meta">'
        f'<span class="lecture-progress">{n_solved}/{n_problems} solved · {n_left} left</span>'
        f'<span class="mini-track lecture-track" aria-hidden="true">'
        f'<span class="mini-fill lecture-bar-fill" style="width: {pct}%"></span>'
        f"</span>"
        f"</span>"
        f"</summary>"
        f'<div class="lecture-content">'
        f"<table>{rows}</table>"
        f"</div>"
        f"</details>"
    )


def _step_html(
    step: dict[str, Any],
    solved_pids: set[str],
    notes_by_pid: dict[str, str],
) -> str:
    lectures = step.get("lectures") or []
    lectures_html = "".join(_lecture_html(l, solved_pids, notes_by_pid) for l in lectures)
    n_problems = sum(len(l.get("problems") or []) for l in lectures)
    n_solved = sum(
        1
        for l in lectures
        for p in (l.get("problems") or [])
        if _pid_str(p) in solved_pids
    )
    n_left = n_problems - n_solved
    pct = _pct(n_solved, n_problems)
    is_complete = n_problems > 0 and n_solved == n_problems
    step_no = step.get("step_no", 0)
    step_title = _h(step.get("step_title") or "")
    step_cls = "step complete" if is_complete else "step"
    return (
        f'<details class="{step_cls}" data-step-no="{step_no}" open>'
        f"<summary>"
        f'<span class="step-title">Step {step_no} · {step_title}</span>'
        f'<span class="step-meta">'
        f'<span class="step-nums">'
        f'<span class="step-progress">{n_solved}/{n_problems} solved</span>'
        f'<span class="step-count">{n_left} left</span>'
        f"</span>"
        f'<span class="mini-track" aria-hidden="true">'
        f'<span class="mini-fill step-bar-fill" style="width: {pct}%"></span>'
        f"</span>"
        f'<span class="step-complete">\u2713 Complete</span>'
        f"</span>"
        f"</summary>"
        f'<div class="step-body">{lectures_html}</div>'
        f"</details>"
    )


def load_progress_details(progress_path: Path) -> tuple[set[str], dict[str, str]]:
    """Load (solved_pids, notes_by_pid) from `progress_path`. Raises on invalid JSON."""
    if not progress_path.exists():
        return set(), {}
    data = json.loads(progress_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{progress_path} must contain a JSON object")
    solved: set[str] = set()
    notes: dict[str, str] = {}
    for pid, entry in data.items():
        if not isinstance(entry, dict):
            continue
        pid_str = str(pid)
        if entry.get("status") == "solved":
            solved.add(pid_str)
        note_val = entry.get("notes")
        if isinstance(note_val, str) and note_val.strip():
            notes[pid_str] = note_val
    return solved, notes


def load_progress(progress_path: Path) -> set[str]:
    """Load solved problem IDs from `progress_path`. Raises on invalid JSON."""
    solved, _ = load_progress_details(progress_path)
    return solved


def _render_template(tokens: dict[str, str]) -> str:
    template = (VIEWER_DIR / "template.html").read_text(encoding="utf-8")
    for key, value in tokens.items():
        template = template.replace(key, value)
    return template


def build(problems_path: Path, progress_path: Path | None = DEFAULT_PROGRESS) -> str:
    data = json.loads(problems_path.read_text(encoding="utf-8"))
    if progress_path is not None:
        solved_pids, notes_by_pid = load_progress_details(progress_path)
    else:
        solved_pids, notes_by_pid = set(), {}
    steps = data.get("steps") or []
    body = "".join(_step_html(s, solved_pids, notes_by_pid) for s in steps)

    all_problems = [
        p for s in steps for l in (s.get("lectures") or []) for p in (l.get("problems") or [])
    ]
    total = len(all_problems)
    total_solved = sum(1 for p in all_problems if _pid_str(p) in solved_pids)
    total_unsolved = total - total_solved
    pct_solved = _pct(total_solved, total)
    with_link = sum(1 for p in all_problems if _primary_url(p))
    pct_link = _pct(with_link, total)

    diff_totals = {"Easy": 0, "Medium": 0, "Hard": 0}
    diff_solved = {"Easy": 0, "Medium": 0, "Hard": 0}
    for p in all_problems:
        d = p.get("difficulty") or ""
        if d in diff_totals:
            diff_totals[d] += 1
            if _pid_str(p) in solved_pids:
                diff_solved[d] += 1

    scraped_raw = data.get("scraped_at", "") or ""
    scraped_date = scraped_raw.split("T")[0] if "T" in scraped_raw else scraped_raw

    styles = (VIEWER_DIR / "styles.css").read_text(encoding="utf-8")
    script = (VIEWER_DIR / "app.js").read_text(encoding="utf-8")

    return _render_template(
        {
            "__STYLES__": styles,
            "__SCRIPT__": script,
            "__TOTAL_PROBLEMS__": str(total),
            "__TOTAL_SOLVED__": str(total_solved),
            "__TOTAL_UNSOLVED__": str(total_unsolved),
            "__PCT_SOLVED__": f"{pct_solved:.1f}",
            "__TOTAL_LECTURES__": str(data.get("totals", {}).get("lectures", 0)),
            "__TOTAL_STEPS__": str(len(steps)),
            "__WITH_LINK__": str(with_link),
            "__PCT_LINK__": str(pct_link),
            "__EASY_SOLVED__": str(diff_solved["Easy"]),
            "__EASY_TOTAL__": str(diff_totals["Easy"]),
            "__MEDIUM_SOLVED__": str(diff_solved["Medium"]),
            "__MEDIUM_TOTAL__": str(diff_totals["Medium"]),
            "__HARD_SOLVED__": str(diff_solved["Hard"]),
            "__HARD_TOTAL__": str(diff_totals["Hard"]),
            "__SCRAPED_DATE__": _h(scraped_date),
            "__BODY_HTML__": body,
        }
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
        help=f"progress JSON path to bake into HTML (default: {DEFAULT_PROGRESS.name})",
    )
    p.add_argument(
        "--no-progress",
        action="store_true",
        help="build a progress-free HTML without reading progress.json",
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
    prog_path = None if args.no_progress else args.progress
    page = build(args.problems, prog_path)
    args.output.write_text(page, encoding="utf-8")
    print(f"· wrote {args.output} ({len(page):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
