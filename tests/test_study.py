from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_all  # noqa: E402
import study  # noqa: E402
from new_study import copy_templates  # noqa: E402

INTERACTIVE_CONFIG = {
    "mode": "interactive",
    "intent": "understand",
    "assurance": "grounded",
    "methodology": "source-only",
    "deliverables": ["learning-note"],
}
DELEGATED_CONFIG = {
    "mode": "delegated",
    "intent": "survey",
    "assurance": "grounded",
    "methodology": "source-only",
    "deliverables": ["report"],
}
PAPER_READING_CONFIG = {
    "mode": "paper-reading",
    "intent": "understand",
    "assurance": "grounded",
    "methodology": "source-only",
    "deliverables": ["slides"],
}


def scaffold(tmp: Path, name: str, config: dict) -> Path:
    study_dir = tmp / name
    study_dir.mkdir(parents=True)
    copy_templates(study_dir, name, name.replace("_", " ").replace("-", " "), config)
    return study_dir


class StudyCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="study-cli-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.interactive = scaffold(self.tmp, "2026-08_pilot", INTERACTIVE_CONFIG)
        self.delegated = scaffold(self.tmp, "2026-08_survey", DELEGATED_CONFIG)
        self.paper_reading = scaffold(self.tmp, "2026-08_paper", PAPER_READING_CONFIG)

    def read_manifest(self, study_dir: Path) -> str:
        return (study_dir / "study.yaml").read_text(encoding="utf-8")

    def read_events(self, study_dir: Path) -> list[dict]:
        events = study_dir / "events.jsonl"
        if not events.is_file():
            return []
        return [json.loads(line) for line in events.read_text(encoding="utf-8").splitlines() if line]

    def test_status_prints_mode_and_next_action(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_status(self.interactive), 0)
        text = out.getvalue()
        self.assertIn("mode: interactive", text)
        self.assertIn("status: scoped", text)
        self.assertIn("mastery_approved", text)
        self.assertIn("next:", text)
        self.assertIn("allowed transitions: assessing, closed, diagnosing, learning, practicing", text)

    def test_approve_flips_gate_and_records_event(self) -> None:
        self.assertEqual(study.cmd_approve(self.interactive, "scope", "checked brief and budgets"), 0)
        self.assertIn("scope_approved: true", self.read_manifest(self.interactive))
        events = self.read_events(self.interactive)
        approvals = [e for e in events if e.get("type") == "approval"]
        self.assertEqual(len(approvals), 1)
        record = approvals[0]
        self.assertEqual(record["gate"], "scope_approved")
        self.assertEqual(record["note"], "checked brief and budgets")
        self.assertEqual(record["actor"], "human")
        self.assertIn("ts", record)

    def test_approve_records_evidence_and_reopen_condition(self) -> None:
        study.cmd_approve(
            self.interactive,
            "scope",
            "checked",
            evidence="brief.md budgets and stop rule",
            reopen="source budget changes",
        )
        record = self.read_events(self.interactive)[-1]
        self.assertEqual(record["evidence_inspected"], "brief.md budgets and stop rule")
        self.assertEqual(record["reopen_condition"], "source budget changes")

    def test_approve_full_gate_name(self) -> None:
        self.assertEqual(study.cmd_approve(self.delegated, "sources_approved", "packet complete"), 0)
        self.assertIn("sources_approved: true", self.read_manifest(self.delegated))

    def test_approve_rejects_foreign_gate(self) -> None:
        with self.assertRaises(SystemExit):
            study.cmd_approve(self.interactive, "sources", "n/a")
        self.assertIn("scope_approved: false", self.read_manifest(self.interactive))

    def test_approve_rejects_already_approved(self) -> None:
        study.cmd_approve(self.interactive, "evidence", "first")
        with self.assertRaises(SystemExit):
            study.cmd_approve(self.interactive, "evidence", "again")

    def test_changed_target_is_logged_instead_of_refused(self) -> None:
        study.cmd_approve(self.interactive, "scope", "derive the scale")
        self.assertEqual(study.cmd_approve(self.interactive, "scope", "explain it to a colleague"), 0)
        events = self.read_events(self.interactive)
        self.assertEqual([e["type"] for e in events[-2:]], ["approval", "scope-change"])
        self.assertEqual(events[-1]["note"], "explain it to a colleague")
        self.assertIn("scope_approved: true", self.read_manifest(self.interactive))

    def test_changed_target_withdraws_earlier_approvals(self) -> None:
        self.answer_assessment()
        study.cmd_approve(self.interactive, "evidence", "sources hold")
        study.cmd_approve(self.interactive, "mastery", "accepted")
        study.cmd_approve(self.interactive, "scope", "same target, said again")
        self.assertIn("mastery_approved: true", self.read_manifest(self.interactive))
        self.write_mastery_task(task="Derive something else.")
        study.cmd_approve(self.interactive, "scope", "a new target")
        text = self.read_manifest(self.interactive)
        self.assertIn("mastery_approved: false", text)
        self.assertIn("evidence_approved: false", text)
        self.assertEqual(self.read_events(self.interactive)[-1]["type"], "approval-withdrawn")

    def test_approval_says_who_recorded_it(self) -> None:
        study.main(["approve", str(self.interactive), "evidence", "--note", "learner: yes", "--recorded-by", "agent"])
        record = self.read_events(self.interactive)[-1]
        self.assertEqual((record["actor"], record["recorded_by"]), ("human", "agent"))

    def test_approve_rejects_na_gate(self) -> None:
        with self.assertRaises(SystemExit):
            study.cmd_approve(self.interactive, "experiments", "n/a")

    def test_approve_via_main(self) -> None:
        self.assertEqual(study.main(["approve", str(self.interactive), "evidence", "--note", "packet grounded"]), 0)
        self.assertIn("evidence_approved: true", self.read_manifest(self.interactive))

    def test_approve_writes_default_verdict(self) -> None:
        study.cmd_approve(self.interactive, "scope", "checked")
        self.assertIn('last_gate_verdict: "PASS"', self.read_manifest(self.interactive))
        record = [e for e in self.read_events(self.interactive) if e.get("type") == "approval"][-1]
        self.assertEqual(record["verdict"], "PASS")

    def test_approve_writes_explicit_verdict(self) -> None:
        argv = ["approve", str(self.interactive), "scope", "--note", "checked", "--verdict", "CONDITIONAL"]
        self.assertEqual(study.main(argv), 0)
        self.assertIn('last_gate_verdict: "CONDITIONAL"', self.read_manifest(self.interactive))

    def test_approve_verdict_satisfies_done_requirement(self) -> None:
        done = self.make_done_delegated(cleaned=False)
        self.assertEqual(study.cmd_approve(done, "review", "sign-off recorded"), 0)
        self.assertEqual(check_all.validate_manifest(done / "study.yaml"), [])

    def test_status_set_valid_transition(self) -> None:
        study.cmd_approve(self.interactive, "scope", "contract right")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_status_set(self.interactive, "diagnosing", "baseline recorded"), 0)
        self.assertIn("status: diagnosing", self.read_manifest(self.interactive))
        transitions = [e for e in self.read_events(self.interactive) if e.get("type") == "transition"]
        self.assertEqual(transitions[-1]["from"], "scoped")
        self.assertEqual(transitions[-1]["to"], "diagnosing")

    def test_status_set_rejects_invalid_transition(self) -> None:
        with self.assertRaises(SystemExit):
            study.cmd_status_set(self.interactive, "retained", "skip ahead")
        self.assertIn("status: scoped", self.read_manifest(self.interactive))

    def test_status_set_enforces_gate_precondition(self) -> None:
        with self.assertRaises(SystemExit):
            study.cmd_status_set(self.interactive, "assessing", "scope not approved yet")
        self.assertIn("status: scoped", self.read_manifest(self.interactive))

    def test_status_set_delegated_drafting_requires_gates(self) -> None:
        for transition in ("gathering", "summarizing"):
            study.cmd_status_set(self.delegated, transition, "advancing")
        with self.assertRaises(SystemExit):
            study.cmd_status_set(self.delegated, "drafting", "notes not approved")
        study.cmd_approve(self.delegated, "sources", "packet complete")
        study.cmd_approve(self.delegated, "notes", "notes reviewed")
        self.assertEqual(study.cmd_status_set(self.delegated, "drafting", "gates approved"), 0)
        self.assertIn("status: drafting", self.read_manifest(self.delegated))

    def test_status_set_experimental_drafting_requires_experiments_gate(self) -> None:
        config = dict(DELEGATED_CONFIG, methodology="experimental", deliverables=["report"])
        experimental = scaffold(self.tmp, "2026-08_experimental", config)
        study.cmd_status_set(experimental, "gathering", "advancing")
        study.cmd_status_set(experimental, "summarizing", "advancing")
        study.cmd_status_set(experimental, "experimenting", "advancing")
        study.cmd_approve(experimental, "sources", "ok")
        study.cmd_approve(experimental, "notes", "ok")
        with self.assertRaises(SystemExit):
            study.cmd_status_set(experimental, "drafting", "experiments gate still pending")
        study.cmd_approve(experimental, "experiments", "runs reviewed")
        self.assertEqual(study.cmd_status_set(experimental, "drafting", "all gates approved"), 0)

    def test_status_set_refuses_experimenting_for_source_only(self) -> None:
        study.cmd_status_set(self.delegated, "gathering", "advancing")
        study.cmd_status_set(self.delegated, "summarizing", "advancing")
        with self.assertRaises(SystemExit):
            study.cmd_status_set(self.delegated, "experimenting", "source-only study")
        self.assertIn("status: summarizing", self.read_manifest(self.delegated))

    def test_status_set_allows_experimenting_for_experimental(self) -> None:
        config = dict(DELEGATED_CONFIG, methodology="experimental")
        experimental = scaffold(self.tmp, "2026-08_exp", config)
        study.cmd_status_set(experimental, "gathering", "advancing")
        study.cmd_status_set(experimental, "summarizing", "advancing")
        self.assertEqual(study.cmd_status_set(experimental, "experimenting", "methodology runs experiments"), 0)
        self.assertIn("status: experimenting", self.read_manifest(experimental))

    def walk_interactive_to_assessing(self, study_dir: Path) -> None:
        self.answer_assessment(study_dir)
        study.cmd_status_set(study_dir, "diagnosing", "baseline recorded")
        study.cmd_approve(study_dir, "evidence", "packet grounded")
        study.cmd_status_set(study_dir, "learning", "path planned")
        study.cmd_status_set(study_dir, "practicing", "practice administered")
        study.cmd_status_set(study_dir, "assessing", "practice complete")

    def test_retained_requires_experiments_gate_for_experimental(self) -> None:
        config = dict(INTERACTIVE_CONFIG, methodology="experimental")
        experimental = scaffold(self.tmp, "2026-08_exp_interactive", config)
        self.walk_interactive_to_assessing(experimental)
        study.cmd_approve(experimental, "mastery", "demonstrated")
        with self.assertRaises(SystemExit):
            study.cmd_status_set(experimental, "retained", "experiments gate still pending")
        self.assertIn("status: assessing", self.read_manifest(experimental))
        study.cmd_approve(experimental, "experiments", "runs reviewed")
        self.assertEqual(study.cmd_status_set(experimental, "retained", "all gates approved"), 0)
        self.assertIn("status: retained", self.read_manifest(experimental))

    def test_retained_allows_na_experiments_gate(self) -> None:
        self.walk_interactive_to_assessing(self.interactive)
        study.cmd_approve(self.interactive, "mastery", "demonstrated")
        self.assertEqual(study.cmd_status_set(self.interactive, "retained", "mastery approved"), 0)
        self.assertIn("status: retained", self.read_manifest(self.interactive))

    def test_paper_reading_lifecycle_enforces_each_gate(self) -> None:
        study.cmd_status_set(self.paper_reading, "gathering", "acquire target")
        with self.assertRaises(SystemExit):
            study.cmd_status_set(self.paper_reading, "analyzing", "paper not approved")
        study.cmd_approve(self.paper_reading, "paper", "identity and snapshot checked")
        study.cmd_status_set(self.paper_reading, "analyzing", "paper approved")
        with self.assertRaises(SystemExit):
            study.cmd_status_set(self.paper_reading, "presenting", "analysis pending")
        study.cmd_approve(self.paper_reading, "analysis", "claim map checked")
        study.cmd_status_set(self.paper_reading, "presenting", "analysis approved")
        with self.assertRaises(SystemExit):
            study.cmd_status_set(self.paper_reading, "review", "deck pending")
        study.cmd_approve(self.paper_reading, "deck", "rendered slides checked")
        self.assertEqual(study.cmd_status_set(self.paper_reading, "review", "deck approved"), 0)

    def test_paper_reading_status_uses_mode_specific_next_action(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            study.cmd_status(self.paper_reading)
        text = out.getvalue()
        self.assertIn("mode: paper-reading", text)
        self.assertIn("/read-paper", text)
        self.assertIn("paper_approved", text)

    def test_status_set_backward_transition_allowed(self) -> None:
        study.cmd_approve(self.interactive, "scope", "ok")
        study.cmd_status_set(self.interactive, "diagnosing", "baseline")
        study.cmd_approve(self.interactive, "evidence", "packet grounded")
        study.cmd_status_set(self.interactive, "learning", "path planned")
        self.assertEqual(study.cmd_status_set(self.interactive, "diagnosing", "re-diagnose weak prerequisite"), 0)

    def test_status_set_delegated_backward_edges(self) -> None:
        study.cmd_status_set(self.delegated, "gathering", "advancing")
        self.assertEqual(study.cmd_status_set(self.delegated, "proposed", "restart contract"), 0)
        study.cmd_status_set(self.delegated, "gathering", "advancing")
        study.cmd_status_set(self.delegated, "summarizing", "advancing")
        study.cmd_approve(self.delegated, "sources", "packet complete")
        study.cmd_approve(self.delegated, "notes", "notes reviewed")
        study.cmd_status_set(self.delegated, "drafting", "gates approved")
        self.assertEqual(study.cmd_status_set(self.delegated, "summarizing", "fix a note"), 0)
        study.cmd_status_set(self.delegated, "drafting", "resume drafting")
        study.cmd_approve(self.delegated, "draft", "draft read")
        study.cmd_status_set(self.delegated, "review", "draft approved")
        self.assertEqual(study.cmd_status_set(self.delegated, "gathering", "reopen source packet"), 0)

    def test_status_set_interactive_backward_edges(self) -> None:
        study.cmd_approve(self.interactive, "scope", "ok")
        study.cmd_status_set(self.interactive, "diagnosing", "baseline")
        self.assertEqual(study.cmd_status_set(self.interactive, "scoped", "re-scope the contract"), 0)
        study.cmd_status_set(self.interactive, "diagnosing", "baseline again")
        study.cmd_approve(self.interactive, "evidence", "packet grounded")
        study.cmd_status_set(self.interactive, "learning", "path planned")
        study.cmd_status_set(self.interactive, "practicing", "practice administered")
        self.assertEqual(study.cmd_status_set(self.interactive, "learning", "re-teach weak link"), 0)
        study.cmd_status_set(self.interactive, "practicing", "practice again")
        study.cmd_status_set(self.interactive, "assessing", "ready")
        self.assertEqual(study.cmd_status_set(self.interactive, "learning", "needs more teaching"), 0)

    def test_status_set_to_the_same_working_state_is_not_an_error(self) -> None:
        before = self.read_events(self.interactive)
        self.assertEqual(study.cmd_status_set(self.interactive, "scoped", "again"), 0)
        self.assertEqual(self.read_events(self.interactive), before)

    def test_status_set_rejects_terminal_state(self) -> None:
        # Interactive retained is genuinely terminal; only delegated done reopens.
        text = self.read_manifest(self.interactive).replace("status: scoped", "status: retained")
        (self.interactive / "study.yaml").write_text(text, encoding="utf-8")
        with self.assertRaises(SystemExit):
            study.cmd_status_set(self.interactive, "practicing", "reopen")
        self.assertIn("status: retained", self.read_manifest(self.interactive))

    def test_status_set_reopen_delegated_done_to_review(self) -> None:
        text = self.read_manifest(self.delegated).replace("status: proposed", "status: done")
        text = text.replace("draft_approved: false", "draft_approved: true")
        (self.delegated / "study.yaml").write_text(text, encoding="utf-8")
        self.assertEqual(study.cmd_status_set(self.delegated, "review", "reopen for refresh"), 0)
        self.assertIn("status: review", self.read_manifest(self.delegated))

    def test_status_set_reopen_requires_draft_gate(self) -> None:
        text = self.read_manifest(self.delegated).replace("status: proposed", "status: done")
        (self.delegated / "study.yaml").write_text(text, encoding="utf-8")
        with self.assertRaises(SystemExit):
            study.cmd_status_set(self.delegated, "review", "reopen without draft gate")
        self.assertIn("status: done", self.read_manifest(self.delegated))

    def make_done_delegated(self, cleaned: bool) -> Path:
        text = self.read_manifest(self.delegated).replace("status: proposed", "status: done")
        text = text.replace("draft_approved: false", "draft_approved: true")
        if cleaned:
            text = text.replace('cleaned: ""', 'cleaned: "2026-08-21"')
        (self.delegated / "study.yaml").write_text(text, encoding="utf-8")
        return self.delegated

    def test_reopen_interactive_is_terminal(self) -> None:
        for status, expected in (("retained", "stay terminal"), ("closed", "status-set 2026-08_pilot learning")):
            with self.subTest(status=status):
                manifest = self.interactive / "study.yaml"
                original = self.read_manifest(self.interactive)
                manifest.write_text(original.replace("status: scoped", f"status: {status}"), encoding="utf-8")
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(study.cmd_reopen(self.interactive), 0)
                self.assertIn(expected, out.getvalue())
                manifest.write_text(original, encoding="utf-8")

    def test_reopen_reports_recoverable_archive(self) -> None:
        done = self.make_done_delegated(cleaned=True)
        (done / "archive.yaml").write_text(
            "archived_at: '2026-08-21'\n"
            "git_commit: abc123\n"
            "removed:\n"
            "  - path: .research\n"
            "    size_kb: 1\n"
            "    files: 1\n"
            "    retrieve: git show abc123:studies/x/.research\n",
            encoding="utf-8",
        )
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_reopen(done), 0)
        self.assertIn("archive: 1 removed paths", out.getvalue())

    def test_reopen_flags_cleaned_study_without_archive(self) -> None:
        done = self.make_done_delegated(cleaned=True)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_reopen(done), 1)
        self.assertIn("no archive.yaml", out.getvalue())

    def test_reopen_fails_when_pinned_checkouts_are_broken(self) -> None:
        done = self.make_done_delegated(cleaned=False)
        (done / "sources" / "repos.yaml").write_text(
            "repos:\n"
            "  - key: missing\n"
            f"    path: {self.tmp / 'no-such-checkout'}\n"
            "    commit: abc123\n",
            encoding="utf-8",
        )
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_reopen(done), 1)
        self.assertIn("pinned checkouts no longer match", out.getvalue())

    def test_status_set_via_main(self) -> None:
        study.main(["approve", str(self.interactive), "scope", "--note", "ok"])
        self.assertEqual(study.main(["status-set", str(self.interactive), "diagnosing", "--note", "baseline recorded"]), 0)
        self.assertIn("status: diagnosing", self.read_manifest(self.interactive))

    def test_interactive_commands_reject_delegated(self) -> None:
        for command in ("practice", "assess", "revisit"):
            with self.subTest(command=command):
                with self.assertRaises(SystemExit):
                    study.main([command, str(self.delegated)])

    def test_practice_lists_no_items_yet(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_practice(self.interactive), 0)
        self.assertIn("no practice items", out.getvalue())

    def write_practice_item(self, name: str = "near-problem") -> Path:
        item = self.interactive / "learning" / "practice" / f"{name}.md"
        item.write_text(
            "# Near problem\n\n## Problem\n\nDerive the scale factor.\n\n"
            "## Hints\n\nThink about variance.\n\n## Solution\n\nDivide by sqrt(d_k).\n\n"
            "## Attempt record\n\nearlier try: divide by d_k\n",
            encoding="utf-8",
        )
        return item

    def record_baseline(self) -> None:
        (self.interactive / "learning" / "baseline.md").write_text(
            "# Baseline attempt\n\n## Task\n\nExplain the scale.\n\n"
            "## Summary of attempt\n\nLearner said: fuzzy, cannot recall.\n",
            encoding="utf-8",
        )

    def test_practice_lists_items(self) -> None:
        self.write_practice_item()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_practice(self.interactive), 0)
        self.assertIn("near-problem", out.getvalue())

    def test_practice_administers_problem_and_withholds_solution(self) -> None:
        self.write_practice_item()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_practice(self.interactive, item="near-problem"), 0)
        text = out.getvalue()
        self.assertIn("Derive the scale factor", text)
        self.assertNotIn("Divide by sqrt(d_k)", text)
        self.assertNotIn("Think about variance", text)
        self.assertNotIn("earlier try", text)
        self.assertIn("withheld", text)

    def test_practice_unknown_item_fails(self) -> None:
        self.write_practice_item()
        with self.assertRaises(SystemExit):
            study.cmd_practice(self.interactive, item="nope")

    def write_mastery_task(self, study_dir: Path | None = None, task: str = "Derive it unaided.") -> None:
        ((study_dir or self.interactive) / "learning" / "mastery.md").write_text(
            f"# Mastery record\n\n## Mastery task\n\n{task}\n\n## Part B\n\nThen say when it fails.\n\n"
            "## What counts as demonstrated\n\nEach step follows from the one before.\n\n"
            "## Grading notes\n\nAccept only a variance argument.\n\n"
            "## Capabilities\n\n| derive | no | earlier answer: divide by d_k |\n",
            encoding="utf-8",
        )

    def attempts(self, study_dir: Path | None = None) -> list[Path]:
        return study.attempts_of(study_dir or self.interactive)

    def answer_assessment(
        self, study_dir: Path | None = None, help_used: str = "none", verdict: str = "pass: each step is there"
    ) -> Path:
        """Take an assessment the way the learner, the main session, and the assessor would."""
        directory = study_dir or self.interactive
        self.write_mastery_task(directory)
        with contextlib.redirect_stdout(io.StringIO()):
            study.cmd_approve(directory, "scope", "learner: yes, that task")
            study.cmd_assess(directory)
        record = self.attempts(directory)[-1]
        text = record.read_text(encoding="utf-8")
        for old, new in (
            ("[fill in after the answer: none, or what help was given]", help_used),
            (study.RESPONSE_PLACEHOLDER, "The variance is d_k.\n\n## So\n\ndivide by its root."),
            ("[pass | needs-practice] [rationale; on needs-practice name the weakest capability]", verdict),
        ):
            self.assertIn(old, text)
            text = text.replace(old, new)
        record.write_text(text, encoding="utf-8")
        return record

    def test_assess_refuses_until_task_and_criterion_are_written(self) -> None:
        study.cmd_approve(self.interactive, "scope", "a goal, but no task yet")
        with self.assertRaises(SystemExit) as caught:
            study.cmd_assess(self.interactive)
        self.assertIn("no mastery task", str(caught.exception))
        for criterion in ("", "\n\n## What counts as demonstrated\n\n<!-- later -->\n"):
            (self.interactive / "learning" / "mastery.md").write_text(
                f"# Mastery record\n\n## Mastery task\n\nDerive it.{criterion}", encoding="utf-8"
            )
            with self.assertRaises(SystemExit) as caught:
                study.cmd_assess(self.interactive)
            self.assertIn("no agreed criterion", str(caught.exception))
        self.assertEqual(self.attempts(), [])

    def test_assess_refuses_a_task_the_learner_has_not_agreed_to(self) -> None:
        self.write_mastery_task()
        with self.assertRaises(SystemExit) as caught:
            study.cmd_assess(self.interactive)
        self.assertIn("has not agreed", str(caught.exception))
        study.cmd_approve(self.interactive, "scope", "learner: yes")
        self.write_mastery_task(task="A harder one.")
        with self.assertRaises(SystemExit):
            study.cmd_assess(self.interactive)
        study.cmd_approve(self.interactive, "scope", "learner: yes to the harder one")
        self.assertEqual(study.cmd_assess(self.interactive), 0)

    def test_assess_opens_attempt_record(self) -> None:
        self.record_baseline()
        self.write_mastery_task()
        study.cmd_approve(self.interactive, "scope", "learner: yes")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_assess(self.interactive), 0)
        record = self.attempts()[0].read_text(encoding="utf-8")
        for text in (out.getvalue(), record):
            self.assertIn("Derive it unaided", text)
            self.assertIn("Then say when it fails", text)
            self.assertIn("Baseline: learning/baseline.md", text)
            self.assertNotIn("Accept only a variance argument", text)
            self.assertNotIn("earlier answer", text)
        self.assertIn("Each step follows", out.getvalue())
        self.assertIn("answer key", out.getvalue())
        self.assertIn("Learner response, verbatim", record)
        self.assertNotRegex(record, r"(?m)^Help used: none")

    def test_baseline_counts_without_the_optional_parts(self) -> None:
        self.write_mastery_task()
        study.cmd_approve(self.interactive, "scope", "learner: yes")
        study.cmd_assess(self.interactive)
        self.assertIn("Baseline: none recorded", self.attempts()[-1].read_text(encoding="utf-8"))
        self.record_baseline()
        with (self.interactive / "learning" / "baseline.md").open("a", encoding="utf-8") as handle:
            handle.write("\n## Self-assessment\n\n[Which pieces feel least solid, in the learner's words]\n")
        study.cmd_assess(self.interactive)
        self.assertIn("Baseline: learning/baseline.md", self.attempts()[-1].read_text(encoding="utf-8"))

    def test_every_attempt_gets_its_own_record_and_names_earlier_ones(self) -> None:
        first = self.answer_assessment(help_used="a hint on step 2", verdict="needs-practice: step 2")
        answered = first.read_text(encoding="utf-8")
        for expected in (2, 3):
            self.assertEqual(study.cmd_assess(self.interactive), 0)
            self.assertEqual(len(self.attempts()), expected)
        self.assertEqual(first.read_text(encoding="utf-8"), answered)
        self.assertIn(f"{first.name} (help used: a hint on step 2)", self.attempts()[-1].read_text(encoding="utf-8"))

    def test_mastery_needs_an_answered_unaided_passing_attempt(self) -> None:
        with self.assertRaises(SystemExit) as caught:
            study.cmd_approve(self.interactive, "mastery", "it went well")
        self.assertIn("no answered attempt", str(caught.exception))
        for help_used, verdict, reason in (
            ("a hint", "pass", "Help used"),
            ("none until the last step, then a hint", "pass", "Help used"),
            ("[fill in after the answer: none, or what help was given]", "pass", "Help used"),
            ("none", "needs-practice: step 2", "Verdict"),
            ("none", "[pass | needs-practice] [rationale]", "Verdict"),
        ):
            with self.subTest(help_used=help_used, verdict=verdict):
                self.answer_assessment(help_used=help_used, verdict=verdict)
                with self.assertRaises(SystemExit) as caught:
                    study.cmd_approve(self.interactive, "mastery", "it went well")
                self.assertIn(reason, str(caught.exception))
        for verdict in ("pass: all steps", "**Pass**, each step is there", "[pass] fine"):
            with self.subTest(verdict=verdict):
                record = self.answer_assessment(verdict=verdict)
                self.assertEqual(study.cmd_approve(self.interactive, "mastery", "accepted"), 0)
                self.assertEqual(self.read_events(self.interactive)[-1]["attempt"], f"learning/attempts/{record.name}")

    def test_mastery_is_void_when_the_criterion_moves_after_the_answer(self) -> None:
        self.answer_assessment()
        mastery = self.interactive / "learning" / "mastery.md"
        original = mastery.read_text(encoding="utf-8")
        mastery.write_text(original.replace("Each step follows", "Some step follows"), encoding="utf-8")
        with self.assertRaises(SystemExit) as caught:
            study.cmd_approve(self.interactive, "mastery", "accepted")
        self.assertIn("changed after it was opened", str(caught.exception))
        folded = original.replace("| derive | no |", "| derive | yes |") + "\n## Verdict\n\npass\n"
        mastery.write_text(folded, encoding="utf-8")
        self.assertEqual(study.cmd_approve(self.interactive, "mastery", "accepted"), 0)

    def test_a_new_attempt_reopens_the_mastery_decision(self) -> None:
        self.answer_assessment()
        study.cmd_approve(self.interactive, "mastery", "accepted")
        study.cmd_assess(self.interactive)
        self.assertIn("mastery_approved: false", self.read_manifest(self.interactive))
        # Opened but never answered: the earlier pass is still the latest result.
        self.assertEqual(study.cmd_approve(self.interactive, "mastery", "accepted after all"), 0)

    def test_a_retained_study_keeps_its_result(self) -> None:
        self.walk_interactive_to_assessing(self.interactive)
        study.cmd_approve(self.interactive, "mastery", "accepted")
        study.cmd_status_set(self.interactive, "retained", "done")
        with self.assertRaises(SystemExit):
            study.cmd_assess(self.interactive)
        with self.assertRaises(SystemExit):
            study.cmd_approve(self.interactive, "scope", "a new target")
        self.assertIn("mastery_approved: true", self.read_manifest(self.interactive))

    def test_revisit_reports_unscheduled(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_revisit(self.interactive), 0)
        self.assertIn("no delayed review scheduled", out.getvalue())

    def test_revisit_reports_due(self) -> None:
        mastery = self.interactive / "learning" / "mastery.md"
        mastery.write_text(mastery.read_text(encoding="utf-8") + "\n- Next due: 2000-01-01\n", encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_revisit(self.interactive), 0)
        self.assertIn("due for retrieval", out.getvalue())

    def test_revisit_shows_the_task_and_uses_the_latest_date(self) -> None:
        self.write_mastery_task()
        mastery = self.interactive / "learning" / "mastery.md"
        text = mastery.read_text(encoding="utf-8")
        for dates, shown in (("2000-01-01", True), ("2000-01-01 2999-01-01", False)):
            reviews = "".join(f"- Next due: {day}\n" for day in dates.split())
            mastery.write_text(f"{text}\n## Reviews\n\n{reviews}", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                study.cmd_revisit(self.interactive)
            self.assertEqual("Derive it unaided" in out.getvalue(), shown)
            self.assertNotIn("Accept only a variance argument", out.getvalue())

    def test_revisit_reports_future(self) -> None:
        mastery = self.interactive / "learning" / "mastery.md"
        mastery.write_text(mastery.read_text(encoding="utf-8") + "\n- Next due: 2999-01-01\n", encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(study.cmd_revisit(self.interactive), 0)
        self.assertIn("nothing due today", out.getvalue())


if __name__ == "__main__":
    unittest.main()
