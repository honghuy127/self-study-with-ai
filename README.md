# Structured Self-Study with AI Agents

[![check](https://github.com/honghuy127/self-study-with-ai/actions/workflows/check.yml/badge.svg)](https://github.com/honghuy127/self-study-with-ai/actions/workflows/check.yml)

Study technical topics with AI agents, and remember what you learned.

Learn with a tutor who follows your lead, hand a question over to agents, or
turn a paper into a talk. Whichever you choose:

- you can see where each claim came from, and a gap is marked as a gap instead
  of being filled with something plausible;
- you make the decisions, and agents stop to ask for them;
- what you learned comes back for review before you forget it.

Everything is a plain file that you can open, edit, and keep.

## Where to start

Open the repository in your agent and type one of these:

| You want to | Type | You get |
|---|---|---|
| Settle one small question | `/ask "Why does RoPE need a base?"` | A short note with checked sources |
| Learn something yourself | `/learn "Why does attention divide by sqrt(d_k)?"` | A tutor, starting right away |
| Hand a question over | `/new-study length-extrapolation --mode delegated` | A report and slides you can trace claim by claim |
| Understand one paper deeply | `/new-study attention-paper --mode paper-reading` | An analysis and a slide deck |
| Keep what you learned | `/review-due` | Today's review questions |

Codex has no slash commands for this repository. Ask it to follow the matching
file instead, for example "follow `runtime/commands/learn.md` for: why does
attention divide by sqrt(d_k)?"

Would you rather look at a finished study first? There are two in
[`examples/`](examples/).

## Setup

You need Python 3.10 or newer, git, and one agent:
[Claude Code](https://claude.com/claude-code),
[OpenCode](https://opencode.ai), or Codex.

```bash
git clone https://github.com/honghuy127/self-study-with-ai.git
cd self-study-with-ai
pip install -r requirements.txt

# The playbooks agents read when they gather, write, and review
git clone https://github.com/honghuy127/cs-ai-research-skills.git ../cs-ai-research-skills

python3 tools/check_all.py     # checks that everything is in place
```

If the check fails only because the playbooks are newer than the scripts copied
from them, run `python3 tools/sync_skill.py` and check again.

You can add these when you need them:

- `latexmk` or `tectonic`, to build reports and slides
- `poppler` (`pdftotext`, `pdftoppm`), to save the text of papers and to check
  slides as images

On Windows, type `python` or `py -3` instead of `python3`, and see
[CLAUDE.md](CLAUDE.md) if you use Claude Code.

## Learn something yourself

`/learn` is a conversation, and you lead it. Ask for an explanation, a worked
example, a hint, or the answer. Skip what you know, follow a side question,
change the goal, or bring your own problem. The tutor suggests next steps and
tells you plainly when something is wrong.

A first try without help, a concept map, and practice are there when you want
them. `/practice` shows a problem and keeps the solution hidden until you ask.

**Want to know whether you can do it alone?** Use `/assess` at any time:

1. You agree on the task and on what counts as passing.
2. You answer without help.
3. A separate assessor, who has not seen the tutoring, judges what you wrote.
4. You accept the verdict, dispute it, or practice more. To accept, you also
   confirm that the sources behind the material hold up.

If you had help or did not pass, the next check uses a different task, because
repeating the same one would only show that you remember it.

**Done?** A study ends as `retained` after a mastery check that you accepted, or
as `closed` without one. `closed` is a complete ending too, and you can pick a
closed study up again whenever you like. A `retained` one stays finished: start a
new study for your next question.

## Hand a question over

In a delegated study, agents do the work and you check it at each gate:

1. **Create it** with `/new-study <topic> --mode delegated`, then fill in
   `brief.md`: purpose, questions, scope, budget, and when to stop. Agents do
   not start from a blank brief. The study lives in `studies/<study-id>/`, where
   the id is the month plus your topic, such as `2026-12_length-extrapolation`.
2. **Sources.** `/gather <study-dir>` finds and verifies them. You approve the
   list.
3. **Notes.** `/draft <study-dir>` writes one note per source. You approve them.
   If the study runs experiments, those come next, with their own approval.
4. **Draft.** `/draft` again writes the report and the slides. You approve them.
   For a report only, create the study with `--deliverables report`.
5. **Review.** `/review <study-dir>` gets it checked. You sign off and move the
   study to `done`.

You approve a gate with one command, where the note says what you looked at. The
gates here are `sources`, `notes`, `experiments`, `draft`, and `review`:

```bash
python3 tools/study.py status <study-id>     # where it stands and what comes next
python3 tools/study.py approve <study-id> sources --note "Checked all six papers"

# At the end, after the review
python3 tools/study.py approve <study-id> review --note "Read both reviews"
python3 tools/study.py status-set <study-id> done --note "Finished"
```

A paper-reading study has the same rhythm. You name the exact paper and the
audience in `brief.md`, then `/read-paper <study-dir>` takes you from the paper
to an analysis to a deck, with an approval after each.

## The three modes at a glance

You choose the mode when you create a study; there is no default.

<!-- BEGIN GENERATED: modes -->
| Mode | What it does | Gates, in order |
|---|---|---|
| `interactive` | you learn with a tutor, in your own order; an unaided mastery check is available when you want one | `scope_approved`, `evidence_approved`, `experiments_approved`, `mastery_approved` |
| `delegated` | agents investigate and return a traceable report | `sources_approved`, `notes_approved`, `experiments_approved`, `draft_approved`, `review_signed_off` |
| `paper-reading` | agents analyze one approved paper into a comprehensive deck | `paper_approved`, `analysis_approved`, `deck_approved`, `review_signed_off` |
<!-- END GENERATED: modes -->

<!-- BEGIN GENERATED: pipelines -->
```text
interactive:   scoped <-> diagnosing <-> learning <-> practicing <-> assessing, in any order; assessing --> retained; closed at any time
delegated:     proposed --> gathering --> summarizing --> experimenting --> drafting --> review --> done
paper-reading: proposed --> gathering --> analyzing --> presenting --> review --> done
```
<!-- END GENERATED: pipelines -->

Agents stop at every gate. `tools/study.py` also refuses to enter a stage whose
gates are still open; [AGENTS.md](AGENTS.md) lists which gate guards which
stage. Moving back is allowed, for example from review to drafting.

### Settings you can change

A new study starts with sensible values. Set your own with `--intent`,
`--assurance`, `--methodology`, and `--deliverables`. Reports use the NeurIPS
layout unless you add `--report-style plain`.

<!-- BEGIN GENERATED: dimensions -->
| Dimension | Values | Controls |
|---|---|---|
| Intent | `understand`, `solve`, `build`, `compare`, `decide`, `refresh`, `survey` | Question and synthesis shape; enforced by lint_report.py where it promises a section |
| Assurance | `quick`, `grounded`, `audited` | Verification depth; `audited` adds a claims dossier and independent review |
| Methodology | `source-only`, `static-code`, `experimental`, `mixed` | What counts as evidence; only experimental and mixed enter `experimenting` |
| Deliverables | `learning-note`, `implementation`, `decision-brief`, `report`, `slides`, `none` | Outputs to scaffold |
<!-- END GENERATED: dimensions -->

- **Assurance** is how much checking you pay for. `quick`, the default for
  interactive studies, asks for verified source details. `grounded`, the default
  elsewhere, adds saved copies of the sources and notes that point to the exact
  page. `audited` adds a ledger of claims and evidence, and an independent
  review.
- **Methodology** decides whether there are experiments. Without them, the
  experiments gate is `n_a` and needs nothing from you.
- **Intent** shapes the answer. Once a study reaches `review`,
  `tools/lint_report.py` checks that the report and the deck each have the
  sections that the intent promises:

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

## Who does what

Each agent has one job and one place to write.

| Agent | Job | Writes |
|---|---|---|
| researcher | Finds sources, verifies them, and saves their text | `sources/`, evidence and claims in `.research/` |
| summarizer | Writes one note per source, with a page, section, or code line for every claim | `notes/`, note status in the registry |
| paper analyst | Maps one paper's claims to its evidence | `notes/_paper-analysis.md` |
| experimenter | Runs pinned, recorded experiments | `experiments/`, claims in `.research/` |
| writer | Turns approved material into a report or a deck | `report/`, `slides/`, `notes/_synthesis.md` |
| reviewer | Looks for what is wrong or overstated, when Claude or Codex cannot, and checks citations on the web | `reviews/` |
| tutor | Guides your main session while you learn, and drafts maps and practice items | `learning/` except the mastery record, `outputs/` |
| assessor | Judges your unaided answer without having seen the tutoring | `learning/mastery.md`, `learning/attempts/` |

The researcher can use the web, the reviewer can open pages to check citations,
and the experimenter has to ask first. The others stay offline, so a report can
rest only on what is in the study.

How strictly a write zone is enforced depends on your agent: OpenCode blocks
other paths, while Claude Code relies on instructions plus a hook for the most
important files. While teaching, the main session follows the tutor guide and
has no zone of its own.

## What a study looks like

```text
studies/<YYYY-MM_slug>/
├── brief.md                   # your question, scope, and limits
├── study.yaml                 # mode, settings, status, gates (changed only by tools/study.py)
├── events.jsonl               # log of every move and approval
├── sources/registry.yaml      # every source, with its details and type
├── sources/repos.yaml         # pinned local codebases, if any
├── sources/docs/              # saved text of papers and pages
├── notes/                     # one note per source, plus the synthesis or paper analysis
├── learning/                  # interactive: journal, first try, map, practice, mastery, attempts
├── outputs/                   # interactive: your learning note
├── experiments/               # experimental studies only
├── report/                    # main.tex and refs.bib
├── slides/                    # deck-plan.md, main.tex, and refs.bib
├── reviews/                   # one file per reviewer and round: r1-claude.md, r1-codex.md
└── .research/                 # audited studies: claims, evidence, and run records
```

A study contains only the parts it needs. PDFs are never committed: the
registry keeps the link, and `sources/docs/` keeps the text.

In an audited study, every claim also has a state of its own. It reaches a
report or a deck only once it is `VERIFIED` or rests on a source note.
`check_all.py` checks that the records it names exist and that files recorded by a
run are unchanged. That proves the links, not the science; the science is what
your review is for.

## Remember it

A finished study should leave behind a **knowledge unit**: one page that answers
one question, with its evidence, its limits, and the mistakes to watch for. See
[an example](examples/knowledge/attention-scale.md). Agents search these pages
before they look for new sources, so your next study starts further ahead.

```bash
python3 tools/knowledge.py search "attention scaling variance"
python3 tools/knowledge.py new attention.scale --question "Why 1/sqrt(d_k)?"
python3 tools/knowledge.py index      # refresh the index after a change
python3 tools/knowledge.py link       # find broken links and duplicate ids
```

`/review-due` asks the questions back to you. By hand it looks like this:

```bash
python3 tools/review.py due                                  # what is due today
python3 tools/review.py run attention.scale                  # the question, without the answer
python3 tools/review.py record attention.scale --result recalled

python3 tools/review.py schedule attention.scale --in 7d     # set a date yourself
python3 tools/review.py postpone attention.scale --in 3d     # when it is due but not today
```

Reviews move further apart as you remember: 1, 7, 30, 90, 180, then 365 days.
With a hint, or when you recall only part of it, the interval stays the same. If
you miss it, it starts again at one day. Mastery checks that are due for another
try show up in the same list.

## Ask Claude and Codex for a review

`/review` works on a report draft, a derivation, a practice answer, or a
learning note. Claude and Codex read the same files separately. Your agent then
checks their findings against the files, tells you which ones hold and who found
them, and leaves the changes to you.

- You need both the `claude` and `codex` CLIs, signed in. Each review uses your
  quota on both. If one is missing, you get the other report and are told so.
- The files you name, and others in this repository that a reviewer opens to
  check them, are sent to Anthropic and OpenAI.
- Reviewers can read this repository but not change it. They have no web access
  and start without your settings, skills, or plugins. Codex still uses your
  chosen model and effort, and reads your personal `~/.codex/AGENTS.md`.
- Reports are saved in the study's `reviews/`, or in `shared/inbox/reviews/` for
  files outside a study.

## Finish a study

When a delegated or paper-reading study is `done`, you can pack its working
files away:

```bash
python3 tools/cleanup_study.py studies/<study-id> --dry-run    # look first
python3 tools/cleanup_study.py studies/<study-id>
```

The brief, notes, report and slide sources, and registry stay. Saved source
text, experiments, claim records, and reviews move into
`archive/<study-id>.zip`. Nothing is removed until the archive has been read
back and checked, and `archive.yaml` tells you how to get it all back. Adding
`--no-archive --force` skips the archive and deletes for good.

Interactive studies are never packed, because your learning record stays yours
to read.

## Commands

In your agent:

| Command | What it does |
|---|---|
| `/ask "<question>"` | Answers one question from at most five verified sources, in `shared/inbox/` |
| `/learn "<topic>"` or `/learn <study-dir>` | Starts learning, or picks up where you left off |
| `/practice <study-dir> [item]` | Gives you a problem, or takes one you bring |
| `/assess <study-dir>` | Checks what you can do without help |
| `/review-due` | Runs today's reviews |
| `/new-study <topic> --mode <mode>` | Creates a study |
| `/gather <study-dir>` | Finds, verifies, and saves sources |
| `/draft <study-dir>` | Moves a delegated study to its next gate |
| `/read-paper <study-dir>` | Moves a paper-reading study to its next gate |
| `/review <study-dir> [file]` | Gets reviews from Claude and Codex |

In a terminal. Add `--help` to see the options:

| Command | What it does |
|---|---|
| `python3 tools/new_study.py <slug> --mode <mode> --title "..."` | Creates a study |
| `python3 tools/study.py status <id>` | Shows the state, the gates, and the next step |
| `python3 tools/study.py status-set <id> <status> --note "..."` | Moves a study to another stage |
| `python3 tools/study.py approve <id> <gate> --note "..."` | Records your approval |
| `python3 tools/study.py practice <id> [--item <name>]` | Lists items, or shows one without its solution |
| `python3 tools/study.py assess <id> [--show]` | Starts a mastery attempt; `--show` only prints the task |
| `python3 tools/study.py revisit <id> [--early]` | Shows the mastery task again when its review is due |
| `python3 tools/study.py reopen <id>` | Reports what a finished study needs before you reopen it |
| `python3 tools/knowledge.py new\|search\|show\|index\|link\|supersede` | Manages knowledge units |
| `python3 tools/review.py due\|run\|record\|schedule\|postpone\|log` | Runs and schedules reviews |
| `python3 tools/inbox.py new\|list\|promote\|distill` | Manages small questions; turns one into a study or a unit |
| `python3 tools/inbox.py queue add\|list\|start` | Keeps a reading list |
| `python3 tools/cross_review.py <id> [file] --focus "..."` | Runs both reviews; `--dry-run` shows the prompt without sending it |
| `python3 tools/gen_bib.py <study-dir>` | Writes `refs.bib` from the registry |
| `python3 tools/build.py report\|slides\|both <study-dir>` | Builds the PDFs |
| `python3 tools/lint_report.py <study-dir>` | Checks style, citations, and promised sections |

## Your files stay private

Git tracks the tools, templates, and examples. Your own material is ignored by
default: `studies/`, `archive/`, `shared/knowledge/`, `shared/inbox/`,
`shared/queue.yaml`, `shared/review-log.jsonl`, `shared/glossary.md`, and
`shared/library.bib`. That also means git does not back it up. Un-ignore a path
if you want to version it.

## Working on the repository itself

One command checks everything: studies, examples, knowledge units, generated
files, and the unit tests.

```bash
python3 tools/check_all.py                    # everything; CI runs this too
python3 tools/check_all.py --skip-finished    # faster: leaves out finished studies
```

A group with nothing to check says `NOT_ASSESSED`, not `PASS`. To run the faster
check and the linter before every commit, turn on the hook once per clone:

```bash
pip install -r requirements-dev.txt           # adds ruff
git config core.hooksPath tools/hooks
```

Where to change things:

| To change | Edit | Then run |
|---|---|---|
| An agent or a slash command | `runtime/` | `python3 tools/sync_runtimes.py` |
| The GitHub skill | `.agents/skills/` | `python3 tools/sync_runtimes.py` |
| Modes, states, gates, or intents | `tools/contracts.py` | `python3 tools/docsgen.py` |
| The research playbooks | the `../cs-ai-research-skills` checkout | `python3 tools/sync_skill.py --update` |

Leave the agents and commands in `.claude/` and `.opencode/`, and
`.claude/skills/`, alone: they are generated, and so are the marked tables in this
file and in AGENTS.md.
`check_all.py` fails when they are out of date.

```text
AGENTS.md            # the manual every agent follows
CLAUDE.md            # what is different in Claude Code
runtime/             # source of the agents and slash commands
.claude/, .opencode/ # mostly generated; also Claude's settings and the link to the playbooks
.agents/skills/      # the GitHub skill, shared by all three agents
examples/            # two finished studies and their knowledge units
shared/templates/    # briefs, notes, learning records, reports, slides
tools/               # the commands above; contracts.py holds the rules
tools/research/      # scripts for audited studies, copied from the skill checkout
tests/               # unit and end-to-end tests
```

The research playbooks live in
[cs-ai-research-skills](https://github.com/honghuy127/cs-ai-research-skills), a
separate MIT-licensed repository that follows the
[Agent Skills specification](https://agentskills.io/specification). Without it
you can still learn with the tutor and run the tools, but the research agents
miss their guidance.

## License

MIT, see [LICENSE](LICENSE).
