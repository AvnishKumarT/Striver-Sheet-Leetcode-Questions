"""Unit and integration tests for generate_html.py and api_server.py."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import api_server
import generate_html


SAMPLE_PROBLEMS = {
    "scraped_at": "2026-06-13T00:00:00+00:00",
    "totals": {"problems": 3, "lectures": 2},
    "steps": [
        {
            "step_no": 1,
            "step_title": "Basics",
            "lectures": [
                {
                    "lecture_no": 1,
                    "lecture_title": "Intro",
                    "problems": [
                        {
                            "id": 101,
                            "title": "Two <Sum> & Friends",
                            "difficulty": "Easy",
                            "practice_url": "https://leetcode.com/problems/two-sum/",
                            "youtube_url": "https://youtu.be/UXDSeD9mN-k",
                            "article_url": "https://takeuforward.org/data-structure/two-sum/",
                        },
                        {
                            "id": 102,
                            "title": "XSS Link Attempt",
                            "difficulty": "Medium",
                            "practice_url": "javascript:alert(1)",
                            "youtube_url": "javascript:evil()",
                            "article_url": "data:text/html,<script>alert(1)</script>",
                        },
                    ],
                },
                {
                    "lecture_no": 2,
                    "lecture_title": "Solo",
                    "problems": [
                        {
                            "id": 103,
                            "title": "Reverse String",
                            "difficulty": "Easy",
                            "practice_url": None,
                        }
                    ],
                },
            ],
        }
    ],
}


class GenerateHtmlTests(unittest.TestCase):
    def test_is_safe_http_url(self):
        self.assertTrue(generate_html.is_safe_http_url("https://leetcode.com/problems/two-sum/"))
        self.assertTrue(generate_html.is_safe_http_url("http://example.com/path"))
        self.assertFalse(generate_html.is_safe_http_url("javascript:alert(1)"))
        self.assertFalse(generate_html.is_safe_http_url("JAVASCRIPT:alert(1)"))
        self.assertFalse(generate_html.is_safe_http_url("data:text/html,hi"))
        self.assertFalse(generate_html.is_safe_http_url("https:///no-host"))
        self.assertFalse(generate_html.is_safe_http_url(""))
        self.assertFalse(generate_html.is_safe_http_url(None))

    def test_build_default_is_progress_free_and_sanitizes_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            p_path = Path(tmp) / "problems.json"
            p_path.write_text(json.dumps(SAMPLE_PROBLEMS), encoding="utf-8")

            html_out = generate_html.build(p_path)
            self.assertNotIn('data-solved="true"', html_out)
            self.assertNotIn("javascript:alert(1)", html_out)
            self.assertNotIn("javascript:evil()", html_out)
            self.assertNotIn("data:text/html", html_out)
            self.assertIn("Two &lt;Sum&gt; &amp; Friends", html_out)
            self.assertIn('<td class="title-col">', html_out)
            self.assertIn("0/3 solved", html_out)
            self.assertIn("3 left", html_out)
            self.assertIn("0/2 solved · 2 left", html_out)
            self.assertIn("0/1 solved · 1 left", html_out)
            self.assertIn('id="sheet-bar-fill"', html_out)
            self.assertIn("step-bar-fill", html_out)
            self.assertIn("lecture-bar-fill", html_out)
            self.assertNotIn("\\u270f", html_out)
            self.assertNotIn("\\U0001f517", html_out)

    def test_build_with_explicit_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            p_path = Path(tmp) / "problems.json"
            prog_path = Path(tmp) / "progress.json"
            p_path.write_text(json.dumps(SAMPLE_PROBLEMS), encoding="utf-8")
            prog_path.write_text(
                json.dumps({"103": {"status": "solved"}}), encoding="utf-8"
            )

            html_out = generate_html.build(p_path, prog_path)
            self.assertEqual(html_out.count('data-solved="true"'), 1)
            self.assertIn("1/3 solved", html_out)
            self.assertIn("2 left", html_out)
            self.assertIn('<details class="lecture complete" data-lecture-no="2" open>', html_out)
            self.assertIn("1/1 solved · 0 left", html_out)
            self.assertIn("width: 100.0%", html_out)

    def test_load_progress_raises_on_corrupt_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "progress.json"
            bad.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                generate_html.load_progress(bad)


class ApiServerTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp_dir = Path(self._tmp.name)
        self.problems_path = tmp_dir / "problems.json"
        self.html_path = tmp_dir / "problems.html"
        self.progress_path = tmp_dir / "progress.json"
        self.problems_path.write_text(json.dumps(SAMPLE_PROBLEMS), encoding="utf-8")

        self._patches = [
            mock.patch.object(api_server, "PROBLEMS_JSON", self.problems_path),
            mock.patch.object(api_server, "PROBLEMS_HTML", self.html_path),
            mock.patch.object(api_server, "PROGRESS_JSON", self.progress_path),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def test_apply_link_validates_scheme_and_builds_progress_free_html(self):
        # Seed personal progress to ensure _apply_link does NOT leak it into HTML
        self.progress_path.write_text(
            json.dumps({"101": {"status": "solved"}}), encoding="utf-8"
        )

        # Reject javascript: URL
        err = api_server._apply_link(103, "javascript:alert(1)")
        self.assertIsNotNone(err)
        self.assertIn("http", err)

        # Accept valid https URL
        err = api_server._apply_link(103, "https://leetcode.com/problems/reverse-string/")
        self.assertIsNone(err)
        saved = json.loads(self.problems_path.read_text(encoding="utf-8"))
        p103 = saved["steps"][0]["lectures"][1]["problems"][0]
        self.assertEqual(p103["practice_url"], "https://leetcode.com/problems/reverse-string/")
        self.assertEqual(p103["practice_url_source"], "manual")
        self.assertTrue(self.html_path.exists())
        self.assertNotIn('data-solved="true"', self.html_path.read_text(encoding="utf-8"))
        self.assertFalse((self.problems_path.with_suffix(".json.tmp")).exists())

    def test_apply_solved_atomic_and_decoupled_from_html_regen(self):
        with mock.patch.object(api_server, "_regen_html") as mock_regen:
            code, err = api_server._apply_solved(101, True)
            self.assertEqual((code, err), (200, None))
            mock_regen.assert_not_called()

            prog = json.loads(self.progress_path.read_text(encoding="utf-8"))
            self.assertEqual(prog["101"]["status"], "solved")
            self.assertFalse((self.progress_path.with_suffix(".json.tmp")).exists())

            # Preserve notes if problem is unmarked
            prog["101"]["notes"] = "use hash map"
            self.progress_path.write_text(json.dumps(prog), encoding="utf-8")

            code, err = api_server._apply_solved(101, False)
            self.assertEqual((code, err), (200, None))
            prog2 = json.loads(self.progress_path.read_text(encoding="utf-8"))
            self.assertEqual(prog2["101"]["status"], "not-started")
            self.assertEqual(prog2["101"]["notes"], "use hash map")

            # Unknown problem_id rejected
            code, err = api_server._apply_solved(999999, True)
            self.assertEqual(code, 400)
            self.assertIsNotNone(err)

    def test_apply_notes_save_clear_and_preserve_solved(self):
        # Save note on unsolved problem
        code, err = api_server._apply_notes(102, "Use two pointers; O(n) time")
        self.assertEqual((code, err), (200, None))
        prog = json.loads(self.progress_path.read_text(encoding="utf-8"))
        self.assertEqual(prog["102"]["notes"], "Use two pointers; O(n) time")
        self.assertEqual(prog["102"]["status"], "not-started")
        self.assertFalse((self.progress_path.with_suffix(".json.tmp")).exists())

        # Clear note on unsolved problem removes entry cleanly
        code, err = api_server._apply_notes(102, "   ")
        self.assertEqual((code, err), (200, None))
        prog = json.loads(self.progress_path.read_text(encoding="utf-8"))
        self.assertNotIn("102", prog)

        # Save + clear note on solved problem preserves solved status
        api_server._apply_solved(101, True)
        code, err = api_server._apply_notes(101, "Hash map O(n)")
        self.assertEqual((code, err), (200, None))
        prog = json.loads(self.progress_path.read_text(encoding="utf-8"))
        self.assertEqual(prog["101"]["status"], "solved")
        self.assertEqual(prog["101"]["notes"], "Hash map O(n)")

        code, err = api_server._apply_notes(101, "")
        self.assertEqual((code, err), (200, None))
        prog = json.loads(self.progress_path.read_text(encoding="utf-8"))
        self.assertEqual(prog["101"]["status"], "solved")
        self.assertNotIn("notes", prog["101"])

        # Unknown problem rejected
        code, err = api_server._apply_notes(999999, "nope")
        self.assertEqual(code, 400)
        self.assertIsNotNone(err)

    def test_is_valid_int_id_rejects_booleans(self):
        self.assertTrue(api_server._is_valid_int_id(425))
        self.assertFalse(api_server._is_valid_int_id(True))
        self.assertFalse(api_server._is_valid_int_id(False))
        self.assertFalse(api_server._is_valid_int_id("425"))


if __name__ == "__main__":
    unittest.main()
