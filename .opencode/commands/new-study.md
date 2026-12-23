---
description: "Scaffold a new study directory from a topic. Usage: /new-study <topic-slug> [title] --mode interactive|delegated|paper-reading"
agent: build
---

<!-- Generated from runtime/commands/new-study.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Create a new study for: $ARGUMENTS

1. Take a slug (lowercase, with hyphens), an optional title, and the `--mode` from
   the arguments. Without a title, make one from the slug. Without a mode, ask;
   never guess:
   - `interactive`: they learn it themselves, with a tutor;
   - `delegated`: agents investigate and return a report;
   - `paper-reading`: agents analyze one exact paper and return a presentation.
2. Run `python3 tools/new_study.py <slug> --title "<title>" --mode <mode>`. Add
   `--intent`, `--assurance`, `--methodology`, `--deliverables`, or
   `--report-style` (`neurips` or `plain`) only when the user asked for one.
3. Then, depending on the mode:
   - `interactive`: write their question into `brief.md` in their words. Nothing
     else is needed; `/learn <study-dir>` starts whenever they like.
   - `delegated` or `paper-reading`: tell them which fields of `brief.md` to fill
     in before work starts: purpose, questions, scope, budget, stop rule, and the
     section for their mode. Leave the filling to them; the brief is theirs.

Stop here. Do not start gathering.
