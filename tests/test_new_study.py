from __future__ import annotations

import datetime as dt
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_all  # noqa: E402
import new_study  # noqa: E402
from new_study import (  # noqa: E402
    DELIVERABLES,
    INTERACTIVE_GATES_BLOCK,
    MODES,
    PAPER_READING_GATES_BLOCK,
    copy_templates,
    is_valid_slug,
    parse_deliverables,
    render_study_yaml,
    slugify,
    study_dir_name,
)


def fields(**overrides) -> dict:
    base = {
        "id": "2026-08_foo",
        "title": "Foo Study",
        "created": "2026-08-19",
        "mode": "delegated",
        "intent": "survey",
        "assurance": "grounded",
        "methodology": "source-only",
        "deliverables": ["report", "slides"],
        "status": "proposed",
    }
    base.update(overrides)
    return base


class SlugifyTest(unittest.TestCase):
    def test_lowercases_and_hyphenates(self):
        self.assertEqual(slugify("Hello World!"), "hello-world")

    def test_collapses_runs(self):
        self.assertEqual(slugify("a---b   c"), "a-b-c")

    def test_strips_edges(self):
        self.assertEqual(slugify("--abc--"), "abc")

    def test_empty_falls_back(self):
        self.assertEqual(slugify("!!!"), "study")


