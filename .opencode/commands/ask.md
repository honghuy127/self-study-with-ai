---
description: "Answer one small question with verified sources into shared/inbox/, without scaffolding a study. Usage: /ask \"<question>\""
agent: build
---

<!-- Generated from runtime/commands/ask.md by tools/sync_runtimes.py. Edit the source, not this file. -->
Answer this question, with sources: $ARGUMENTS

This is for a question too small for a study. The answer is a short note in which
every claim can still be traced to something you checked.

1. Run `python3 tools/knowledge.py search "<question>"`. If a unit already answers
   the question, show it, and go on only if they want more.
2. Create the note: `python3 tools/inbox.py new "<question>"`.
3. Use as few sources as settle the question, five at most. Before you cite one,
   check it on a canonical page, DOI, or repository: exact title, authors, year,
   and venue, or remote URL and commit. Never cite from memory. Prefer primary
   sources; a third-party summary supports only a hedged claim, and the note must
   say so.
4. Fill in the note, set `status: answered`, and list the source keys or URLs in
   `sources`:
   - **Answer**: two to five sentences, each backed by a line under Evidence.
   - **Evidence**: one line per source with an exact page, section, or
     `file:line`.
   - **Not verified**: what you could not check, where sources disagree, and what
     would settle it. There is nearly always something. If one authoritative source
     closed the question, say that instead of leaving it empty.
5. Give the answer, then suggest what fits:
   - nothing more, if it stands on its own;
   - worth remembering: `python3 tools/inbox.py distill <note> --id <unit-id>`, then
     `python3 tools/review.py schedule <unit-id> --in 7d`;
   - a real investigation: `python3 tools/inbox.py promote <note> --mode delegated`.
     Say plainly that this answer is not the study's answer;
   - they want to understand it, not only know it: `/learn`.

If five sources are not enough, promote the question. Do not let the note grow into
a study.
