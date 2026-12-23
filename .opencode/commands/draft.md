---
description: "Advance a delegated study one gated step: summarize unnoted sources, run experiments on experimental methodologies, then draft the report. Idempotent; stops at each human gate. Usage: /draft studies/<slug>"
agent: build
---

<!-- Generated from runtime/commands/draft.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Move this delegated study to its next gate: $ARGUMENTS

Each run looks at where the study is, does the next step, and stops at the next
human gate. Run it again to continue. For an interactive study use `/learn`
instead, and for paper-reading use `/read-paper`.

1. **Check.** Read `brief.md`, `study.yaml`, and `sources/registry.yaml`. Refuse
   if `gates.sources_approved` is not `true`. Load the `conduct-cs-ai-research`
   skill.
2. **Notes**, if `gates.notes_approved` is not `true`:
   - If the status is `gathering`, move it to `summarizing`.
   - Dispatch one `summarizer` per source that is not yet `noted` or `rejected`,
     in parallel. Each gets one source only.
   - Stop. Ask the user to read `notes/` and approve them:
     `python3 tools/study.py approve <study-id> notes --note "..."`.
3. **Experiments**, only if the methodology is `experimental` or `mixed` and
   `gates.experiments_approved` is not `true`:
   - Move the status to `experimenting` and dispatch the `experimenter`.
   - Stop. Ask the user to check `experiments/` and approve that gate.

   On `source-only` and `static-code` the gate is `n_a`: skip this step.
4. **Draft:**
   - Move the status to `drafting`. The tool refuses while a gate is missing.
   - Dispatch the `writer`. It writes `notes/_synthesis.md`, then each declared
     deliverable: `report/main.tex` with `refs.bib`, and the deck in `slides/`.
   - Have `python3 tools/build.py report|slides|both <study-dir>` and
     `python3 tools/lint_report.py <study-dir>` run, by the user if you may not,
     and show both outputs.
   - Stop. Summarize the draft and any `[RESULT PENDING]` markers. Ask the user to
     approve it before `/review`:
     `python3 tools/study.py approve <study-id> draft --note "..."`.

Move the status with
`python3 tools/study.py status-set <study-id> <status> --note "..."`.
