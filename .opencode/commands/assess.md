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
   subagent drafts them from the target capability. Show the learner both, and
   change them until they say yes. Record that yes with `python3
   tools/study.py approve <id> scope --recorded-by agent --note "<their
   words>"`, and again after any later change to them. If the assessor also
   wrote grading notes, say that there is an answer key and do not show it.
3. Move the status to `assessing` and run `python3 tools/study.py assess <id>`.
   It opens an attempt record and prints the task and the criterion.
4. Let them answer here or directly in the attempt record. Copy an answer given
   here verbatim. Until it is complete, say nothing about whether it is right.
   If they ask for help, give it and treat the attempt as practice. Before a
   fresh attempt, change the task: repeating one they were just helped with
   shows recall, not the ability.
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
     `retained`. `evidence` means that the sources behind the material hold up;
     in a study without sources, tell them that it rests on general knowledge
     and put that in the note. Offer a learning note, a knowledge unit, and a
     first review (`python3 tools/review.py schedule <unit-id> --in 7d`);
   - practice the weak spot, or go back to learning;
   - stop here: `closed`, with no mastery claim.

Never record a gate they did not explicitly approve, and never turn a
`needs-practice` into a pass because the session went well.
