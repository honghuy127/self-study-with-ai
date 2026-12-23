---
description: "Run today's retrieval practice across every knowledge unit and interactive mastery record. Usage: /review-due [--on YYYY-MM-DD]"
agent: build
---

<!-- Generated from runtime/commands/review-due.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Run the review queue: $ARGUMENTS

Retrieval is the part of studying that survives the study.

1. Run `python3 tools/review.py due`, passing through any `--on` argument.
2. If nothing is due, say so and stop. Otherwise let the learner choose how
   many to do and in which order. To put one off, use `python3
   tools/review.py postpone <id> --in 3d`, which keeps its interval; a skipped
   day is not a missed item.
3. For each unit they take on:
   a. Run `python3 tools/review.py run <id>`. It prints the question and
      withholds every answering section. Show exactly that to the learner.
   b. Do not open the unit file first. Ask the question and stay quiet while
      they think. Give a hint if they ask for one, and record it with
      `--help-level hint`, which keeps the interval where it is.
   c. Once they have answered, compare it with the unit and agree on the
      result. Then record it: `python3 tools/review.py record <id> --result
      recalled|partial|missed --note "<what was missing, in their words>"`.
      Grade honestly. A generous `recalled` schedules the next review too far
      out and quietly loses the item.
   d. On `partial` or `missed`, show the unit's answering sections
      immediately, while the gap is still open, and say what the learner
      actually got wrong rather than reassuring them.
4. For each due interactive mastery review, run
   `python3 tools/study.py revisit <study-id>`, with `--early` if they want it
   before its date or you passed `--on`. It prints the original task; show it, let them answer without help, then append the result and the next
   date to the Reviews section of `learning/mastery.md`. Never rewrite the
   original mastery record. To put a review off, append a new `- Next due:
   YYYY-MM-DD` line there; to end the reviews, append `- Next due: none`. The
   last line counts.
5. Finish with `python3 tools/knowledge.py index` so the index reflects the
   new schedule, and report what moved out, what came back, and what is now
   due next.
