---
description: "Advance a paper-reading study one gated step from target-paper acquisition through analysis and presentation. Usage: /read-paper studies/<slug>"
agent: build
---

<!-- Generated from runtime/commands/read-paper.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Move this paper-reading study to its next gate: $ARGUMENTS

Each run looks at where the study is, does the next step, and stops at the next
human gate. Run it again to continue.

1. **Check.** Read `brief.md` and `study.yaml`. Refuse if the brief is blank, the
   mode is not `paper-reading`, the methodology is `experimental` or `mixed`, or
   `slides` is not a deliverable. Load the `conduct-cs-ai-research` skill with its
   research-contract, paper-writing, presentation-slides, figures-and-diagrams,
   analysis-and-statistics, and quality-gates playbooks.
2. **Paper**, if `gates.paper_approved` is not true:
   - Move `proposed` to `gathering` and dispatch the `researcher`. It verifies the
     paper's details, saves its full text, registers it as the only
     `role: target-paper` that is not rejected, and marks other sources
     `role: context`.
   - Stop with the gate verdict. The human approves with
     `python3 tools/study.py approve <study-id> paper --note "..."`.
3. **Analysis**, if `gates.analysis_approved` is not true:
   - Move `gathering` to `analyzing`. Dispatch one `summarizer` per source that is
     not yet `noted` or `rejected`, then the `paper-analyst`, which fills in
     `notes/_paper-analysis.md`.
   - Stop with the gate verdict. The human approves with
     `python3 tools/study.py approve <study-id> analysis --note "..."`.
4. **Deck**, if `gates.deck_approved` is not true:
   - Move `analyzing` to `presenting` and dispatch the `writer` on its
     paper-reading route. It fills in `slides/deck-plan.md`, writes
     `slides/main.tex`, generates the bibliography, builds and lints the deck,
     renders it to images, and looks at every slide.
   - Stop with the talk gate verdict. The human looks at the rendered deck and
     approves with `python3 tools/study.py approve <study-id> deck --note "..."`.
5. **Review.** Once the deck is approved, point the human to
   `/review <study-dir>`. Do not sign off or move the study to `done` yourself.

Move the status with
`python3 tools/study.py status-set <study-id> <status> --note "..."`.
