---
description: "Get independent reviews from Claude and Codex on a study draft or on your own work. Usage: /review studies/<slug> [file ...] [what you want to know]"
agent: build
---

<!-- Generated from runtime/commands/review.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Review: $ARGUMENTS

Both Claude and Codex review the same files separately. You compare their
reports; the person who asked decides what changes.

1. **Settle what is reviewed.** A named file: that file. A delegated or
   paper-reading study with no file: its draft. An interactive study with no
   file: ask which piece of work, for example a practice answer, a derivation,
   code, a learning note, or a mastery attempt. An attempt is reviewed after the
   assessor's verdict, not before: a report would tell the learner what is
   missing while the answer is still being judged. Work that exists only in
   this conversation goes into a file first, in their own words.
2. **For the review stage of a draft**, refuse unless `gates.draft_approved`
   (delegated) or `gates.deck_approved` (paper-reading) is true, and move the
   status to `review`. Run `python3 tools/lint_report.py <study-dir>` and, if
   there is a dossier, `python3 tools/research.py <study-dir>
   audit_research.py`. Reviewing a file on request needs no gate and changes
   no status.
3. **Check that it may be sent.** The named files, and others in the repository
   that a reviewer opens to check them, go to both Anthropic and OpenAI. If the
   brief, a source's terms, or anything the person said limits that, ask first.
4. **Run both**: `python3 tools/cross_review.py <study-dir> [file ...] --focus
   "<their question>"`. It can take longer than a foreground command may run, so
   run it in the background where you can. If one reviewer is missing or fails,
   say which one and why, and never present one report as two. The `reviewer`
   subagent can fill the gap: give it the prompt that `--dry-run` prints, so that
   it works under the same limits, and say in your report that it was the
   subagent.
5. **Compare the reports** in `reviews/` against the files:
   - found by both: confirm it in the file, then report it;
   - found by one: check it yourself, and say whether it holds;
   - in conflict: say which is right and show why, or leave it open and name
     what would settle it.
   Drop findings that do not hold and say that you dropped them.
   Neither reviewer can browse or see a rendered page. For the review stage of
   a draft, have the `reviewer` subagent check the citations against their
   canonical pages, and inspect the rendered slides of a deck yourself. Pass on
   what a reviewer says it could not check.
6. **Report** the outcome first, then the findings that stand, most serious
   first, each with its location, who found it, and the next step. For a
   learner's own work, point at the step that fails and let them try the fix
   before you show it, unless they ask for it.
7. **Leave the decision with them.** Do not edit the reviewed work during the
   review. For a study draft, the writer applies what they accept; then they
   sign off (`python3 tools/study.py approve <study-id> review --note "..."`)
   and the study can move to `done`.