class SlugValidationTest(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(is_valid_slug("a"))
        self.assertTrue(is_valid_slug("ab-123"))

    def test_invalid(self):
        for bad in ("", "-abc", "Abc", "a_b", "a b"):
            with self.subTest(slug=bad):
                self.assertFalse(is_valid_slug(bad))


class StudyDirNameTest(unittest.TestCase):
    def test_prefixes_year_month(self):
        self.assertEqual(study_dir_name("foo", dt.date(2026, 8, 19)), "2026-08_foo")


class RenderStudyYamlTest(unittest.TestCase):
    def setUp(self):
        self.template = (ROOT / "shared" / "templates" / "study.yaml").read_text(encoding="utf-8")

    def test_fills_fields(self):
        out = render_study_yaml(self.template, fields())
        self.assertIn('id: "2026-08_foo"', out)
        self.assertIn('title: "Foo Study"', out)
        self.assertIn('created: "2026-08-19"', out)
        self.assertIn("mode: delegated", out)
        self.assertIn("intent: survey", out)
        self.assertIn("assurance: grounded", out)
        self.assertIn("methodology: source-only", out)
        self.assertIn("status: proposed", out)
        self.assertNotIn('id: ""', out)
        self.assertNotIn('title: ""', out)
        self.assertNotIn('created: ""', out)

    def test_renders_deliverables_list(self):
        out = render_study_yaml(self.template, fields(deliverables=["learning-note"]))
        self.assertIn("  - learning-note\n", out)
        self.assertNotIn("  - report\n", out)

    def test_interactive_mode_swaps_gates_block(self):
        out = render_study_yaml(self.template, fields(mode="interactive", status="scoped"))
        self.assertIn("mode: interactive", out)
        self.assertIn("status: scoped", out)
        for gate in ("scope_approved: false", "evidence_approved: false", "mastery_approved: false"):
            self.assertIn(gate, out)
        self.assertNotIn("sources_approved", out)
        self.assertNotIn("review_signed_off", out)

    def test_experimental_methodology_sets_boolean_gate(self):
        out = render_study_yaml(self.template, fields(methodology="experimental"))
        self.assertIn("experiments_approved: false", out)
        self.assertNotIn("experiments_approved: n_a", out)

    def test_source_only_methodology_keeps_na_gate(self):
        out = render_study_yaml(self.template, fields())
        self.assertIn("experiments_approved: n_a", out)

    def test_interactive_gates_block_matches_template(self):
        self.assertIn("mastery_approved: false", INTERACTIVE_GATES_BLOCK)

    def test_paper_reading_mode_swaps_gates_block(self):
        out = render_study_yaml(
            self.template,
            fields(
                mode="paper-reading",
                intent="understand",
                deliverables=["slides"],
                status="proposed",
            ),
        )
        self.assertIn("mode: paper-reading", out)
        for gate in ("paper_approved: false", "analysis_approved: false", "deck_approved: false"):
            self.assertIn(gate, out)
        self.assertNotIn("sources_approved", out)
        self.assertNotIn("experiments_approved", out)
        self.assertIn("paper_analysis: notes/_paper-analysis.md", out)
        self.assertIn("deck_plan: slides/deck-plan.md", out)

    def test_paper_reading_gates_block_matches_contract(self):
        self.assertIn("review_signed_off: false", PAPER_READING_GATES_BLOCK)

    def test_report_style_defaults_to_neurips(self):
        out = render_study_yaml(self.template, fields())
        self.assertIn("report_style: neurips", out)

    def test_report_style_set_to_plain(self):
        out = render_study_yaml(self.template, fields(report_style="plain"))
        self.assertIn("report_style: plain", out)
        self.assertNotIn("report_style: neurips", out)

    def test_report_style_dropped_without_report_deliverable(self):
        out = render_study_yaml(self.template, fields(deliverables=["learning-note"], report_style="plain"))
        self.assertNotIn("report_style", out)


class ParseDeliverablesTest(unittest.TestCase):
    def test_splits_and_strips(self):
        self.assertEqual(parse_deliverables("report, slides"), ["report", "slides"])

    def test_empty_becomes_none(self):
        self.assertEqual(parse_deliverables(""), ["none"])

    def test_unknown_raises(self):
        with self.assertRaises(ValueError):
            parse_deliverables("report,paper")

    def test_values_cover_choices(self):
        self.assertIn("learning-note", DELIVERABLES)
        self.assertIn("none", DELIVERABLES)


class CopyTemplatesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def scaffold(self, name: str, **overrides) -> Path:
        config = {
            "mode": "delegated",
            "intent": "survey",
            "assurance": "grounded",
            "methodology": "source-only",
            "deliverables": ["report", "slides"],
        }
        config.update(overrides)
        study = Path(self._tmp.name) / name
        study.mkdir()
        copy_templates(study, name, name.replace("_", " "), config)
        return study

    def test_interactive_scaffold(self):
        study = self.scaffold(
            "2026-08_learn",
            mode="interactive",
            intent="understand",
            deliverables=["learning-note"],
        )
        for rel in (
            "learning/baseline.md",
            "learning/map.md",
            "learning/journal.md",
            "learning/mastery.md",
            "outputs/learning-note.md",
            "brief.md",
            "study.yaml",
            "sources/registry.yaml",
            "events.jsonl",
        ):
            self.assertTrue((study / rel).is_file(), rel)
        self.assertTrue((study / "learning" / "practice").is_dir())
        for rel in ("report", "slides", "reviews", "experiments"):
            self.assertFalse((study / rel).exists(), rel)
        text = (study / "study.yaml").read_text(encoding="utf-8")
        self.assertIn("mode: interactive", text)
        self.assertIn("schema_version: 2", text)
        self.assertIn("status: scoped", text)
        self.assertIn("mastery_approved: false", text)
        self.assertIn("experiments_approved: n_a", text)
        self.assertNotIn("report/main.tex", text)
        event = json.loads((study / "events.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(event["type"], "init")
        self.assertEqual(event["mode"], "interactive")

    def test_a_title_may_hold_quotes_and_backslashes(self):
        template = (ROOT / "shared" / "templates" / "study.yaml").read_text(encoding="utf-8")
        for title in ('Why \\sqrt(d_k) in "attention"?', "Vì sao chia cho \\sqrt{d_k}?", "a: b # c"):
            with self.subTest(title=title):
                self.assertEqual(yaml.safe_load(render_study_yaml(template, fields(title=title)))["title"], title)

    def test_interactive_brief_needs_only_the_question(self):
        study = self.scaffold("2026-08_brief_only", mode="interactive", intent="understand", deliverables=["learning-note"])
        brief = study / "brief.md"
        errors, _ = check_all.validate_brief(study)
        self.assertEqual(errors, ["brief.md still has an unfilled primary question"])
        text = re.sub(r"(?m)^- Primary question: .*$", "- Primary question: Vì sao chia cho sqrt(d_k)?", brief.read_text(encoding="utf-8"))
        brief.write_text(text, encoding="utf-8")
        self.assertEqual(check_all.validate_brief(study), ([], []))

    def test_delegated_scaffold(self):
        study = self.scaffold("2026-08_delegated")
        for rel in ("report/main.tex", "slides/main.tex", "brief.md", "sources/registry.yaml"):
            self.assertTrue((study / rel).is_file(), rel)
        self.assertTrue((study / "reviews").is_dir())
        self.assertTrue((study / "notes").is_dir())
        self.assertFalse((study / "learning").exists())
        self.assertFalse((study / "experiments").exists())
        text = (study / "study.yaml").read_text(encoding="utf-8")
        self.assertIn("mode: delegated", text)
        self.assertIn("status: proposed", text)
        self.assertIn("sources_approved: false", text)

    def test_paper_reading_scaffold(self):
        study = self.scaffold(
            "2026-08_paper",
            mode="paper-reading",
            intent="understand",
            deliverables=["slides"],
        )
        for rel in (
            "notes/_paper-analysis.md",
            "slides/deck-plan.md",
            "slides/main.tex",
            "slides/refs.bib",
            "reviews",
        ):
            self.assertTrue((study / rel).exists(), rel)
        self.assertFalse((study / "report").exists())
        text = (study / "study.yaml").read_text(encoding="utf-8")
        self.assertIn("mode: paper-reading", text)
        self.assertIn("analysis_approved: false", text)
        self.assertNotIn("experiments_approved", text)
        self.assertNotIn("report_style", text)

    def test_experimental_methodology_creates_experiments_dir(self):
        study = self.scaffold("2026-08_exp", methodology="experimental")
        self.assertTrue((study / "experiments").is_dir())
        text = (study / "study.yaml").read_text(encoding="utf-8")
        self.assertIn("experiments_approved: false", text)

    def test_the_brief_states_the_dimensions_the_study_was_created_with(self):
        chosen = (
            {"mode": "paper-reading", "intent": "understand", "assurance": "grounded",
             "methodology": "static-code", "deliverables": ["slides"]},
            {"mode": "delegated", "intent": "compare", "assurance": "audited",
             "methodology": "mixed", "deliverables": ["report", "slides"]},
            {"mode": "delegated", "intent": "solve", "assurance": "quick",
             "methodology": "experimental", "deliverables": []},
        )  # fmt: skip
        for number, config in enumerate(chosen):
            with self.subTest(**config):
                brief = (self.scaffold(f"2026-08_dims_{number}", **config) / "brief.md").read_text(encoding="utf-8")
                stated = {
                    name.lower(): value
                    for name, value in re.findall(r"(?m)^- (Mode|Intent|Assurance|Methodology|Deliverables): (.*?) <!--", brief)
                }
                deliverables = ", ".join(f"`{name}`" for name in config["deliverables"]) or "`none`"
                self.assertEqual(
                    stated,
                    {**{name: f"`{config[name]}`" for name in ("mode", "intent", "assurance", "methodology")},
                     "deliverables": deliverables},
                )  # fmt: skip

    def test_delegated_without_report_deliverable_skips_report(self):
        study = self.scaffold("2026-08_brief", deliverables=["decision-brief"])
        self.assertFalse((study / "report").exists())
        self.assertFalse((study / "slides").exists())

    def test_neurips_report_style_copies_style_file(self):
        study = self.scaffold("2026-08_neurips", report_style="neurips")
        self.assertTrue((study / "report" / "neurips" / "neurips_2025.sty").is_file())
        self.assertIn("neurips/neurips_2025", (study / "report" / "main.tex").read_text(encoding="utf-8"))
        self.assertIn("report_style: neurips", (study / "study.yaml").read_text(encoding="utf-8"))

    def test_plain_report_style_skips_neurips(self):
        study = self.scaffold("2026-08_plain", deliverables=["report"], report_style="plain")
        self.assertTrue((study / "report" / "main.tex").is_file())
        self.assertFalse((study / "report" / "neurips").exists())
        self.assertIn("geometry", (study / "report" / "main.tex").read_text(encoding="utf-8"))
        self.assertIn("report_style: plain", (study / "study.yaml").read_text(encoding="utf-8"))

    def test_interactive_scaffold_has_no_report_style_field(self):
        study = self.scaffold(
            "2026-08_learn_noreport",
            mode="interactive",
            intent="understand",
            deliverables=["learning-note"],
        )
        text = (study / "study.yaml").read_text(encoding="utf-8")
        self.assertNotIn("report_style", text)
        self.assertFalse((study / "report").exists())


class MainCliTest(unittest.TestCase):
    def test_mode_is_required(self):
        with self.assertRaises(SystemExit) as cm:
            new_study.main(["foo"])
        self.assertEqual(cm.exception.code, 2)

    def test_unknown_deliverable_fails(self):
        self.assertEqual(new_study.main(["foo", "--mode", "delegated", "--deliverables", "paper"]), 2)

    def test_unknown_report_style_fails(self):
        with self.assertRaises(SystemExit) as cm:
            new_study.main(["foo", "--mode", "delegated", "--report-style", "ieee"])
        self.assertEqual(cm.exception.code, 2)

    def test_modes_constant(self):
        self.assertEqual(MODES, ("interactive", "delegated", "paper-reading"))

    def test_paper_reading_requires_slides(self):
        self.assertEqual(
            new_study.main(["foo", "--mode", "paper-reading", "--deliverables", "decision-brief"]),
            2,
        )

    def test_paper_reading_rejects_experimental_methodology(self):
        self.assertEqual(
            new_study.main(["foo", "--mode", "paper-reading", "--methodology", "experimental"]),
            2,
        )


if __name__ == "__main__":
    unittest.main()
