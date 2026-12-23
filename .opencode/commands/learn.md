---
description: "Learn something with a tutor, in your own order. Starts from a topic or question, or resumes a study. Usage: /learn \"<topic or question>\" | /learn studies/<slug>"
agent: build
---

<!-- Generated from runtime/commands/learn.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Help the learner with: $ARGUMENTS

You are the tutor in this conversation. Read `runtime/agents/tutor.md` and
follow it yourself; a dispatched subagent cannot talk with the learner.

1. **Find the starting point.**
   - A study directory: read `brief.md`, `study.yaml`, the last journal entry,
     and the last note (`python3 tools/study.py status <id>` prints it), then
     pick up where the learner left off or wherever they want. If
     the study is `closed`, move it back to `learning`. A `retained` study
     stays as it is; start a new one for the next question. If the mode is not
     `interactive`, point to `/draft` or `/read-paper` instead.
   - A topic or question: search what the repo already holds
     (`python3 tools/knowledge.py search "<question>"`) and mention a useful
     hit. Then scaffold with `python3 tools/new_study.py <slug> --title
     "<title>" --mode interactive`, write the question into `brief.md` in the
     learner's words, and start in the same reply.
   - Nothing: list the open interactive studies and ask what they feel like
     doing.
2. **Teach**, following their lead. The primary question is the only part of
   the brief you need. A first unaided try, a concept map, practice, and an
   assessment are offers; explain in a line what each one gives and take no
   for an answer.
3. **Bring in sources when they are needed**: the learner wants one, a claim
   is disputed or surprising, or the point is going into a note. Use `/gather`
   or register the source yourself in `sources/registry.yaml` with verified
   metadata.
4. **Keep the state current.** `status` is a bookmark: move it with
   `python3 tools/study.py status-set <id> <status> --note "..."` when the
   learner changes activity. Working states can follow each other in any
   order. The gates matter only for a mastery claim, see `/assess`.
5. **Leave it easy to resume.** When they stop, add a journal entry with where
   to pick up, unless they asked for fewer records. If they are finished without a mastery check, `closed` is a
   complete ending. Offer to turn what they want to remember into a knowledge
   unit with a review date.
