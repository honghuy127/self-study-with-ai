---
description: "Check, unaided, whether you can do what you set out to do; an independent assessor judges your recorded answer. Usage: /assess studies/<slug>"
agent: build
---

<!-- Generated from runtime/commands/assess.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Run a mastery check for: $ARGUMENTS

The learner can ask for this at any time, including before any teaching.

1. Read `brief.md` and `study.yaml`. This works for `mode: interactive`
   studies.
2. Agree on the task first. `learning/mastery.md` needs a mastery task and
   what counts as demonstrated. The learner writes them, or the `assessor`
   subagent drafts them from the target capability. Show both with `python3
   tools/study.py assess <id> --show`, which leaves out the grading notes; do
   not open the file once it may hold an answer key, and let the assessor make
   the changes then. Change them until the learner says yes. Record that yes
   with `python3 tools/study.py approve <id> scope --recorded-by agent --note
   "<their words>"`, and again after any later change. If there is an answer
   key, say so.
3. Move the status to `assessing` and run `python3 tools/study.py assess <id>`.
   It opens an attempt record and prints the task and the criterion.
4. Let them answer here or directly in the attempt record. Copy an answer given
   here verbatim. Until it is complete, say nothing about whether it is right.
   If they ask for help, give it, write it under `Help used` right away, and
   treat the attempt as practice, whether or not they finish it. After help or
   a `needs-practice`, the next attempt needs a different task: repeating the
   same one shows recall, not the ability, and the tool refuses it. The same
   holds once they have read the grading notes, which the tool cannot see.
5. Fill in `Help used` in the record: `none`, or what help was given. Then
   dispatch the `assessor` subagent with the study directory and the attempt
   record. Do not describe the tutoring or what you expect.
6. Show the verdict, the judgment per capability with the quoted words, and
   the weakest capability. The learner can dispute it. `/review <study-dir>
   <attempt-record>` gets a second opinion, which informs and does not
   overrule: the verdict changes only if the `assessor` judges the same record
   again, given the disputed passage and the reviewers' points.
7. They choose what follows:
   - accept a pass: with their explicit yes to each, record the `evidence` gate
     and the `mastery` gate (`--recorded-by agent`, quoting them), then move to
     `retained`. A study that runs experiments also needs the `experiments`
     gate: their yes that the runs hold up. `evidence` means that the sources
     behind the material hold up; in a study without sources, tell them that it
     rests on general knowledge and put that in the note. Offer a learning note, a knowledge unit with a
     first review (`python3 tools/review.py schedule <unit-id> --in 7d`), and a
     date to try the task again, as `- Next due: YYYY-MM-DD` under Reviews in
     `learning/mastery.md`; `/review-due` brings it back;
   - practice the weak spot, or go back to learning;
   - stop here: `closed`, with no mastery claim.

Never record a gate they did not explicitly approve, and never turn a
`needs-practice` into a pass because the session went well.
