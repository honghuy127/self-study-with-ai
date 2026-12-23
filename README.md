# Structured Self-Study with AI Agents

[![check](https://github.com/honghuy127/self-study-with-ai/actions/workflows/check.yml/badge.svg)](https://github.com/honghuy127/self-study-with-ai/actions/workflows/check.yml)

A system for studying technical topics in depth with AI agents, built so that
you end up knowing something and can show where every claim came from.

Three study modes sit on one evidence kernel. In **delegated mode** you pose a
question and specialist agents gather sources, write anchored notes, and draft
a technical report. In **interactive mode** you learn with a tutor and lead the
way: you pick the question, the order, and the depth, and stop when you have
what you came for. If you want to know whether you can do it alone, a separate
agent that never saw the tutoring judges an unaided attempt. In
**paper-reading mode** agents analyze one exact paper and turn the approved
analysis into a presentation. Around all three sit the two things that make
the effort compound: a queryable knowledge base that studies distill into, and
a retrieval schedule that brings it back before you forget it.

The goal is not to automate research but to make AI-assisted study auditable
and cumulative. A chat transcript rots: months later you cannot tell which
statements came from verified sources and which came from a plausible-sounding
model, and you have forgotten the answer anyway. This workflow forces the
first distinction into the open, with `[CITATION NEEDED]` markers instead of
confident prose, local source snapshots, and explicit claim truth states. It
answers the second by treating what you learned as an asset with a review
schedule rather than as a finished document.

Everything is plain files, so oversight equals reading git diffs.

## The loop

```text
small question ──▶ /ask ──────────────────────▶ inbox note ──┐
want to learn  ──▶ /learn ──▶ conversation, practice ────────┤
                                                             ├──▶ knowledge unit ──▶ /review-due
real question  ──▶ /new-study ──▶ study ──▶ report ──────────┘
                                  (human gates)
```

A small question costs one command and produces one anchored note. Learning
something starts a conversation. A question you hand over becomes a study with
human gates. All three can end in the same place: a knowledge unit that gets
asked back to you on a schedule.

## Getting started

### Requirements

- Python 3.10 or newer, and `pip install -r requirements.txt` (PyYAML)
- git
- `latexmk` or `tectonic`, only if you build reports or slides
- `pdftotext` (poppler), only for paper snapshots during gathering
- An agent harness: [OpenCode](https://opencode.ai),
  [Claude Code](https://claude.com/claude-code), or Codex. OpenCode and
  Claude Code are generated from the same source, see [Runtimes](#runtimes).

```bash
git clone https://github.com/honghuy127/self-study-with-ai.git
cd self-study-with-ai
# The research playbooks live in a sibling checkout (optional; the vendored
# dossier scripts work without it)
git clone https://github.com/honghuy127/cs-ai-research-skills.git ../cs-ai-research-skills
pip install -r requirements.txt
python3 tools/check_all.py     # should pass on a fresh clone
```

Every command in this repo is written `python3`. On Windows use `python` or
`py -3`; nothing else differs, and there are no shell scripts.

### Four entry points

```bash
# Small: one question, verified sources, no study directory
python3 tools/inbox.py new "Why does RoPE need a base?"     # or /ask "..."

# Learn it yourself: no form to fill in, type this in the agent
#   /learn "Why does attention divide by sqrt(d_k)?"

# Hand it over: a gated study
python3 tools/new_study.py transformer-length-extrapolation \
  --title "How do transformers extrapolate to longer sequences?" \
  --mode delegated --intent survey

python3 tools/new_study.py attention-is-all-you-need-reading \
  --title "Attention Is All You Need: paper reading" --mode paper-reading

# Recurring: what needs rehearsing today
python3 tools/review.py due
```

Each study lives in `studies/YYYY-MM_<slug>/`. For delegated and paper-reading
studies, fill in `brief.md` (purpose, questions, scope, budgets, stop rules,
and the mode-specific contract); agents refuse to act on a blank template. An
interactive study needs only your question, and the tutor can write it down
for you.

If you would rather read a finished study than start one, both example studies
in [`examples/`](examples/) are complete and tracked.

## How a study flows

Every study declares a mode at scaffold time; there is no default.

<!-- BEGIN GENERATED: pipelines -->
```text
interactive:   scoped <-> diagnosing <-> learning <-> practicing <-> assessing, in any order; assessing --> retained; closed at any time
delegated:     proposed --> gathering --> summarizing --> experimenting --> drafting --> review --> done
paper-reading: proposed --> gathering --> analyzing --> presenting --> review --> done
```
<!-- END GENERATED: pipelines -->

<!-- BEGIN GENERATED: modes -->
| Mode | What it does | Gates, in order |
|---|---|---|
| `interactive` | you learn with a tutor, in your own order; an unaided mastery check is available when you want one | `scope_approved`, `evidence_approved`, `experiments_approved`, `mastery_approved` |
| `delegated` | agents investigate and return a traceable report | `sources_approved`, `notes_approved`, `experiments_approved`, `draft_approved`, `review_signed_off` |
| `paper-reading` | agents analyze one approved paper into a comprehensive deck | `paper_approved`, `analysis_approved`, `deck_approved`, `review_signed_off` |
<!-- END GENERATED: modes -->

In delegated and paper-reading modes, each arrow is a human gate: the agent
stops, you read what it produced, and you approve (`python3 tools/study.py
approve <study-id> <gate> --note "..."`) before the next stage runs.

### Learning in your own order

Interactive mode has no fixed route. Ask for an explanation, a worked example,
a hint, or the answer; skip what you know; follow a side question; change the
goal; bring your own problem. The tutor suggests next steps and says plainly
when something is wrong. A first unaided try, a concept map, practice, and a
mastery check are there when you want them.

Gates apply only to a claim of mastery (`retained`): you agree on the task
before the attempt, the assessor judges what you wrote, and you decide whether
to accept the verdict. The approval needs your latest attempt to be answered
without help and judged a `pass`; changing the task or trying again reopens it,
while your approval of the sources stays until the question itself changes.
After help or a `needs-practice`, the next check uses a different task,
because repeating the same one would only show that you remember it. Saying yes
in the conversation is enough; the agent records it with your words. If you
have what you came for, stop: `closed` is a complete ending that claims
nothing, and you can pick the study up again.

Four dimensions are independent of the mode:

<!-- BEGIN GENERATED: dimensions -->
| Dimension | Values | Controls |
|---|---|---|
| Intent | `understand`, `solve`, `build`, `compare`, `decide`, `refresh`, `survey` | Question and synthesis shape; enforced by lint_report.py where it promises a section |
| Assurance | `quick`, `grounded`, `audited` | Verification depth; `audited` adds a claims dossier and independent review |
| Methodology | `source-only`, `static-code`, `experimental`, `mixed` | What counts as evidence; only experimental and mixed enter `experimenting` |
| Deliverables | `learning-note`, `implementation`, `decision-brief`, `report`, `slides`, `none` | Outputs to scaffold |
<!-- END GENERATED: dimensions -->

Intent is enforced, not just recorded. It seeds the brief's questions at
scaffold time and binds the finished deliverable, which `tools/lint_report.py`
checks once a study reaches `review`:

<!-- BEGIN GENERATED: intents -->
| Intent | Shape of the answer | Deliverable must contain |
|---|---|---|
| `understand` | explain a mechanism from first principles; the answer is a derivation or causal account | no structural requirement |
| `solve` | resolve one concrete problem; the answer is an approach with its failure conditions | approach or solution |
| `build` | produce something runnable; the answer is an implementation plus what it was verified against | implementation |
| `compare` | place systems side by side on fixed dimensions; the answer is a matrix, not a narrative | comparison section, comparison table |
| `decide` | reach a defensible decision; the answer names the option taken and what would reverse it | recommendation |
| `refresh` | re-establish something you once knew; the answer is a delta against prior understanding | no structural requirement |
| `survey` | map a literature or landscape; the answer is organized coverage with its limits stated | coverage or scope |
<!-- END GENERATED: intents -->

Methodologies that do not run experiments skip the experiment stage entirely;
their `experiments_approved` gate is `n_a` rather than a checkbox nobody can
honestly flip. Assurance sets how much verification the study pays for:
`quick` (the default for interactive studies) needs registry entries with
canonical metadata, `grounded` (the default elsewhere) adds local snapshots
and anchored notes, and `audited` adds a claims dossier plus independent
review.

## Who does what

Eight specialist roles, each confined to its own write zone:

| Agent | Stage | Role | Writes |
|---|---|---|---|
| researcher | gathering | Searches scholarly and official sources, verifies each against a canonical page or DOI, snapshots papers and pages, pins local codebases | `sources/`, `.research/evidence.jsonl` |
| summarizer | summarizing | One structured note per source, every claim anchored to a page, section, or code line. No web access | `notes/`, registry status fields |
| paper analyst | analyzing | Paper-reading only: one target paper into a claim-evidence map and teaching blueprint. No web access | `notes/_paper-analysis.md` |
| experimenter | experimenting | Experimental methodologies only: pinned dependencies, isolated runs, per-run manifests; smoke tests never count as evidence | `experiments/`, `.research/claims.jsonl` |
| writer | drafting / presenting | Turns approved notes or the approved analysis into a report or deck. No web access | `report/`, `slides/` |
| reviewer | review | Adversarial pass: claim traceability, citation honesty, numbers, style. Stands in when Claude or Codex cannot run | `reviews/` |
| tutor | any interactive state but assessing | Interactive: the guide your main session follows while teaching; as a subagent, drafts maps and practice items | `learning/` minus the mastery record, `outputs/` |
| assessor | assessing | Interactive: judges your recorded unaided attempt in its own context, without the tutoring history | `learning/mastery.md`, `learning/attempts/` |

The writer has no web access, so a deliverable rests on what is in the study.
The assessor starts without the tutoring conversation, is told to leave the
journal and the practice solutions closed, and can write only the assessment
records, so its verdict is about your answer. `tests/test_agents.py` fails if
the tutor's or the assessor's write zone or web access is widened; how far a
harness enforces them is under [Runtimes](#runtimes). While teaching, the main session is not
confined to a zone and follows the tutor guide by instruction.

## What a study looks like

```text
studies/<YYYY-MM_slug>/
├── brief.md                   # your input: purpose, questions, scope, budgets, stop rules
├── study.yaml                 # manifest: schema_version, mode, dimensions, status, human gates
├── events.jsonl               # append-only log of transitions and gate decisions
├── sources/registry.yaml      # every gathered source with bibtex key + trust tier
├── sources/repos.yaml         # pinned local codebase checkouts (codebase studies)
├── sources/docs/              # pdftotext and page snapshots; PDF binaries are never committed
├── notes/                     # source notes plus synthesis or paper analysis
├── learning/                  # interactive: journal, plus baseline, map, practice, mastery, attempts as wanted
├── outputs/                   # interactive: your learning note
├── experiments/               # runnable code with pinned deps (experimental methodology only)
├── report/main.tex + refs.bib # technical report, built with tools/build.py
├── slides/deck-plan.md        # talk contract, storyboard, evidence map, visual QA record
├── slides/main.tex + refs.bib # beamer deck and deliverable-local generated bibliography
├── reviews/                   # one report per reviewer and round: r1-claude.md, r1-codex.md
└── .research/                 # epistemic dossier (claims, evidence, run ledger), audited assurance
```

## The two state layers

- **Workflow state** (`study.yaml.status`): where the study sits in its
  pipeline, human-gated, moved only by `tools/study.py`.
- **Epistemic state** (`.research/claims.jsonl`): the truth state of each
  claim. Claims from experimental methodologies move `PROPOSED → ... →
  EXECUTED → ANALYZED → VERIFIED → REPORTED`; source-grounded claims move
  `PROPOSED → VERIFIED → REPORTED`. A claim enters a report or deck only if it
  is `VERIFIED` or traces to an eligible source note.

The dossier audit checks the links, not the science: every evidence-bearing
claim must point at evidence records or run manifests that exist, hash-check
against disk, and carry no unresolved gap markers.

## The knowledge base

`shared/knowledge/` holds one page per durable idea, with structured
frontmatter (id, question, prerequisites, source ids, misconceptions, review
state). It is what makes a fifth study cheaper than the first.

```bash
python3 tools/knowledge.py search "attention scaling variance"   # before gathering
python3 tools/knowledge.py new attention.scale --question "Why 1/sqrt(d_k)?"
python3 tools/knowledge.py index      # rebuild INDEX.md and index.json
python3 tools/knowledge.py link       # dangling prerequisites, duplicate ids, broken [[links]]
python3 tools/knowledge.py supersede attention.scale attention.scale-v2
python3 tools/knowledge.py --dir examples/knowledge search "attention"   # the shipped base
```

`check_all.py` fails on a stale index, a duplicate id, or a link that resolves
to nothing, so the base cannot rot into a folder of orphans. It checks every
base it finds: the shipped `examples/knowledge/` and your own
`shared/knowledge/`.
[`examples/knowledge/attention-scale.md`](examples/knowledge/attention-scale.md)
shows the shape: the answer, the anchored evidence behind it, the limits, and
the misconceptions worth catching later.

## Retrieval, so the study survives

```bash
python3 tools/review.py due                          # what needs rehearsing today
python3 tools/review.py run attention.scale          # asks the question, withholds the answer
python3 tools/review.py record attention.scale --result recalled
python3 tools/review.py schedule attention.scale --in 7d
python3 tools/review.py postpone attention.scale --in 3d   # not today; keeps the interval
```

Scheduling is a fixed expanding ladder (1, 7, 30, 90, 180, 365 days): recalled
moves out one rung, partial or with a hint repeats the interval, missed drops
to the first. Every
outcome is appended to `shared/review-log.jsonl`, so the record outlives any
change to the algorithm. `review.py due` also surfaces delayed reviews
scheduled inside interactive mastery records, so one command answers "what is
due today" across the whole repo.

## Finishing a study

When a study reaches `done` and you sign off, `tools/cleanup_study.py` slims
it to its knowledge core (brief, notes, report sources, registry) and packs
everything it removes:

```bash
python3 tools/cleanup_study.py studies/<slug> --dry-run
python3 tools/cleanup_study.py studies/<slug>
```

Nothing is deleted until it is inside a verified archive. Cleanup writes
`archive/<study-id>.zip`, reopens it, confirms every packed file is present at
its recorded size, and only then removes the originals. `archive.yaml` records
the archive path, its sha256, its file count, and a retrieval command that
works in any checkout, and `check_all.py` fails if that archive later goes
missing or stops matching its checksum. `--no-archive` deletes without
packing, and requires `--force`.

## Command reference

Agent-driven, as slash commands in either harness:

| Command | What it does |
|---|---|
| `/ask "<question>"` | One question, up to five verified sources, into `shared/inbox/`. No study directory |
| `/new-study <topic>` | Scaffolds a study; `--mode` required |
| `/gather <study-dir>` | The researcher collects sources, verifies metadata, and snapshots papers and pages |
| `/draft <study-dir>` | Delegated: summarizes unnoted sources, runs experiments where the methodology calls for them, then drafts `report/main.tex`. Stops at each gate |
| `/read-paper <study-dir>` | Paper-reading: verifies one target, produces the anchored analysis, then builds and visually verifies the deck |
| `/learn "<topic>"` or `/learn <study-dir>` | Interactive: start learning, or pick up where you left off, in any order |
| `/practice <study-dir> [item]` | Try an item or your own problem; hints and solution stay hidden until you ask |
| `/assess <study-dir>` | Unaided mastery check, at any time; an independent assessor judges your recorded answer |
| `/review <study-dir> [file]` | Claude and Codex each review a draft, or your own work, separately; you get one compared list |
| `/review-due` | Today's retrieval practice across every knowledge unit and mastery record |

Human-driven, via the CLIs:

| Command | What it does |
|---|---|
| `python3 tools/study.py status <id>` | Mode, state, gates, artifacts, intent contract, allowed transitions, next action |
| `python3 tools/study.py status-set <id> <status> --note "..."` | Moves along the transition graph; refuses invalid jumps and ungated entries |
| `python3 tools/study.py approve <id> <gate> --note "..."` | Records a human gate decision in `events.jsonl`; `--verdict`, `--evidence`, `--reopen` |
| `python3 tools/study.py practice <id> --item <name>` | Prints the problem, withholds hints and solution, logs the attempt |
| `python3 tools/study.py assess <id>` | Opens a new attempt record and prints the task and the criterion; refuses until you have agreed to both. `--show` only prints them |
| `python3 tools/study.py revisit <id>` | Shows the mastery task again when its delayed review is due; `--early` shows it before that |
| `python3 tools/study.py reopen <id>` | Read-only report of what a finished study needs to reopen |
| `python3 tools/knowledge.py search "<question>"` | What the repo already knows. Run this before gathering |
| `python3 tools/knowledge.py new\|index\|link\|show\|supersede` | Create, index, validate, read, retire knowledge units |
| `python3 tools/review.py due\|run\|record\|schedule\|postpone\|log` | The retrieval loop |
| `python3 tools/inbox.py new\|list\|promote\|distill` | The cheap path, and its two graduations |
| `python3 tools/inbox.py queue add\|list\|start` | Reading queue, straight into a paper-reading study |
| `python3 tools/cross_review.py <id> [file] --focus "..."` | One read-only review from Claude and one from Codex; `--dry-run` shows the prompt first |

## Reviews by Claude and Codex

Ask for a review of anything: a report draft, a derivation, a practice answer,
a learning note. `tools/cross_review.py` gives the same files to the `claude`
and `codex` CLIs, which work separately, and saves both reports in the study's
`reviews/`. Both start without your settings, skills, plugins, MCP servers, or
web access, and can read this repository but not change it. Codex does still read
your personal `~/.codex/AGENTS.md`, if you have one. The agent then checks the
findings against your files and tells you which ones hold and who found them.
You decide what to change.

This needs both CLIs installed and signed in, and it uses your quota on each.
If one is missing, you get the other report and a clear note that there was
only one. The files you name, and others in this repository that a reviewer
opens to check them, are sent to both Anthropic and OpenAI.

## Build a report or deck

```bash
python3 tools/gen_bib.py studies/<slug>
python3 tools/build.py report studies/<slug>
python3 tools/build.py slides studies/<slug>
python3 tools/build.py both   studies/<slug>
```

Reports use the style chosen at scaffold time via `report_style` in
`study.yaml`: `neurips` (the official NeurIPS 2025 style in preprint mode) or
`plain`. Decks are Beamer through metropolis; the density limits, title case,
evidence map, and visual QA rules live in
[`shared/templates/slides/README.md`](shared/templates/slides/README.md).

## Lint and audit

```bash
python3 tools/check_all.py                       # the whole gate (pre-review, CI)
python3 tools/check_all.py --skip-finished       # the offline gate: finished studies exempt
python3 tools/lint_report.py studies/<slug>
python3 tools/research.py studies/<slug> audit_research.py
python3 tools/research.py studies/<slug> relativize   # make a dossier portable
```

`check_all.py` is the pre-review gate. It lints every study in `studies/` and
`examples/`, validates every manifest against `tools/contracts.py`, checks
that every artifact path resolves or is retrievable from its archive, checks
briefs for leftover template guidance, validates knowledge-unit frontmatter
and the knowledge base's index and links, audits every `.research/` dossier,
fails on git-tracked PDF binaries, checks that the generated doc tables and
generated runtimes are current, checks the vendored dossier scripts and their
upstream pin, and runs the unit tests. Groups with nothing to check report
`NOT_ASSESSED` instead of collapsing into `PASS`.

Run the gate offline before every commit instead of paying for it in CI. The
tracked hook runs both legs (`check_all.py --skip-finished` and ruff) on
every commit:

```bash
git config core.hooksPath tools/hooks    # once per clone
```

Finished studies (`status: done`, `retained`, or `closed`) are exempt from the
offline gate: they change only through a human reopen, which moves them back
to an open status. Without the exemption, per-commit
cost would grow with every archived study (one lint subprocess per study, one
audit per dossier). The full gate without the flag stays the pre-review gate;
run it when finishing or reopening a study.

`.github/workflows/check.yml` remains as a single-leg Linux backstop running
the full gate, so a finished study whose manifest was flipped by hand is
still caught. The 105-second deterministic reproduction of the audited
example is part of neither; run it by hand when the dossier or its experiment
code changes:

```bash
SSWA_REPRODUCE=1 python3 -m unittest tests.test_dossier_example.AuditedExampleTests.test_experiment_is_deterministic_from_its_seed
```

Source PDFs are never committed. The registry's `pdf` field holds a remote URL
and the local evidence is a pdftotext snapshot under `sources/docs/`, so the
evidence base survives URL rot without binaries in git.

## Runtimes

The agents and commands are defined once, in [`runtime/`](runtime/), and
rendered into both harnesses by `python3 tools/sync_runtimes.py`. Never edit
the generated directories; `check_all.py` fails when they drift.

The harnesses enforce write zones differently: OpenCode takes each zone as
per-glob edit permissions, while Claude Code carries the zone in agent prose
plus a `PreToolUse` hook for the repo-wide invariants. See
[CLAUDE.md](CLAUDE.md) for the details and for the hook's configuration.

The portable [`github`](.agents/skills/github/SKILL.md) adapter lives in
`.agents/skills/`, which Codex and OpenCode both discover. It is generated
into `.claude/skills/` for Claude Code by `python3 tools/sync_runtimes.py`.
Both adapters load the same externally maintained
[`github-collaboration.md`](.opencode/skills/conduct-cs-ai-research/references/github-collaboration.md)
playbook from the sibling skill checkout at `../cs-ai-research-skills`, so
there is no copied playbook. The link `.opencode/skills/conduct-cs-ai-research`
points at that checkout.

## The example studies

Two finished studies ship in [`examples/`](examples/), tracked in git, both
signed off and left uncleaned so the whole shape stays visible.

`2026-08_scaled-dot-product-attention` is the light path: grounded,
source-only, one verified source, answering why attention divides by
`sqrt(d_k)` and separating what its source establishes from what it merely
suspects. `2026-08_attention-logit-variance` is the heavy one: `audited`
assurance and `experimental` methodology, measuring what the first study
derived, with two recorded runs, per-run manifests with content hashes, a
claims ledger, and an independent replication behind every reported claim.
[`examples/knowledge/`](examples/knowledge/) holds the units they distilled
into, so the examples cover the whole lifecycle rather than stopping at a
report.

CI validates all of it exactly as it validates your own studies and units.
Read [`examples/README.md`](examples/README.md) for how to reproduce the
audited study's runs, for the two ways a committed dossier stops being
portable, and for what the examples deliberately leave out.

## Your content stays private

The repository tracks the workflow machinery: templates, tools, agents,
skills, docs, and the two example studies. Your own studies, questions, and
accumulated knowledge are your data, not machinery, and are gitignored by
default: `studies/`, `archive/`, `shared/knowledge/`, `shared/inbox/`,
`shared/queue.yaml`, `shared/review-log.jsonl`, `shared/glossary.md`,
`shared/library.bib`. A fresh clone contains the full machinery plus the
examples, and nothing about your reading or learning record, unless you opt in
by un-ignoring those paths.

## Repository layout

```text
.github/workflows/check.yml    # CI backstop: check_all.py + ruff, one Linux leg (the gate runs pre-commit)
runtime/                       # single source of truth for agents and commands
├── agents/                    # eight specialist roles with neutral write zones
└── commands/                  # lifecycle entry points
.opencode/                     # generated: OpenCode agents and commands
└── skills/conduct-cs-ai-research/   # symlink to ../cs-ai-research-skills: research playbooks and gates
.claude/                       # generated: Claude Code agents, commands, skills, and zone-guard hook
.agents/skills/github/         # GitHub adapter shared by Codex and OpenCode
examples/                      # two finished studies and the units they distilled
├── 2026-08_scaled-dot-product-attention/   # grounded, source-only
├── 2026-08_attention-logit-variance/       # audited, experimental: runs, manifests, claims dossier
└── knowledge/                 # what those studies left behind
studies/                       # your studies (gitignored)
shared/
├── templates/                 # brief, notes, study.yaml, learning-*, practice-item, inbox-note, knowledge-unit
│   ├── latex/                 # report templates: neurips/ (vendored style) and plain/
│   └── slides/                # beamer skeleton plus design principles
├── knowledge/                 # your knowledge units, INDEX.md, index.json (gitignored)
├── inbox/                     # your question notes (gitignored)
├── review-log.jsonl           # your retrieval history (gitignored)
├── library.bib, glossary.md   # merged bibliography and cross-study terms (gitignored)
tools/
├── contracts.py               # single source of truth: modes, states, gates, transitions, intents
├── study.py                   # lifecycle CLI: status, status-set, approve, practice, assess, revisit, reopen
├── new_study.py               # scaffolder (--mode required)
├── knowledge.py               # knowledge base: new, index, search, link, show, supersede
├── review.py                  # retrieval: due, run, record, schedule, postpone, log
├── inbox.py                   # cheap path and reading queue
├── cross_review.py            # one review from Claude and one from Codex, read-only and separate
├── build.py                   # latexmk/tectonic wrapper for report/ and slides/
├── gen_bib.py                 # generate refs.bib from registry bibtex blocks
├── lint_report.py             # prose, citation, and intent-contract linter
├── check_all.py               # repo-wide gate (see Lint and audit)
├── hooks/pre-commit           # opt-in offline gate (git config core.hooksPath tools/hooks)
├── cleanup_study.py           # pack and slim a signed-off study; writes archive.yaml
├── pin_repos.py, verify_pins.py   # pin and verify local codebase checkouts
├── docsgen.py                 # render the contract tables in README.md and AGENTS.md
├── sync_runtimes.py           # generate .opencode/ and .claude/ from runtime/
├── sync_skill.py              # refresh the vendored dossier scripts from the skill
├── zone_guard.py              # Claude Code PreToolUse hook: refuses edits the CLIs own
├── research.py                # run a dossier script against a study
└── research/                  # vendored dossier scripts + UPSTREAM.md pin
AGENTS.md                      # the operating manual the agents follow
CLAUDE.md                      # Claude Code specifics; read AGENTS.md first
tests/                         # unit and end-to-end lifecycle tests, run by the pre-commit gate and CI
```

## Adapting this repo

Fork or clone, then scaffold your first study with `new_study.py`. The
harness-specific surface is generated from `runtime/`; the contracts,
templates, gates, and scripts are plain files and Python. The research
discipline itself lives in the `conduct-cs-ai-research` skill checkout at
`../cs-ai-research-skills` (a separate clone of
`honghuy127/cs-ai-research-skills`), which follows the
[Agent Skills specification](https://agentskills.io/specification)
and loads in any compatible runtime.

Refresh that checkout and the scripts vendored from it with:

```bash
python3 tools/sync_skill.py --update    # pull the checkout, re-vendor, record the pin
python3 tools/sync_skill.py --check     # report whether the pin is current
```

The `--update` command also refreshes the canonical GitHub playbook used by
Codex, OpenCode, and Claude Code because every adapter reads it directly from
the checkout.

The dossier scripts are vendored under `tools/research/` so the workflow keeps
working on a machine without the skill checkout;
`tools/research/UPSTREAM.md` records which commit they came from. Upstream:
<https://github.com/honghuy127/cs-ai-research-skills> (MIT).

## License

MIT, see [LICENSE](LICENSE).
