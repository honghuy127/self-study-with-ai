#!/usr/bin/env python3
"""Scaffold a new study directory from shared/templates/.

Usage: python3 tools/new_study.py <slug> --mode interactive|delegated|paper-reading
       [--title "..."] [--intent understand|solve|build|compare|decide|refresh|survey]
       [--assurance quick|grounded|audited] [--methodology source-only|static-code|experimental|mixed]
       [--deliverables report,slides] [--report-style neurips|plain] [--from-title]

- slug: lowercase-hyphen identifier, e.g., transformer-length-extrapolation
- mode is required: interactive (tutored mastery), delegated (agent-run
  investigation), or paper-reading (agent analysis of one target paper and
  a comprehensive presentation); there is no default
- interactive scaffolds a short brief, learning/ and outputs/; delegated scaffolds report/,
  slides/, and reviews/ as the deliverables request; paper-reading scaffolds
  an anchored analysis, deck plan, slides, and reviews/
- report/ and slides/ are scaffolded only when listed as deliverables, so an
  interactive study pays no report cost unless it explicitly asks for one
- report_style selects the LaTeX template (neurips or plain) when report is a
  deliverable; neurips is the default and keeps the publication workflow
- experiments/ is scaffolded when the methodology is experimental or mixed
- with --assurance audited, also initializes .research/ via the vendored
  dossier script; quick and grounded studies pay no dossier cost
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from contracts import (  # noqa: E402
    ASSURANCES,
    DELIVERABLES,
    EXPERIMENTAL_METHODOLOGIES,
    INTENT_CONTRACTS,
    INTENTS,
    METHODOLOGIES,
    MODES,
    REPORT_STYLES,
)

ROOT = Path(__file__).resolve().parent.parent
STUDIES = ROOT / "studies"
TEMPLATES = ROOT / "shared" / "templates"

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")

DEFAULT_INTENT = {"interactive": "understand", "delegated": "survey", "paper-reading": "understand"}
DEFAULT_DELIVERABLES = {
    "interactive": ["learning-note"],
    "delegated": ["report", "slides"],
    "paper-reading": ["slides"],
}
DEFAULT_ASSURANCE = {"interactive": "quick", "delegated": "grounded", "paper-reading": "grounded"}
BRIEF_TEMPLATE = {"interactive": "brief-interactive.md"}
DEFAULT_STATUS = {"interactive": "scoped", "delegated": "proposed", "paper-reading": "proposed"}

DELEGATED_GATES_BLOCK = """gates:
  sources_approved: false
  notes_approved: false
  experiments_approved: n_a   # n_a unless methodology is experimental or mixed
  draft_approved: false
  review_signed_off: false"""

INTERACTIVE_GATES_BLOCK = """gates:
  scope_approved: false
  evidence_approved: false
  experiments_approved: n_a   # n_a unless methodology is experimental or mixed
  mastery_approved: false"""

PAPER_READING_GATES_BLOCK = """gates:
  paper_approved: false
  analysis_approved: false
  deck_approved: false
  review_signed_off: false"""

ARTIFACTS_BLOCK = """artifacts:
  brief: brief.md
  registry: sources/registry.yaml
  notes_dir: notes/
  report: report/main.tex
  pdf: report/build/main.pdf
  dossier: .research/"""


def render_artifacts(fields: dict) -> str:
    """List only artifacts the scaffold actually creates."""
    lines = ["artifacts:", "  brief: brief.md", "  registry: sources/registry.yaml", "  notes_dir: notes/"]
    if fields["mode"] == "interactive":
        lines.append("  learning_dir: learning/")
        if "learning-note" in fields["deliverables"]:
            lines.append("  learning_note: outputs/learning-note.md")
    if fields["mode"] == "paper-reading":
        lines.append("  paper_analysis: notes/_paper-analysis.md")
    if "report" in fields["deliverables"]:
        lines.append("  report: report/main.tex")
        lines.append("  pdf: report/build/main.pdf")
    if "slides" in fields["deliverables"]:
        lines.append("  deck_plan: slides/deck-plan.md")
        lines.append("  slides: slides/main.tex")
        lines.append("  slides_pdf: slides/build/main.pdf")
    if fields["assurance"] == "audited":
        lines.append("  dossier: .research/")
    return "\n".join(lines)


def slugify(title: str) -> str:
    s = title.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "study"


def is_valid_slug(slug: str) -> bool:
    return bool(SLUG_RE.match(slug))


def study_dir_name(slug: str, when: dt.date) -> str:
    return f"{when.strftime('%Y-%m')}_{slug}"


def render_study_yaml(template_text: str, fields: dict) -> str:
    """Fill the manifest template for one study.

    `fields` carries id, title, created, mode, intent, assurance,
    methodology, deliverables (list), report_style, and status. The gates
    block is swapped wholesale for interactive or paper-reading mode, and the
    experiments gate becomes boolean when the methodology runs experiments.
    The report_style line is dropped entirely when report is not a deliverable.
    """
    out = (
        template_text.replace('id: ""', f'id: "{fields["id"]}"')
        .replace('title: ""', f'title: {json.dumps(fields["title"], ensure_ascii=False)}')
        .replace('created: ""', f'created: "{fields["created"]}"')
        .replace("mode: delegated", f'mode: {fields["mode"]}')
        .replace("intent: survey", f'intent: {fields["intent"]}')
        .replace("assurance: grounded", f'assurance: {fields["assurance"]}')
        .replace("methodology: source-only", f'methodology: {fields["methodology"]}')
        .replace("status: proposed", f'status: {fields["status"]}')
        .replace("  - report\n", "".join(f"  - {d}\n" for d in fields["deliverables"]))
        .replace("report_style: neurips", f'report_style: {fields.get("report_style", "neurips")}')
    )
    if "report" not in fields["deliverables"]:
        out = re.sub(r"(?m)^report_style: .*$\n?", "", out)
    if fields["mode"] == "interactive":
        out = out.replace(DELEGATED_GATES_BLOCK, INTERACTIVE_GATES_BLOCK)
    elif fields["mode"] == "paper-reading":
        out = out.replace(DELEGATED_GATES_BLOCK, PAPER_READING_GATES_BLOCK)
    out = out.replace(ARTIFACTS_BLOCK, render_artifacts(fields))
    if fields["methodology"] in EXPERIMENTAL_METHODOLOGIES:
        out = out.replace("experiments_approved: n_a", "experiments_approved: false")
    return out


GENERIC_QUESTIONS = (
    "- Primary question: [one sentence, answerable]\n"
    "- Secondary questions: [optional, one per line]"
)


def render_brief(config: dict) -> str:
    """Seed the brief with the study's dimensions and the intent's own questions.

    Intent used to be a field that nothing downstream read. It now shapes two
    things: the questions the brief asks for here, and the sections
    lint_report.py requires in the finished deliverable. An interactive study
    gets the learner's short brief, where only the primary question is needed.
    """
    text = (TEMPLATES / BRIEF_TEMPLATE.get(config["mode"], "brief.md")).read_text(encoding="utf-8")
    stated = {name: [config[name]] for name in ("mode", "intent", "assurance", "methodology")}
    stated["deliverables"] = config["deliverables"] or ["none"]
    for name, values in stated.items():
        value = ", ".join(f"`{item}`" for item in values)
        text = re.sub(rf"(?m)^(- {name.capitalize()}: )`[^`\n]*`", rf"\g<1>{value}", text, count=1)
    contract = INTENT_CONTRACTS.get(config["intent"])
    if contract is None:
        return text
    questions = "\n".join(contract.brief_questions)
    replacement = (
        f"<!-- intent: {config['intent']}. {contract.shape}. -->\n"
        f"{questions}\n"
        "- Secondary questions: [optional, one per line]"
    )
    return text.replace(GENERIC_QUESTIONS, replacement, 1)


def copy_templates(study: Path, study_id: str, title: str, config: dict) -> None:
    """Materialize the mode-aware study skeleton.

    `config` carries mode, intent, assurance, methodology, deliverables.
    All modes keep sources/ and notes/ (the evidence packet); interactive
    adds learning/ and outputs/, delegated adds reviews/ plus report/ and
    slides/ as deliverables request, and paper-reading adds reviews/, an
    analysis template, and a deck plan. Experiments follow the methodology.
    """
    mode = config["mode"]
    deliverables = config["deliverables"]

    (study / "sources" / "pdfs").mkdir(parents=True)
    (study / "notes").mkdir()
    if config["methodology"] in EXPERIMENTAL_METHODOLOGIES:
        (study / "experiments").mkdir()

    if mode == "interactive":
        learning = study / "learning"
        learning.mkdir()
        for name, template in (
            ("baseline.md", "learning-baseline.md"),
            ("map.md", "learning-map.md"),
            ("journal.md", "learning-journal.md"),
            ("mastery.md", "learning-mastery.md"),
        ):
            shutil.copy(TEMPLATES / template, learning / name)
        practice = learning / "practice"
        practice.mkdir()
        (practice / ".gitkeep").write_text("", encoding="utf-8")
        if "learning-note" in deliverables:
            (study / "outputs").mkdir()
            shutil.copy(TEMPLATES / "learning-note.md", study / "outputs" / "learning-note.md")
    else:
        (study / "reviews").mkdir()

    if mode == "paper-reading":
        shutil.copy(TEMPLATES / "paper-analysis.md", study / "notes" / "_paper-analysis.md")

    if "report" in deliverables:
        (study / "report").mkdir()
        shutil.copytree(TEMPLATES / "latex" / config.get("report_style", "neurips"), study / "report", dirs_exist_ok=True)
        (study / "report" / "refs.bib").write_text("", encoding="utf-8")
    if "slides" in deliverables:
        (study / "slides").mkdir()
        shutil.copytree(TEMPLATES / "slides", study / "slides", dirs_exist_ok=True)
        (study / "slides" / "refs.bib").write_text("", encoding="utf-8")

    (study / "brief.md").write_text(render_brief(config), encoding="utf-8")

    template_text = (TEMPLATES / "study.yaml").read_text(encoding="utf-8")
    fields = {
        "id": study_id,
        "title": title,
        "created": dt.date.today().isoformat(),
        "mode": mode,
        "intent": config["intent"],
        "assurance": config["assurance"],
        "methodology": config["methodology"],
        "deliverables": deliverables,
        "report_style": config.get("report_style", "neurips"),
        "status": DEFAULT_STATUS[mode],
    }
    (study / "study.yaml").write_text(render_study_yaml(template_text, fields), encoding="utf-8")

    registry = study / "sources" / "registry.yaml"
    registry.write_text(
        "# provenance: queries run (text, date, scope), inclusion/exclusion reasons\n"
        "# entries are appended by the researcher agent; schema in AGENTS.md\n",
        encoding="utf-8",
    )

    event = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "type": "init",
        "mode": mode,
        "assurance": config["assurance"],
        "methodology": config["methodology"],
        "deliverables": deliverables,
        "actor": "agent",
    }
    with (study / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")


def init_dossier(study: Path, title: str) -> None:
    script = ROOT / "tools" / "research" / "research_state.py"
    subprocess.run(
        [sys.executable, str(script), "init", "--root", str(study), "--title", title, "--owner", "human"],
        check=True,
    )


def parse_deliverables(raw: str) -> list[str]:
    items = [item.strip() for item in raw.split(",") if item.strip()]
    for item in items:
        if item not in DELIVERABLES:
            raise ValueError(f"unknown deliverable {item!r}; choose from {', '.join(DELIVERABLES)}")
    return items or ["none"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="lowercase-hyphen slug, or a title to slugify with --from-title")
    ap.add_argument(
        "--mode",
        choices=MODES,
        required=True,
        help="interactive mastery, delegated investigation, or target-paper analysis and presentation; required",
    )
    ap.add_argument("--title", default=None)
    ap.add_argument(
        "--intent",
        choices=INTENTS,
        default=None,
        help="defaults to understand (interactive/paper-reading) or survey (delegated)",
    )
    ap.add_argument(
        "--assurance",
        choices=ASSURANCES,
        default=None,
        help="evidence assurance level; defaults to quick (interactive) or grounded (delegated, paper-reading)",
    )
    ap.add_argument(
        "--methodology",
        choices=METHODOLOGIES,
        default="source-only",
        help="what kind of evidence can answer the questions (default: source-only)",
    )
    ap.add_argument(
        "--deliverables",
        default=None,
        help=(
            "comma-separated outputs; defaults to learning-note (interactive), "
            "report,slides (delegated), or slides (paper-reading)"
        ),
    )
    ap.add_argument(
        "--report-style",
        choices=REPORT_STYLES,
        default="neurips",
        help="LaTeX template for the report deliverable (default: neurips)",
    )
    ap.add_argument("--from-title", action="store_true", help="treat positional arg as a title and slugify it")
    args = ap.parse_args(argv)

    slug = slugify(args.slug) if args.from_title else args.slug
    if not is_valid_slug(slug):
        print(f"new_study: invalid slug '{slug}'", file=sys.stderr)
        return 2
    title = args.title or slug.replace("-", " ")
    mode = args.mode
    try:
        deliverables = parse_deliverables(args.deliverables) if args.deliverables else list(DEFAULT_DELIVERABLES[mode])
    except ValueError as exc:
        print(f"new_study: {exc}", file=sys.stderr)
        return 2

    if mode == "paper-reading" and "slides" not in deliverables:
        print("new_study: paper-reading mode requires the slides deliverable", file=sys.stderr)
        return 2
    if mode == "paper-reading" and args.methodology in EXPERIMENTAL_METHODOLOGIES:
        print(
            "new_study: paper-reading mode supports source-only or static-code methodology; "
            "use delegated mode for experiments",
            file=sys.stderr,
        )
        return 2

    study_id = study_dir_name(slug, dt.date.today())
    study = STUDIES / study_id
    if study.exists():
        print(f"new_study: {study} already exists", file=sys.stderr)
        return 1

    config = {
        "mode": mode,
        "intent": args.intent or DEFAULT_INTENT[mode],
        "assurance": args.assurance or DEFAULT_ASSURANCE[mode],
        "methodology": args.methodology,
        "deliverables": deliverables,
        "report_style": args.report_style,
    }
    copy_templates(study, study_id, title, config)
    if config["assurance"] == "audited":
        init_dossier(study, title)

    try:
        shown = study.relative_to(ROOT).as_posix()
    except ValueError:
        shown = study.as_posix()  # STUDIES redirected outside the repo, as tests do
    print(f"created {shown}")
    if mode == "interactive":
        print(f"next: put your question in studies/{study_id}/brief.md, or tell the tutor: /learn studies/{study_id}")
    elif mode == "paper-reading":
        print(f"next: fill studies/{study_id}/brief.md with the exact target paper and talk contract, then /read-paper studies/{study_id}")
    else:
        print(f"next: fill studies/{study_id}/brief.md, then /gather studies/{study_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
