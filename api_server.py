"""
Local API server for the Striver A2Z problems viewer.

Provides endpoints used by the in-browser viewer UI:

  GET /api/health
    Returns {"status": "ok"}.

  GET /api/progress
    Returns the contents of local `progress.json` (or {} if absent).

  PATCH /api/link
    Body: { "problem_id": <int>, "url": "<str>" }
    • Validates `url` is empty or an http(s) URL.
    • Updates practice_url + practice_url_source = "manual" in problems.json.
    • Regenerates progress-free problems.html via generate_html.build().

  PATCH /api/solved
    Body: { "problem_id": <int>, "solved": <bool> }
    • Validates `problem_id` exists in problems.json and `solved` is a boolean.
    • Updates `progress.json` atomically without rewriting problems.html.

  PATCH /api/notes
    Body: { "problem_id": <int>, "notes": "<str>" }
    • Validates `problem_id` exists in problems.json and `notes` is a string.
    • Saves or clears the note in `progress.json` atomically.

  POST /api/push
    Body: {} (empty)
    • Rebuilds progress-free problems.html, stages problems.json + problems.html,
      commits, and pushes to origin/main.

Run with:
    python api_server.py           (default port 5050)
    python api_server.py --port 8080

CORS is wide-open so the file:// origin of problems.html can reach it.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import generate_html  # noqa: E402

PROBLEMS_JSON = HERE / "problems.json"
PROBLEMS_HTML = HERE / "problems.html"
PROGRESS_JSON = HERE / "progress.json"

# ── helpers ────────────────────────────────────────────────────────────────


def _atomic_write_text(path: Path, content: str) -> None:
    """Write UTF-8 text atomically via a same-directory temp file + os.replace.

    Retries briefly on Windows PermissionError (e.g. transient OneDrive/AV locks).
    """
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
        fh.flush()
        os.fsync(fh.fileno())
    last_err: PermissionError | None = None
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError as exc:
            last_err = exc
            time.sleep(0.05 * (attempt + 1))
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass
    raise last_err  # type: ignore[misc]


def _is_valid_int_id(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _load_problems() -> dict[str, Any]:
    return json.loads(PROBLEMS_JSON.read_text(encoding="utf-8"))


def _save_problems(data: dict[str, Any]) -> None:
    _atomic_write_text(
        PROBLEMS_JSON,
        json.dumps(data, indent=2, ensure_ascii=False),
    )


def _problem_exists(problem_id: int) -> bool:
    data = _load_problems()
    for step in data.get("steps", []):
        for lec in step.get("lectures", []):
            for prob in lec.get("problems", []):
                if prob.get("id") == problem_id:
                    return True
    return False


def _load_progress_dict() -> dict[str, Any]:
    if not PROGRESS_JSON.exists():
        return {}
    data = json.loads(PROGRESS_JSON.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("progress.json must contain a JSON object")
    return data


def _regen_html() -> None:
    """Re-generate problems.html with current progress.json baked in."""
    page = generate_html.build(PROBLEMS_JSON, progress_path=PROGRESS_JSON)
    _atomic_write_text(PROBLEMS_HTML, page)


def _apply_link(problem_id: int, url: str) -> str | None:
    """
    Set practice_url for the given problem_id.
    Returns an error string on failure, or None on success.
    """
    if url and not generate_html.is_safe_http_url(url):
        return "url must be empty or a valid http:// or https:// URL"
    data = _load_problems()
    found = False
    for step in data.get("steps", []):
        for lec in step.get("lectures", []):
            for prob in lec.get("problems", []):
                if prob.get("id") == problem_id:
                    prob["practice_url"] = url or None
                    prob["practice_url_source"] = "manual" if url else None
                    found = True
    if not found:
        return f"problem_id {problem_id} not found"
    _save_problems(data)
    _regen_html()
    return None


def _apply_solved(problem_id: int, solved: bool) -> tuple[int, str | None]:
    """
    Toggle solved status for the given problem_id in progress.json.
    Returns (http_status, error_message_or_none).
    """
    if not _problem_exists(problem_id):
        return 400, f"problem_id {problem_id} not found"
    try:
        data = _load_progress_dict()
        key = str(problem_id)
        if solved:
            entry = data.get(key)
            if not isinstance(entry, dict):
                entry = {}
            entry["status"] = "solved"
            entry["last_reviewed_at"] = datetime.datetime.now(
                tz=datetime.timezone.utc
            ).isoformat()
            data[key] = entry
        else:
            entry = data.get(key)
            if isinstance(entry, dict) and entry.get("notes"):
                entry["status"] = "not-started"
                entry["last_reviewed_at"] = datetime.datetime.now(
                    tz=datetime.timezone.utc
                ).isoformat()
                data[key] = entry
            else:
                data.pop(key, None)
        _atomic_write_text(
            PROGRESS_JSON,
            json.dumps(data, indent=2, ensure_ascii=False),
        )
        return 200, None
    except Exception as exc:
        return 500, str(exc)


def _apply_notes(problem_id: int, notes: str) -> tuple[int, str | None]:
    """
    Save or clear personal notes for the given problem_id in progress.json.
    Returns (http_status, error_message_or_none).
    """
    if not _problem_exists(problem_id):
        return 400, f"problem_id {problem_id} not found"
    try:
        data = _load_progress_dict()
        key = str(problem_id)
        cleaned = notes.strip()
        existing = data.get(key)
        entry = existing if isinstance(existing, dict) else {}
        if cleaned:
            entry.setdefault("status", "not-started")
            entry["notes"] = notes
            entry["last_reviewed_at"] = datetime.datetime.now(
                tz=datetime.timezone.utc
            ).isoformat()
            data[key] = entry
        else:
            entry.pop("notes", None)
            if entry.get("status") == "solved":
                entry["last_reviewed_at"] = datetime.datetime.now(
                    tz=datetime.timezone.utc
                ).isoformat()
                data[key] = entry
            else:
                data.pop(key, None)
        _atomic_write_text(
            PROGRESS_JSON,
            json.dumps(data, indent=2, ensure_ascii=False),
        )
        return 200, None
    except Exception as exc:
        return 500, str(exc)


def _git_push() -> tuple[int, str]:
    """
    Rebuild progress-free problems.html, stage problems.json + problems.html, commit, push.
    Returns (returncode, combined_output).
    """
    _regen_html()
    lines: list[str] = []

    def run(cmd: list[str]) -> int:
        result = subprocess.run(
            cmd,
            cwd=HERE,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        lines.append(f"$ {' '.join(cmd)}")
        if result.stdout:
            lines.append(result.stdout.rstrip())
        if result.stderr:
            lines.append(result.stderr.rstrip())
        return result.returncode

    rc = run(["git", "add", "problems.json", "problems.html"])
    if rc != 0:
        return rc, "\n".join(lines)

    status = subprocess.run(
        ["git", "status", "--porcelain", "problems.json", "problems.html"],
        cwd=HERE,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if not status.stdout.strip():
        lines.append("Nothing to commit — already up to date.")
        return 0, "\n".join(lines)

    rc = run(["git", "commit", "-m", "manual: update practice links via viewer"])
    if rc != 0:
        return rc, "\n".join(lines)

    rc = run(["git", "push", "origin", "main"])
    return rc, "\n".join(lines)


# ── HTTP handler ───────────────────────────────────────────────────────────


class Handler(BaseHTTPRequestHandler):
    """Minimal JSON API handler."""

    def log_message(self, fmt, *args):
        print(f"  {self.address_string()} — {fmt % args}")

    # ── CORS pre-flight ──────────────────────────────────────────────────

    def do_OPTIONS(self):
        self._send_cors(200, b"")

    # ── routes ───────────────────────────────────────────────────────────

    def do_GET(self):
        if self.path == "/api/health":
            self._json(
                200,
                {
                    "status": "ok",
                    "features": ["progress", "link", "solved", "notes", "push"],
                },
            )
        elif self.path == "/api/progress":
            try:
                self._json(200, _load_progress_dict())
            except Exception as exc:
                self._json(500, {"error": str(exc)})
        else:
            self._json(404, {"error": "not found"})

    def do_PATCH(self):
        if self.path == "/api/link":
            body = self._read_json()
            if body is None:
                return
            pid = body.get("problem_id")
            raw_url = body.get("url", "")
            if not _is_valid_int_id(pid):
                self._json(400, {"error": "'problem_id' must be an integer"})
                return
            if not isinstance(raw_url, str):
                self._json(400, {"error": "'url' must be a string"})
                return
            err = _apply_link(pid, raw_url.strip())
            if err:
                self._json(400, {"error": err})
            else:
                self._json(200, {"ok": True})
        elif self.path == "/api/solved":
            body = self._read_json()
            if body is None:
                return
            pid = body.get("problem_id")
            solved = body.get("solved")
            if not _is_valid_int_id(pid):
                self._json(400, {"error": "'problem_id' must be an integer"})
                return
            if not isinstance(solved, bool):
                self._json(400, {"error": "'solved' must be a boolean"})
                return
            status_code, err = _apply_solved(pid, solved)
            if err:
                self._json(status_code, {"error": err})
            else:
                self._json(200, {"ok": True})
        elif self.path == "/api/notes":
            body = self._read_json()
            if body is None:
                return
            pid = body.get("problem_id")
            notes = body.get("notes")
            if not _is_valid_int_id(pid):
                self._json(400, {"error": "'problem_id' must be an integer"})
                return
            if not isinstance(notes, str):
                self._json(400, {"error": "'notes' must be a string"})
                return
            status_code, err = _apply_notes(pid, notes)
            if err:
                self._json(status_code, {"error": err})
            else:
                self._json(200, {"ok": True})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/push":
            self._json(404, {"error": "not found"})
            return
        rc, output = _git_push()
        if rc == 0:
            self._json(200, {"ok": True, "output": output})
        else:
            self._json(500, {"error": output})

    # ── helpers ──────────────────────────────────────────────────────────

    def _read_json(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                self._json(400, {"error": "request body must be a JSON object"})
                return None
            return parsed
        except Exception as exc:
            self._json(400, {"error": f"invalid JSON: {exc}"})
            return None

    def _json(self, code: int, body: dict[str, Any]) -> None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self._send_cors(code, payload, "application/json")

    def _send_cors(self, code: int, body: bytes, content_type: str = "text/plain") -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, PATCH, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        if body:
            self.wfile.write(body)


# ── entry point ────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=5050, help="Port to listen on (default 5050)")
    args = ap.parse_args(argv)

    server = HTTPServer(("127.0.0.1", args.port), Handler)
    print(f"✓ API server running on http://127.0.0.1:{args.port}")
    print("  GET   /api/health   — health check")
    print("  GET   /api/progress — read local progress.json")
    print("  PATCH /api/link     — update a practice URL")
    print("  PATCH /api/solved   — mark / unmark a problem as solved")
    print("  PATCH /api/notes    — save / clear per-question notes")
    print("  POST  /api/push     — git commit + push origin main")
    print("  Ctrl-C to stop.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n· stopped.")


if __name__ == "__main__":
    main()
