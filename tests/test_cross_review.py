"""The two-reviewer tool, driven with stand-in CLIs so that no model is called."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import cross_review  # noqa: E402

# Each stand-in records its arguments and prompt, then answers like the real CLI.
STAND_IN = """#!{python}
import json, pathlib, sys
here = pathlib.Path(__file__).resolve().parent
name = pathlib.Path(__file__).name
prompt = sys.stdin.read()
(here / (name + ".json")).write_text(json.dumps({{"argv": sys.argv[1:], "prompt": prompt}}))
{body}
"""
CLAUDE_OK = 'print(json.dumps({"is_error": False, "result": "claude says step 2 fails", "modelUsage": {"claude-x": {}}}))'
CLAUDE_ERROR = 'print(json.dumps({"is_error": True, "result": "Not logged in", "modelUsage": {}})); sys.exit(1)'
CODEX_OK = (
    'print("model: gpt-x", file=sys.stderr)\n'
    'pathlib.Path(sys.argv[sys.argv.index("--output-last-message") + 1]).write_text("codex says it holds")'
)
CODEX_SILENT = 'print("stream error", file=sys.stderr)'


@unittest.skipIf(os.name == "nt", "the stand-in CLIs are POSIX scripts")
class CrossReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="cross-review-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.study = self.root / "studies" / "2026-08_learn"
        (self.study / "learning").mkdir(parents=True)
        (self.study / "study.yaml").write_text("mode: interactive\n", encoding="utf-8")
        (self.study / "brief.md").write_text("# Brief\n", encoding="utf-8")
        self.answer = self.study / "learning" / "answer.md"
        self.answer.write_text("var = d_k\n", encoding="utf-8")
        for patch in (
            mock.patch.object(cross_review, "ROOT", self.root),
            mock.patch.dict(os.environ, {"PATH": str(self.bin), "CODEX_HOME": str(self.root / "codex-home")}),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def install(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text(STAND_IN.format(python=sys.executable, body=body), encoding="utf-8")
        path.chmod(0o755)

    def call(self, name: str) -> dict:
        return json.loads((self.bin / f"{name}.json").read_text(encoding="utf-8"))

    def run_tool(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cross_review.main(list(argv))
        return code, out.getvalue()

    def test_both_get_the_same_prompt_and_both_reports_are_saved(self) -> None:
        self.install("claude", CLAUDE_OK)
        self.install("codex", CODEX_OK)
        code, _ = self.run_tool("2026-08_learn", "learning/answer.md", "--focus", "is it d_k?")
        self.assertEqual(code, 0)
        claude, codex = self.call("claude"), self.call("codex")
        self.assertEqual(claude["prompt"], codex["prompt"])
        self.assertIn("studies/2026-08_learn/learning/answer.md", claude["prompt"])
        self.assertIn("is it d_k?", claude["prompt"])
        first = (self.study / "reviews" / "r1-claude.md").read_text(encoding="utf-8")
        second = (self.study / "reviews" / "r1-codex.md").read_text(encoding="utf-8")
        self.assertIn("claude says step 2 fails", first)
        self.assertIn("Model: claude-x", first)
        self.assertIn("codex says it holds", second)
        self.assertIn("Model: gpt-x", second)

    def test_reviewers_are_started_read_only(self) -> None:
        self.install("claude", CLAUDE_OK)
        self.install("codex", CODEX_OK)
        self.run_tool("2026-08_learn", "learning/answer.md")
        claude, codex = self.call("claude")["argv"], self.call("codex")["argv"]
        self.assertEqual(claude[claude.index("--tools") + 1], "Read,Grep,Glob")
        self.assertEqual(claude[claude.index("--permission-mode") + 1], "dontAsk")
        self.assertEqual(codex[codex.index("--sandbox") + 1], "read-only")
        self.assertIn("--safe-mode", claude)
        # The Codex sandbox does not cover MCP servers or plugins, so they must not load.
        self.assertIn("--ignore-user-config", codex)
        disabled = {codex[i + 1] for i, part in enumerate(codex) if part == "--disable"}
        self.assertLessEqual({"apps", "plugins", "hooks", "image_generation"}, disabled)
        self.assertIn("skills.include_instructions=false", codex)
        self.assertIn("--no-subagents", codex)
        self.assertIn('approval_policy="never"', codex)
        self.assertEqual(codex[codex.index("--web-search") + 1], "disabled")

    def test_only_model_and_effort_are_taken_from_the_codex_config(self) -> None:
        home = self.root / "codex-home"
        self.assertEqual(cross_review.codex_preferences(), [])
        home.mkdir()
        (home / "config.toml").write_text(
            'model = "gpt-x"\nmodel_reasoning_effort = "high"\n[mcp_servers.a]\ncommand = "a"\nmodel = "no"\n',
            encoding="utf-8",
        )
        self.assertEqual(cross_review.codex_preferences(), ["--model", "gpt-x", "--effort", "high"])

    def test_unreadable_output_from_one_reviewer_does_not_cost_the_other_report(self) -> None:
        self.install("codex", CODEX_OK)
        for body in (
            'sys.stdout.buffer.write(b"\\xff\\xfe not json")',
            'print("[1, 2]")',
            'print(json.dumps({"is_error": False, "result": "x", "modelUsage": 3}))',
        ):
            with self.subTest(body=body):
                self.install("claude", body)
                code, out = self.run_tool("2026-08_learn", "learning/answer.md")
                self.assertEqual(code, 1)
                self.assertIn("claude: no review", out)
                self.assertIn("-codex.md", out)

    def test_a_report_that_cannot_be_saved_is_printed_and_the_other_is_kept(self) -> None:
        self.install("claude", CLAUDE_OK)
        self.install("codex", CODEX_OK)
        save = cross_review.save

        def full_disk(report, *args):
            if report.reviewer == "claude":
                raise OSError("disk full")
            return save(report, *args)

        with mock.patch.object(cross_review, "save", full_disk):
            code, out = self.run_tool("2026-08_learn", "learning/answer.md")
        self.assertEqual(code, 1)
        self.assertIn("disk full", out)
        self.assertIn("claude says step 2 fails", out)
        self.assertTrue((self.study / "reviews" / "r1-codex.md").is_file())

    def test_a_report_with_a_broken_character_costs_neither_report(self) -> None:
        self.install("claude", 'print(\'{"is_error": false, "result": "step 2 \\\\ud83d fails", "modelUsage": {}}\')')
        self.install("codex", "import time; time.sleep(0.5)\n" + CODEX_OK)
        code, _ = self.run_tool("2026-08_learn", "learning/answer.md")
        self.assertEqual(code, 0)
        self.assertIn("step 2 ? fails", (self.study / "reviews" / "r1-claude.md").read_text(encoding="utf-8"))
        self.assertTrue((self.study / "reviews" / "r1-codex.md").is_file())

    def test_a_report_cut_short_by_the_disk_does_not_stay(self) -> None:
        reviews = self.study / "reviews"
        reviews.mkdir()

        def half_written(path: Path, text: str, **_: object) -> None:
            path.write_bytes(text[:20].encode())
            raise OSError("disk full")

        with mock.patch.object(Path, "write_text", half_written), self.assertRaises(OSError):
            cross_review.save(cross_review.Report("claude", text="mine"), reviews, 1, {}, "")
        self.assertEqual(list(reviews.iterdir()), [])

    def test_the_record_names_the_version_that_was_sent(self) -> None:
        before = cross_review.fingerprint(self.answer)
        self.install("claude", CLAUDE_OK)
        self.install("codex", f"pathlib.Path({str(self.answer)!r}).write_text('edited meanwhile')\n" + CODEX_OK)
        self.run_tool("2026-08_learn", "learning/answer.md")
        report = (self.study / "reviews" / "r1-codex.md").read_text(encoding="utf-8")
        self.assertIn(f"sha256 {before}; it changed during the review", report)

    def test_a_round_that_finished_meanwhile_is_not_overwritten(self) -> None:
        reviews = self.study / "reviews"
        reviews.mkdir()
        (reviews / "r1-claude.md").write_text("the other round\n", encoding="utf-8")
        path = cross_review.save(cross_review.Report("claude", text="mine"), reviews, 1, {}, "")
        self.assertEqual(path.name, "r2-claude.md")
        self.assertEqual((reviews / "r1-claude.md").read_text(encoding="utf-8"), "the other round\n")

    def test_a_mastery_attempt_is_reviewed_without_the_tutoring_history(self) -> None:
        attempt = self.study / "learning" / "attempts" / "mastery_x.md"
        attempt.parent.mkdir()
        attempt.write_text("answer\n", encoding="utf-8")
        for name, kept_closed in (("learning/attempts/mastery_x.md", True), ("learning/answer.md", False)):
            _, out = self.run_tool("2026-08_learn", name, "--dry-run")
            self.assertEqual("Do not open learning/journal.md" in out, kept_closed)
            # Any file of the study can lead a reviewer to the answer key.
            self.assertIn("do not quote or paraphrase the grading notes", out)
        (self.study / "study.yaml").write_text("mode: delegated\n", encoding="utf-8")
        _, out = self.run_tool("2026-08_learn", "learning/answer.md", "--dry-run")
        self.assertNotIn("grading notes", out)

    def test_a_missing_or_failing_reviewer_is_named_and_the_other_is_kept(self) -> None:
        self.install("claude", CLAUDE_OK)
        code, out = self.run_tool("2026-08_learn", "learning/answer.md")
        self.assertEqual(code, 1)
        self.assertIn("codex: no review (the codex CLI is not installed)", out)
        self.assertTrue((self.study / "reviews" / "r1-claude.md").is_file())
        self.assertFalse((self.study / "reviews" / "r1-codex.md").exists())

        self.install("claude", CLAUDE_ERROR)
        self.install("codex", CODEX_SILENT)
        code, out = self.run_tool("2026-08_learn", "learning/answer.md")
        self.assertEqual(code, 1)
        self.assertIn("claude: no review (Not logged in)", out)
        self.assertIn("codex: no review (stream error)", out)
        self.assertEqual(len(list((self.study / "reviews").iterdir())), 1)

    def test_rounds_do_not_overwrite_each_other(self) -> None:
        self.install("claude", CLAUDE_OK)
        self.install("codex", CODEX_OK)
        (self.study / "reviews").mkdir()
        (self.study / "reviews" / "r4-agent.md").write_text("older\n", encoding="utf-8")
        self.run_tool("2026-08_learn", "learning/answer.md")
        self.assertTrue((self.study / "reviews" / "r5-claude.md").is_file())

    def test_a_slow_reviewer_times_out(self) -> None:
        self.install("claude", "import time; time.sleep(30)")
        report = cross_review.ask("claude", "prompt", timeout=1)
        self.assertIn("no answer within 1 seconds", report.error)

    def test_interactive_study_needs_a_named_file(self) -> None:
        with self.assertRaises(SystemExit) as caught:
            self.run_tool("2026-08_learn")
        self.assertIn("name the file", str(caught.exception))

    def test_draft_is_the_default_for_a_delegated_study(self) -> None:
        (self.study / "study.yaml").write_text("mode: delegated\n", encoding="utf-8")
        (self.study / "report").mkdir()
        (self.study / "report" / "main.tex").write_text("x\n", encoding="utf-8")
        files, study = cross_review.resolve(["2026-08_learn"])
        self.assertEqual([f.name for f in files], ["main.tex"])
        self.assertEqual(study, self.study)

    def test_files_outside_the_repository_are_refused(self) -> None:
        with tempfile.NamedTemporaryFile(suffix=".md") as outside:
            with self.assertRaises(SystemExit) as caught:
                self.run_tool("2026-08_learn", outside.name)
        self.assertIn("outside this repository", str(caught.exception))

    def test_a_note_outside_any_study_is_reviewed_under_the_inbox(self) -> None:
        self.install("claude", CLAUDE_OK)
        self.install("codex", CODEX_OK)
        note = self.root / "shared" / "inbox" / "n.md"
        note.parent.mkdir(parents=True)
        note.write_text("answer\n", encoding="utf-8")
        code, _ = self.run_tool("shared/inbox/n.md")
        self.assertEqual(code, 0)
        self.assertTrue((note.parent / "reviews" / "r1-codex.md").is_file())

    def test_dry_run_calls_nobody(self) -> None:
        self.install("claude", CLAUDE_OK)
        self.install("codex", CODEX_OK)
        code, out = self.run_tool("2026-08_learn", "learning/answer.md", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("learning/answer.md", out)
        self.assertFalse((self.bin / "claude.json").exists())
        self.assertFalse((self.study / "reviews").exists())


if __name__ == "__main__":
    unittest.main()
