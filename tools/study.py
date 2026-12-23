#!/usr/bin/env python3
"""Lifecycle CLI for studies: the human-facing front door.

Usage: python3 tools/study.py <command> [args]

  new         scaffold a study (same flags as tools/new_study.py; --mode required)
  status      <id>                    show mode, state, gates, and next action
  status-set  <id> <status> --note .. move the study along its transition graph
  approve     <id> <gate> --note ...  record a human gate decision
  practice    <id> [--item NAME]      interactive: administer a practice item, problem only
  assess      <id> [--show]           interactive: open the unaided mastery attempt; --show only
                                      prints the task and the criterion, for the learner to agree to
  revisit     <id> [--early]          interactive: show the task again when a review is due
  reopen      <id>                    report what reopening a finished study needs (read-only)

This CLI is the only writer of lifecycle state and gate decisions. Every
change appends an event to the study's events.jsonl. Agents propose; the
human approves gates; nobody hand-edits study.yaml state or gates.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import check_all
import yaml
from contracts import (
    EXPERIMENTAL_METHODOLOGIES,
    GATE_ALIASES,
    INTENT_CONTRACTS,
    MODE_GATES,
    NEXT_ACTION,
    TRANSITIONS,
    required_gates,
)
from review import last_review_date

ROOT = Path(__file__).resolve().parent.parent
STUDIES = ROOT / "studies"
TEMPLATES = ROOT / "shared" / "templates"


def resolve_study(ident: str) -> Path:
    path = Path(ident)
    if path.is_dir():
        return path.resolve()
    candidate = STUDIES / ident
    if candidate.is_dir():
        return candidate
    raise SystemExit(f"study: not found: {ident} (expected a study id or directory)")


def load_manifest(study: Path) -> dict:
    manifest = study / "study.yaml"
    if not manifest.is_file():
        raise SystemExit(f"study: {manifest} not found")
    try:
        data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise SystemExit(f"study: invalid YAML in {manifest}: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"study: {manifest} did not parse to a mapping")
    return data


# Guidance from shared/templates/learning-baseline.md. While it is there, nobody
# has recorded an attempt; the other sections may stay unfilled.
BASELINE_SENTINEL = "[What the learner produced unaided"

# The sections of learning/mastery.md. The learner agrees to the first two; the
# third is an optional answer key they know about but do not see.
AGREED_SECTIONS = ("mastery task", "what counts as demonstrated", "grading notes")
MASTERY_SECTIONS = (*AGREED_SECTIONS, "capabilities", "verdict", "reviews")
ATTEMPT_SECTIONS = ("task as administered", "learner response, verbatim", "capability judgments", "verdict")
ATTEMPT_FIELDS = ("Agreed task and criterion", "Help used", "Baseline", "Earlier attempts at this same task")
RESPONSE_PLACEHOLDER = "[the learner's own words; never paraphrased into correctness]"
HELP_PLACEHOLDER = "[fill in after the answer: none, or what help was given]"

# A section that is only a bracketed note or a to-do marker has not been written.
UNWRITTEN_RE = re.compile(r"\[[^\[\]]*\]|(?:todo|tbd|tba|fixme)(?:\W*|\s*:.*)|none|n/?a|\W+", re.IGNORECASE)

# A verdict starts with its word, in any markup. The template's "[pass | needs-practice]" is not one.
VERDICT_RE = re.compile(r"[*_`\s\[>-]*(?:verdict:[*_\s]*)?(pass|needs[- ]practice)\b(?!\s*\|)", re.IGNORECASE)

HEADING_RE = re.compile(r"(?m)^ {0,3}(#(?=[ \t])|#{2,6}(?!#))[ \t]*(.+?)[ \t]*$")
UNDERLINED_RE = re.compile(r"(?m)^ {0,3}([\w*_][^\n]*?)[ \t]*\n {0,3}(?:=+|-{2,})[ \t]*$")
CODE_BLOCK_RE = re.compile(r"(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[`~]*[ \t]*$")

# Titles that plainly belong to a question, once their number and markup are
# gone. What stands under any other heading may be the answer, in words nobody
# foresaw, so it is never printed to a learner who has yet to answer.
QUESTION_TITLE_RE = re.compile(
    r"(?:\w|\d+|answer format\b.*|(?:your\s+)?(?:problem|question|exercise|task|goal|part|context|background|given|setup|data|"
    r"input|output|format|notation|definition|assumption|constraint|requirement)s?\b"
    r"(?!.*(?<!your )\b(?:answer|solution|hint)s?\b).*)?",
    re.IGNORECASE,
)


def require_interactive(study: Path, data: dict) -> None:
    if data.get("mode") != "interactive":
        raise SystemExit(f"study: {study.name} is not an interactive study")


def append_event(study: Path, event: dict) -> None:
    event = {"ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"), **event}
    with (study / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")


def read_events(study: Path) -> list[dict]:
    path = study / "events.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def last_note(study: Path) -> str:
    """What the last status command said, which is where a learner who wants few records picks up."""
    notes = [event.get("note") for event in read_events(study) if event.get("type") in ("transition", "note")]
    return str(notes[-1] or "") if notes else ""


def gate_value(text: str, gate: str) -> object:
    match = re.search(rf"(?m)^  {gate}: (\S+)", text)
    if not match:
        return None
    value = match.group(1)
    if value == "true":
        return True
    if value == "false":
        return False
    return value


def cmd_status_set(study: Path, target: str, note: str) -> int:
    data = load_manifest(study)
    mode = data.get("mode")
    if mode not in TRANSITIONS:
        raise SystemExit(f"study: unknown mode {mode!r} in {study.name}")
    current = data.get("status")
    if target == current:
        # Repeating a command is harmless, and a new note may say where to pick up.
        if note and note != last_note(study):
            append_event(study, {"type": "note", "status": current, "note": note, "actor": "agent"})
            print(f"{study.name}: already {current}; the note is recorded")
        else:
            print(f"{study.name}: already {current}")
        return 0
    allowed = TRANSITIONS[mode].get(current, set())
    if target not in allowed:
        options = ", ".join(sorted(allowed)) if allowed else "none (terminal state)"
        raise SystemExit(f"study: transition {current!r} -> {target!r} is not allowed for {mode} mode (allowed: {options})")

    methodology = data.get("methodology")
    if target == "experimenting" and methodology not in EXPERIMENTAL_METHODOLOGIES:
        raise SystemExit(
            f"study: entering 'experimenting' is restricted to experimental or mixed methodologies, "
            f"got {methodology!r}"
        )

    gates = data.get("gates") or {}
    for gate in required_gates(mode, target, methodology, gates):
        if gates.get(gate) is not True:
            raise SystemExit(f"study: entering {target!r} requires gate {gate}; approve it first")
    if mode == "interactive" and target == "retained":
        confirm_mastery(study)

    manifest = study / "study.yaml"
    text = manifest.read_text(encoding="utf-8")
    new_text, count = re.subn(rf"(?m)^status: {re.escape(str(current))}\b", f"status: {target}", text, count=1)
    if count != 1:
        raise SystemExit(f"study: could not locate status {current!r} in {manifest}")
    manifest.write_text(new_text, encoding="utf-8")
    append_event(study, {"type": "transition", "from": current, "to": target, "note": note, "actor": "agent"})
    print(f"{study.name}: {current} -> {target}")
    return 0


def cmd_status(study: Path) -> int:
    data = load_manifest(study)
    mode = data.get("mode", "?")
    dims = f"intent: {data.get('intent', '?')}  assurance: {data.get('assurance', '?')}  methodology: {data.get('methodology', '?')}"
    deliverables = data.get("deliverables") or []
    status = data.get("status", "?")
    cleaned = data.get("cleaned") or ""
    print(f"{data.get('id', study.name)}: {data.get('title', '')}")
    print(f"mode: {mode}  {dims}")
    print(f"deliverables: {', '.join(deliverables) if deliverables else 'none'}")
    print(f"status: {status}" + (f" (cleaned {cleaned})" if cleaned else ""))
    if note := last_note(study):
        print(f"last note: {note}")
    print("gates:")
    gates = data.get("gates") or {}
    for name in MODE_GATES.get(mode, ()):  # type: ignore[index]
        value = gates.get(name, "missing")
        mark = "ok" if value is True else ("n_a" if value == "n_a" else ("missing" if value == "missing" else "pending"))
        print(f"  {name:24} {mark}")
    artifacts = data.get("artifacts") or {}
    if artifacts:
        print("artifacts:")
        for name, rel in artifacts.items():
            mark = "present" if (study / str(rel)).exists() else "missing"
            print(f"  {name:24} {rel} ({mark})")
    contract = INTENT_CONTRACTS.get(str(data.get("intent")))
    if contract:
        print(f"intent contract: {contract.shape}")
        if contract.required_sections:
            required = ", ".join(label for label, _ in contract.required_sections)
            print(f"  deliverable must contain: {required} (enforced by lint_report.py)")
    next_action = NEXT_ACTION.get(mode, {}).get(status, "no automatic suggestion for this state")
    print(f"next: {next_action}")
    allowed = sorted(TRANSITIONS.get(mode, {}).get(status, set()))
    if allowed:
        print(f"allowed transitions: {', '.join(allowed)} (via study.py status-set)")
    return 0


def reset_gate(study: Path, gate: str, why: str) -> None:
    """Withdraw an approval whose basis is gone, and say so in the log."""
    manifest = study / "study.yaml"
    text = manifest.read_text(encoding="utf-8")
    new_text, count = re.subn(rf"(?m)^(  {gate}: )true\b", r"\g<1>false", text, count=1)
    if count:
        manifest.write_text(new_text, encoding="utf-8")
        append_event(study, {"type": "approval-withdrawn", "gate": gate, "note": why, "actor": "tool"})
        print(f"{gate} is open again: {why}")


def renew_scope(study: Path, status: object, record: dict) -> int:
    """Record a new agreement on the target of an interactive study.

    Refusing it would punish a learner for changing their mind. A mastery
    approval belongs to one task and criterion. The approvals of the sources and
    of the experiments belong to the question, so another task for the same
    question leaves them alone.
    """
    if status == "retained":
        raise SystemExit("study: a retained study keeps its target; start a new study for the next one")
    previous, contract = agreed_contract(study), record["contract"]
    manifest = study / "study.yaml"
    manifest.write_text(with_last_verdict(manifest.read_text(encoding="utf-8"), record["verdict"]), encoding="utf-8")
    append_event(study, {**record, "type": "scope-change"})
    print(f"recorded the new scope for {study.name}")
    for gate in ("evidence_approved", "experiments_approved"):
        given_for = target_approved_for(study, gate)
        # When the brief named no question then, the task is all there is to compare.
        if question_moved(study, given_for) or (not given_for and previous and contract != previous):
            reset_gate(study, gate, "the target changed")
    if contract != previous or question_moved(study, target_approved_for(study, "mastery_approved")):
        reset_gate(study, "mastery_approved", "the target changed")
    return 0


def target_approved_for(study: Path, gate: str) -> dict[str, str]:
    """What the brief asked when a gate was last approved; {} if it did not say."""
    given = [event for event in read_events(study) if event.get("type") == "approval" and event.get("gate") == gate]
    return (given[-1].get("target") or {}) if given else {}


def question_moved(study: Path, given_for: dict[str, str]) -> bool:
    """Whether the brief now asks something else. Filling in what was still open does not count."""
    now = target_of(study)
    return any(now.get(name) != value for name, value in given_for.items())


def with_last_verdict(text: str, verdict: str) -> str:
    """The manifest text with `last_gate_verdict` set, added at the end if it is missing."""
    line = f'last_gate_verdict: "{verdict}"'
    new_text, count = re.subn(r'(?m)^last_gate_verdict: "[^"]*"', line, text, count=1)
    return new_text if count else f"{text.rstrip()}\n{line}\n"


def cmd_approve(
    study: Path,
    gate: str,
    note: str,
    evidence: str = "",
    reopen: str = "",
    verdict: str = "PASS",
    recorded_by: str = "human",
) -> int:
    data = load_manifest(study)
    mode = data.get("mode")
    if mode not in MODE_GATES:
        raise SystemExit(f"study: unknown mode {mode!r} in {study.name}")
    resolved = GATE_ALIASES.get(gate, gate)
    if resolved not in MODE_GATES[mode]:
        allowed = ", ".join(MODE_GATES[mode])
        raise SystemExit(f"study: {gate!r} is not a {mode} gate (allowed: {allowed})")

    manifest = study / "study.yaml"
    text = manifest.read_text(encoding="utf-8")
    # The decision is always the human's. `recorded_by` says who typed it in.
    record = {
        "type": "approval",
        "gate": resolved,
        "note": note,
        "actor": "human",
        "recorded_by": recorded_by,
        "date": dt.date.today().isoformat(),
        "verdict": verdict,
    }
    if mode == "interactive":
        record["target"] = target_of(study)
    if evidence:
        record["evidence_inspected"] = evidence
    if reopen:
        record["reopen_condition"] = reopen
    if resolved == "scope_approved":
        shown_sections(study)
        record["contract"] = contract_of(study)
        if not record["contract"]:
            print("note: no mastery task is written yet, so an assessment will ask for this agreement again")
    already = re.search(rf"(?m)^  {resolved}: true\s*$", text)
    if already and resolved == "scope_approved":
        return renew_scope(study, data.get("status"), record)
    if already:
        raise SystemExit(f"study: gate {resolved} is already approved")
    if resolved == "mastery_approved":
        record["attempt"] = passing_attempt(study).relative_to(study).as_posix()
    if re.search(rf"(?m)^  {resolved}: n_a", text):
        raise SystemExit(f"study: gate {resolved} is n_a for this methodology")
    new_text, count = re.subn(rf"(?m)^(  {resolved}: )false(\s*(?:#.*)?)$", r"\g<1>true\2", text, count=1)
    if count != 1:
        raise SystemExit(f"study: gate {resolved} not found as pending in {manifest}")
    manifest.write_text(with_last_verdict(new_text, verdict), encoding="utf-8")
    append_event(study, record)
    print(f"approved {resolved} for {study.name}")
    return 0


def headings(text: str) -> list[tuple[int, int, str, int]]:
    """Every heading as (start, level, title, end). An underlined one has level 0.

    A comment in a code block looks like a heading. It is taken for one only
    when an empty line follows, because then the block was probably never closed.
    """
    blocks = [match.span() for match in CODE_BLOCK_RE.finditer(text)]

    def is_comment(match: re.Match) -> bool:
        inside = any(start <= match.start() < end for start, end in blocks)
        return inside and (len(match.group(1)) == 1 or not re.match(r"\n[ \t]*(?:\n|\Z)", text[match.end():]))

    found = [(m.start(), len(m.group(1)), m.group(2), m.end()) for m in HEADING_RE.finditer(text) if not is_comment(m)]
    for match in UNDERLINED_RE.finditer(text):
        if not any(start <= match.start() < end for start, end in blocks):
            found.append((match.start(), 0, match.group(1), match.end()))
    return sorted(found)


def split_sections(text: str) -> list[tuple[str, str]]:
    """Split a markdown body into (heading, body) pairs at level-two headings."""
    marks = [(start, title, end) for start, level, title, end in headings(text) if level == 2]
    ends = [start for start, _, _ in marks[1:]] + [len(text)]
    return [(title, text[body:end].strip("\n")) for (_, title, body), end in zip(marks, ends, strict=True)]


def in_question(title: str) -> bool:
    """Whether a heading plainly belongs to the question: '**Part 2.** Setup' does, 'Notes' may not."""
    plain = re.sub(r"^[\W_]*(?:(?:\d+|[a-z])[.):]+[\W_]*)?|[\W_]+$", "", title, flags=re.IGNORECASE)
    return bool(QUESTION_TITLE_RE.fullmatch(plain))


def foreign_heading(text: str) -> tuple[int, str] | None:
    """Where the first heading stands that may announce an answer, and its title."""
    return next(((start, title) for start, _, title, _ in headings(text) if not in_question(title)), None)


def known_sections(text: str, names: tuple[str, ...]) -> dict[str, str]:
    """The named sections of a record, by lowercase heading.

    A level-two heading that is not one of them belongs to the section it
    appears in, so a task or an answer may have parts of its own.
    """
    found: dict[str, str] = {}
    current = ""
    for heading, body in split_sections(re.sub(r"(?s)<!--.*?-->", "", text)):
        if heading.lower() in names:
            current = heading.lower()
            found[current] = body.strip()
        elif current:
            found[current] = f"{found[current]}\n\n## {heading}\n\n{body.strip()}".strip()
    return found


def flat(text: str) -> str:
    """The text without its line breaks, so that re-wrapping it changes nothing."""
    return " ".join(text.split())


def is_written(text: str, template: str) -> bool:
    """Whether someone filled a section in, rather than leaving a placeholder there."""
    return not (UNWRITTEN_RE.fullmatch(flat(text)) or not text or (template and flat(template) in flat(text)))


def agreed_sections(study: Path) -> dict[str, str]:
    """Task, criterion, and answer key from learning/mastery.md; '' for one not written yet."""
    mastery = study / "learning" / "mastery.md"
    if not mastery.is_file():
        raise SystemExit(f"study: {mastery} not found")
    written = known_sections(mastery.read_text(encoding="utf-8"), MASTERY_SECTIONS)
    template = known_sections((TEMPLATES / "learning-mastery.md").read_text(encoding="utf-8"), MASTERY_SECTIONS)
    return {
        name: written[name] if is_written(written.get(name, ""), template.get(name, "")) else ""
        for name in AGREED_SECTIONS
    }


def shown_sections(study: Path) -> tuple[str, str, bool]:
    """The task and the criterion, which the learner sees, and whether there is an answer key, which they do not."""
    task, criterion, key = agreed_sections(study).values()
    refuse_answer_in(task)
    refuse_answer_in(criterion)
    return task, criterion, bool(key)


def refuse_answer_in(text: str) -> None:
    if found := foreign_heading(text):
        raise SystemExit(
            f"study: learning/mastery.md has the heading {found[1]!r} in the part the learner sees, and it may hold the "
            "answer. Move an answer key under '## Grading notes', spelled like that. If it belongs to the task, make it "
            "a list item or bold text, or call it 'Part ...'."
        )


def contract_of(study: Path) -> str:
    """Fingerprint of what an attempt is judged against; '' until the task and the criterion are written."""
    sections = agreed_sections(study)
    if not all(sections[name] for name in AGREED_SECTIONS[:2]):
        return ""
    return fingerprint("\0".join(flat(text) for text in sections.values()))


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def target_of(study: Path) -> dict[str, str]:
    """Fingerprints of the question and the target capability in the brief, for those that are written."""
    brief = study / "brief.md"
    text = re.sub(r"(?s)<!--.*?-->", "", brief.read_text(encoding="utf-8")) if brief.is_file() else ""
    target = {}
    for name in ("primary question", "target capability"):
        match = re.search(rf"(?ims)^[ \t]*(?:[-*][ \t]+)?{name}:(.*?)(?=^[ \t]*[-*][ \t]|^#|\Z)", text)
        if match and is_written(match.group(1).strip(), ""):
            target[name] = fingerprint(flat(match.group(1)))
    return target


def agreed_contract(study: Path) -> str:
    """The fingerprint the learner last agreed to."""
    agreed = [event.get("contract", "") for event in read_events(study) if event.get("gate") == "scope_approved"]
    return agreed[-1] if agreed else ""


def verdict_of(text: str) -> str:
    """'pass', 'needs-practice', or '' when no verdict was given yet."""
    match = VERDICT_RE.match(text)
    return match.group(1).lower().replace(" ", "-") if match else ""


def read_attempt(path: Path) -> dict[str, str]:
    """What an attempt record says: contract, task, help used, response, verdict."""
    text = path.read_text(encoding="utf-8")
    sections = known_sections(text, ATTEMPT_SECTIONS)
    head = text.split("\n## ", 1)[0]

    def field(name: str) -> str:
        """Everything up to the next field, so that help noted on a line of its own counts."""
        match = re.search(rf"(?ms)^{name}:(.*?)(?=^(?:{'|'.join(ATTEMPT_FIELDS)}):|\Z)", head)
        return flat(match.group(1)) if match else ""

    response = sections.get("learner response, verbatim", "").replace(RESPONSE_PLACEHOLDER, "").strip()
    if re.fullmatch(r"\W*(?:todo|tbd|tba|fixme)\W*", response, re.IGNORECASE):
        response = ""
    return {
        "contract": field("Agreed task and criterion"),
        "help": field("Help used").replace(HELP_PLACEHOLDER, "").strip(" []*_`.-"),
        "task": sections.get("task as administered", ""),
        "response": response,
        "verdict": verdict_of(sections.get("verdict", "")),
    }


def attempts_of(study: Path) -> list[Path]:
    """Attempt records, oldest first."""
    return sorted((study / "learning" / "attempts").glob("mastery_*.md"), key=lambda path: path.stem)


def passing_attempt(study: Path) -> Path:
    """The latest attempt, if it can carry a mastery claim; otherwise say what is missing."""
    opened = attempts_of(study)
    if not opened:
        raise SystemExit(f"study: there is no attempt to approve; open one with study.py assess {study.name}")
    path = opened[-1]
    attempt = read_attempt(path)
    problem = ""
    if not attempt["response"]:
        problem = "it has no recorded answer (if it was opened by mistake, the learner can delete that file)"
    elif attempt["help"].lower() != "none":
        problem = f"'Help used' says {attempt['help'] or 'nothing'!r}; only an attempt with 'none' shows unaided ability"
    elif attempt["verdict"] != "pass":
        problem = "its Verdict section does not start with 'pass'"
    elif spoiled := earlier_answers(study, attempt["task"])[1]:
        problem = f"the same task was tried with help or judged needs-practice in {', '.join(spoiled)}; agree on another task"
    elif not attempt["contract"]:
        problem = "it does not name the agreed task and criterion; study.py assess opens a record that does"
    elif attempt["contract"] != contract_of(study):
        problem = "the task, the criterion, or the grading notes changed after it was opened"
    elif attempt["contract"] != agreed_contract(study):
        problem = "the learner has since agreed to a different task or criterion"
    if problem:
        raise SystemExit(f"study: {path.name} cannot carry a mastery approval: {problem}")
    return path


def confirm_mastery(study: Path) -> None:
    """Check again, on entry to `retained`, that the approvals still carry the claim.

    The question, the task, the verdict, or the latest attempt can change after
    an approval. Then it is withdrawn, so that it can be given again on what holds now.
    """
    moved = [
        gate
        for gate in ("evidence_approved", "experiments_approved", "mastery_approved")
        if question_moved(study, target_approved_for(study, gate))
    ]
    if moved:
        for gate in moved:
            reset_gate(study, gate, "the question in brief.md changed after it was given")
        raise SystemExit(
            f"study: brief.md asks something else than when {', '.join(moved)} was given; "
            "ask the learner whether each still holds for the new question"
        )
    approved = [
        event.get("attempt", "")
        for event in read_events(study)
        if event.get("type") == "approval" and event.get("gate") == "mastery_approved"
    ]
    try:
        problem = ""
        if passing_attempt(study).relative_to(study).as_posix() != (approved[-1] if approved else ""):
            problem = "study: the mastery approval was given for another attempt"
    except SystemExit as exc:
        problem = str(exc)
    if problem:
        reset_gate(study, "mastery_approved", "the approved attempt no longer carries it")
        raise SystemExit(problem)


def earlier_answers(study: Path, task: str) -> tuple[list[str], list[str]]:
    """Earlier attempts at this same task, and the names of those that gave something away.

    Help does, and so does a `needs-practice` verdict, which says what was missing.
    """
    listed, spoiled = [], []
    for path in attempts_of(study):
        attempt = read_attempt(path)
        if flat(attempt["task"]) != flat(task):
            continue
        answer = "" if attempt["response"] else "; no answer recorded"
        listed.append(f"{path.name} (help used: {attempt['help'] or 'not recorded'}{answer})")
        if attempt["help"].lower() not in ("", "none") or attempt["verdict"] == "needs-practice":
            spoiled.append(path.name)
    return listed, spoiled


def show_problem(path: Path) -> bool:
    """Print the problem of a practice item, up to the first heading that may announce the answer.

    Returns True when something was withheld, so the caller can say so
    without naming what it was.
    """
    sections = split_sections(path.read_text(encoding="utf-8"))
    shown = [(heading, body) for heading, body in sections if in_question(heading)]
    if not shown:
        raise SystemExit(f"study: {path.name} has no '## Problem' section; fill it from shared/templates/practice-item.md")
    withheld = len(shown) < len(sections)
    for heading, body in shown:
        if found := foreign_heading(body):
            body, withheld = body[: found[0]], True
        print(f"\n## {heading}\n")
        print(body.strip() or "[empty]")
    return withheld


def cmd_practice(study: Path, item: str = "") -> int:
    """Administer one practice item: problem sections only, then record the attempt."""
    data = load_manifest(study)
    require_interactive(study, data)
    practice = study / "learning" / "practice"
    items = sorted(practice.glob("*.md")) if practice.is_dir() else []
    if not items:
        print("no practice items recorded yet")
        print("ask the tutor for one, or bring your own problem; items live in learning/practice/*.md")
        print(f"start one from {(TEMPLATES / 'practice-item.md').relative_to(ROOT).as_posix()}")
        return 0
    if not item:
        print("practice items:")
        for candidate in items:
            print(f"  {candidate.stem}")
        print(f"administer one with: python3 tools/study.py practice {study.name} --item <name>")
        return 0
    matches = [candidate for candidate in items if candidate.stem == item or candidate.name == item]
    if not matches:
        names = ", ".join(candidate.stem for candidate in items)
        raise SystemExit(f"study: no practice item {item!r} (have: {names})")
    target = matches[0]
    print(f"practice item: {target.relative_to(study).as_posix()}")
    withheld = show_problem(target)
    if withheld:
        print(
            "\n[only the problem is shown. Hints, the solution, and whatever stands under a heading this tool does not "
            "know are withheld; ask for any of it whenever you want, also if the problem looks incomplete]"
        )
    append_event(study, {"type": "practice", "item": target.stem, "actor": "human"})
    print(f"\nrecord the attempt under '## Attempt record' in {target.relative_to(study).as_posix()}")
    return 0


def cmd_assess(study: Path, show: bool = False) -> int:
    """Open an unaided mastery attempt, or with `show` only print what the learner is asked to agree to.

    Needs a task and a criterion the learner agreed to, and nothing else: no
    baseline and no particular route. The record names what was agreed, so a
    later change to the task or the criterion cannot pass unnoticed. Opening a
    new attempt withdraws an earlier mastery approval; the new result decides.
    A task the learner was helped with, or was told they had not passed, cannot
    be asked again: the answer would show recall.
    """
    data = load_manifest(study)
    require_interactive(study, data)
    task, criterion, has_key = shown_sections(study)
    shown = (
        f"## Mastery task\n\n{task or '[not written yet]'}\n\n"
        f"## What counts as demonstrated\n\n{criterion or '[not written yet]'}"
    )
    if has_key:
        shown += "\n\n[there is an answer key for the assessor; it stays closed until the verdict]"
    if show:
        print(shown)
        return 0
    if data.get("status") == "retained":
        raise SystemExit("study: this study is retained; use study.py revisit for a delayed review")

    if not task or not criterion:
        missing = "mastery task" if not task else "agreed criterion ('What counts as demonstrated')"
        raise SystemExit(f"study: learning/mastery.md has no {missing} yet. Write it with the learner, then assess.")
    contract = contract_of(study)
    if (data.get("gates") or {}).get("scope_approved") is not True or agreed_contract(study) != contract:
        raise SystemExit(
            "study: the learner has not agreed to the task and criterion as they now stand in learning/mastery.md. "
            f"Show them both (study.py assess {study.name} --show), then: "
            f"python3 tools/study.py approve {study.name} scope --note \"<their words>\""
        )
    earlier, spoiled = earlier_answers(study, task)
    if spoiled:
        raise SystemExit(
            f"study: this task was already tried with help or judged needs-practice ({', '.join(spoiled)}), so "
            "answering it again would show recall. Agree on a different task, or redo this one as practice."
        )

    baseline = study / "learning" / "baseline.md"
    has_baseline = baseline.is_file() and BASELINE_SENTINEL not in baseline.read_text(encoding="utf-8")
    baseline_line = (
        "Baseline: learning/baseline.md"
        if has_baseline
        else "Baseline: none recorded; this attempt shows present ability, not how much was gained"
    )

    attempts = study / "learning" / "attempts"
    attempts.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    record = attempts / f"mastery_{stamp}.md"
    suffix = 1
    while record.exists():
        suffix += 1
        record = attempts / f"mastery_{stamp}_{suffix:02d}.md"
    record.write_text(
        f"# Mastery attempt {stamp}\n\n"
        f"Agreed task and criterion: {contract}\n"
        f"Help used: {HELP_PLACEHOLDER}\n"
        f"{baseline_line}\n"
        f"Earlier attempts at this same task: {'; '.join(earlier) or 'none'}\n\n"
        f"## Task as administered\n\n{task}\n\n"
        f"## Learner response, verbatim\n\n{RESPONSE_PLACEHOLDER}\n\n"
        "## Capability judgments\n\n"
        "| Capability | Demonstrated unaided | Evidence from the response |\n|---|---|---|\n"
        "| [capability] | yes / no | [quote] |\n\n"
        "## Verdict\n\n[pass | needs-practice] [rationale; on needs-practice name the weakest capability]\n",
        encoding="utf-8",
    )
    append_event(
        study,
        {"type": "assessment", "record": record.relative_to(study).as_posix(), "contract": contract, "actor": "human"},
    )
    reset_gate(study, "mastery_approved", "a new attempt was opened")

    print("mastery assessment: unaided; asking for help is fine and turns this attempt into practice")
    print(baseline_line)
    if earlier:
        print(f"this same task was opened before: {'; '.join(earlier)}")
    print(f"attempt record: {record.relative_to(study).as_posix()}")
    print(f"\n{shown}")
    print(
        "\nwhen finished, fill in 'Help used', get the assessor's verdict into the record, then record the decision:\n"
        f"  python3 tools/study.py approve {study.name} mastery --note \"...\""
    )
    return 0


def cmd_revisit(study: Path, early: bool = False) -> int:
    """Show the mastery task again when its delayed review is due, or `early` when the learner wants it now."""
    data = load_manifest(study)
    require_interactive(study, data)
    mastery = study / "learning" / "mastery.md"
    if not mastery.is_file():
        raise SystemExit(f"study: {mastery} not found")
    today, due = dt.date.today().isoformat(), last_review_date(mastery.read_text(encoding="utf-8"))
    if not due:
        print("no delayed review scheduled yet; append one under Reviews in learning/mastery.md")
    elif due > today:
        print(f"next retrieval is scheduled for {due}; nothing due today ({today})")
    else:
        print(f"due for retrieval today ({today}), scheduled {due}")
    if not early and (not due or due > today):
        print("to answer it now anyway: add --early")
        return 0
    task = agreed_sections(study)["mastery task"]
    refuse_answer_in(task)
    print(f"\n## Mastery task\n\n{task or '[no task recorded]'}")
    print("\n[keep the learning note closed until the answer is complete, then append the result under Reviews]")
    return 0


def cmd_reopen(study: Path) -> int:
    """Report what reopening a finished study needs. Read-only.

    Checks pinned checkouts, archive-record resolvability, and registry
    snapshot availability so a completed study can be evaluated from the
    current checkout without mining git history. State itself only moves
    through status-set.
    """
    data = load_manifest(study)
    mode = data.get("mode")
    status = data.get("status")
    cleaned = data.get("cleaned") or ""
    print(f"{data.get('id', study.name)}: {data.get('title', '')}")
    print(f"mode: {mode}  status: {status}" + (f" (cleaned {cleaned})" if cleaned else ""))
    if mode == "interactive":
        if status == "closed":
            print(f"pick it up again with: python3 tools/study.py status-set {study.name} learning --note \"...\"")
        elif status == "retained":
            print("retained interactive studies stay terminal; retrieval reviews run via study.py revisit")
        else:
            print("this interactive study is still open; continue with /learn")
        return 0

    problems: list[str] = []

    repos = study / "sources" / "repos.yaml"
    if repos.is_file():
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "verify_pins.py"), str(study)],
            capture_output=True,
            text=True,
        )
        print(proc.stdout.strip())
        if proc.returncode != 0:
            if proc.stderr.strip():
                print(proc.stderr.strip())
            problems.append("pinned checkouts no longer match the recorded commits")
    else:
        print("pinned checkouts: none recorded")

    archive = study / "archive.yaml"
    if archive.is_file():
        try:
            record = yaml.safe_load(archive.read_text(encoding="utf-8"))
        except yaml.YAMLError:
            record = None
        if not isinstance(record, dict):
            problems.append("archive.yaml is unreadable")
        else:
            removed = record.get("removed") or []
            if not removed:
                print("archive: cleaned, nothing was removed; knowledge core complete")
            else:
                ok, reason = check_all.archive_status(study, record)
                if ok is False:
                    problems.append(f"{len(removed)} archived paths are not retrievable: {reason}")
                elif ok is None:
                    print(f"archive: {len(removed)} removed paths recorded; {reason}")
                else:
                    print(f"archive: {len(removed)} removed paths retrievable ({reason})")
    elif cleaned:
        problems.append("cleaned study has no archive.yaml; evidence locators are not resolvable")
    else:
        print("archive: study not cleaned, all declared paths should be live")

    registry = study / "sources" / "registry.yaml"
    if registry.is_file():
        try:
            reg = yaml.safe_load(registry.read_text(encoding="utf-8"))
            entries = (reg or {}).get("sources") if isinstance(reg, dict) else []
        except yaml.YAMLError:
            entries = []
        missing = []
        for entry in entries or []:
            if not isinstance(entry, dict):
                continue
            snapshot = entry.get("snapshot")
            if isinstance(snapshot, str) and snapshot and not (study / snapshot).exists():
                missing.append(str(entry.get("key", "?")))
        if missing:
            shown = ", ".join(missing[:5]) + (" ..." if len(missing) > 5 else "")
            print(f"snapshots: {len(missing)} historical (refetch from url when current behavior matters): {shown}")
        else:
            print("snapshots: all present")

    if status == "done":
        print(f"reopen with: python3 tools/study.py status-set {study.name} review --note \"reopen: <reason>\"")
    elif status == "review":
        if mode == "paper-reading":
            print("already reopened; resume presenting, analyzing, or gathering as the review directs")
        else:
            print("already reopened; resume drafting, gathering, or experimenting as the review directs")
    if problems:
        print("problems:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "new":
        import new_study  # noqa: PLC0415

        return new_study.main(argv[1:])

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="show mode, state, gates, and next action")
    p_status.add_argument("study", help="study id or directory")

    p_set = sub.add_parser("status-set", help="move the study along its transition graph")
    p_set.add_argument("study", help="study id or directory")
    p_set.add_argument("status", help="target status for this study's mode")
    p_set.add_argument("--note", required=True, help="why the study moves now")

    p_approve = sub.add_parser("approve", help="record a human gate decision")
    p_approve.add_argument("study", help="study id or directory")
    p_approve.add_argument(
        "gate",
        help="gate name, e.g. sources, notes, experiments, draft, review, scope, evidence, mastery, paper, analysis, deck",
    )
    p_approve.add_argument("--note", required=True, help="what was inspected and why this is approved")
    p_approve.add_argument("--evidence", default="", help="what was inspected, in more detail than the note")
    p_approve.add_argument("--reopen", default="", help="what would reopen this decision")
    p_approve.add_argument(
        "--verdict",
        choices=("PASS", "CONDITIONAL"),
        default="PASS",
        help="skill verdict written to last_gate_verdict; check_all requires it for done/retained studies",
    )

    p_approve.add_argument(
        "--recorded-by",
        choices=("human", "agent"),
        default="human",
        help="who types the command in; an agent recording a learner's explicit yes passes 'agent'",
    )

    p_practice = sub.add_parser("practice", help="interactive: administer a practice item, problem only")
    p_practice.add_argument("study", help="study id or directory")
    p_practice.add_argument("--item", default="", help="practice item stem to administer; omit to list")

    for name, help_text in (
        ("assess", "interactive: open the unaided mastery attempt"),
        ("revisit", "interactive: show the mastery task again when its delayed review is due"),
        ("reopen", "report what reopening a finished study needs (read-only)"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("study", help="study id or directory")
        if name == "assess":
            p.add_argument("--show", action="store_true", help="print the task and the criterion; open no attempt")
        if name == "revisit":
            p.add_argument("--early", action="store_true", help="show the task before its date")

    args = parser.parse_args(argv)
    study = resolve_study(args.study)
    if args.command == "status":
        return cmd_status(study)
    if args.command == "status-set":
        return cmd_status_set(study, args.status, args.note)
    if args.command == "approve":
        return cmd_approve(
            study,
            args.gate,
            args.note,
            evidence=args.evidence,
            reopen=args.reopen,
            verdict=args.verdict,
            recorded_by=args.recorded_by,
        )
    if args.command == "practice":
        return cmd_practice(study, item=args.item)
    if args.command == "assess":
        return cmd_assess(study, show=args.show)
    if args.command == "revisit":
        return cmd_revisit(study, early=args.early)
    if args.command == "reopen":
        return cmd_reopen(study)
    parser.error(f"unknown command {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
