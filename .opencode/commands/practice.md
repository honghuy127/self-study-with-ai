---
description: "Try a practice item, or bring your own problem, with hints and solution hidden until you ask. Usage: /practice studies/<slug> [item-name]"
agent: build
---

<!-- Generated from runtime/commands/practice.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Practice for: $ARGUMENTS

1. Read `study.yaml`. This works for `mode: interactive` studies.
2. Settle on a problem. `python3 tools/study.py practice <id>` lists the
   existing items. The learner may pick one, describe the kind they want, or
   bring their own problem; new items follow
   `shared/templates/practice-item.md`. Have the `tutor` subagent write them,
   so that the solution stays out of this conversation.
3. Show an item with `python3 tools/study.py practice <id> --item <name>`,
   which prints the problem and withholds the rest. Leave the item file closed
   until the learner has tried or asks for help.
4. Give whatever help they ask for, at the level they ask for: a restated
   question, a pointer to the prerequisite, an intermediate step, or the whole
   solution. Do not volunteer any of it while they are thinking.
5. When they answer, open the solution and say what holds, what does not, and
   why. A different route that works is right. If they want more eyes on it,
   record the answer and run `/review`.
6. Append to the item's `## Attempt record`: date, highest help level used,
   what they produced in their own words, and the verdict (solved unaided,
   solved with hints, not solved). Never edit an earlier block.
7. Say what the attempt shows and let them choose: another item, back to
   learning, an assessment, or enough for today.
