---
description: "Run the gathering stage for a study via the researcher agent. Usage: /gather studies/<slug>"
agent: build
---

<!-- Generated from runtime/commands/gather.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Gather sources for: $ARGUMENTS

1. Read `brief.md` and `study.yaml`. Do not go on while the purpose, questions,
   scope, budget, stop rule, or the section for the mode is still blank or template
   text. An interactive study needs only its primary question.
2. If the status is `proposed`, move it:
   `python3 tools/study.py status-set <study-id> gathering --note "..."`.
3. Load the `conduct-cs-ai-research` skill at
   `.opencode/skills/conduct-cs-ai-research/`.
4. Dispatch the `researcher` with the study directory and anything else the user
   asked for.
5. Report the sources found, their tiers, the limits of the search, and the gate
   verdict. Then:
   - delegated: ask the user to approve the sources before `/draft`;
   - paper-reading: check that exactly one entry has `role: target-paper`, and ask
     the user to approve the paper before `/read-paper`;
   - interactive: go back to the learner's question with what you found.
