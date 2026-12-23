# CLAUDE.md

Start with the rules in [AGENTS.md](AGENTS.md) and its section for the mode you
are working in. This file covers only what is different in Claude Code.

## Dispatching agents

- Use the Agent tool with a name from `.claude/agents/`: `researcher`,
  `summarizer`, `paper-analyst`, `experimenter`, `writer`, `reviewer`, `tutor`,
  or `assessor`.
- Subagents cannot use `AskUserQuestion`, so tutoring and collecting an
  assessment answer happen in the main session.
- The slash commands are `/ask`, `/learn`, `/practice`, `/assess`,
  `/review-due`, `/new-study`, `/gather`, `/draft`, `/read-paper`, and
  `/review`.

## Where you may write

OpenCode blocks an agent from writing outside its zone. Claude Code does not, so
read the write zone in your own definition and stay inside it.

One hook, `tools/zone_guard.py`, set up in
[`.claude/settings.json`](.claude/settings.json), refuses edits to:

- `study.yaml` in a study: use `python3 tools/study.py`. Gate decisions belong
  to the human; AGENTS.md rule 3 says when you may record one for them.
- `events.jsonl`: `tools/study.py` writes it.
- `archive.yaml` in a study: `tools/cleanup_study.py` writes it.
- any `.pdf`: keep the link in the registry and the text in `sources/docs/`.

The hook sees only file edits, not shell commands. The same rules apply there.

If `python3` is not on your PATH, which is common on Windows, change the hook
command in `.claude/settings.json` to `python tools/zone_guard.py` or
`py -3 tools/zone_guard.py`. The other commands work the same way.

## Generated files

Do not edit `.claude/agents/`, `.claude/commands/`, or `.claude/skills/`. Edit
[`runtime/`](runtime/) or [`.agents/skills/`](.agents/skills/), then run
`python3 tools/sync_runtimes.py`.

## Research playbooks

The playbooks that the agents cite are in
`.opencode/skills/conduct-cs-ai-research/`, a link to the sibling checkout
`../cs-ai-research-skills`. Claude Code uses the same path. The `/github` skill
reads its playbook from there too. Update everything with
`python3 tools/sync_skill.py --update`.
