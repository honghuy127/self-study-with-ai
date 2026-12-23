---
description: "Try a practice item, or bring your own problem, with hints and solution hidden until you ask. Usage: /practice studies/<slug> [item-name]"
agent: build
---

<!-- Generated from runtime/commands/practice.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Practice for: $ARGUMENTS

1. Read `study.yaml`. This works for `mode: interactive` studies.
2. **Pick a problem.** `python3 tools/study.py practice <study-id>` lists the items.
   The learner can choose one, describe the kind they want, or bring their own. New
   items follow `shared/templates/practice-item.md`; have the `tutor` subagent
   write them, so that the solution stays out of this conversation.
3. **Show it** with
   `python3 tools/study.py practice <study-id> --item <name>`, which prints the
   problem and withholds the rest. Leave the item file closed until the learner has
   tried or asks for help.
4. **Help as asked**, at the level they ask for: the question in other words, a
   pointer to what they need, an intermediate step, or the whole solution. Offer
   none of it while they are thinking.
5. **Go through the answer.** Open the solution and say what holds, what does not,
   and why. A different route that works is right. For more eyes on it, save the
   answer and run `/review`.
6. **Record it** under the item's `## Attempt record`: the date, the most help they
   used, what they produced in their own words, and the verdict (solved unaided,
   solved with hints, or not solved). Never edit an earlier block.
7. **Let them choose what is next:** another item, back to learning, an assessment,
   or enough for today.
