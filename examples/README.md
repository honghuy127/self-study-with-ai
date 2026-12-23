# Examples

Two finished studies and the knowledge units they left behind. Read them to see
what a study looks like at the end. They also give `tools/check_all.py`
something real to check on a fresh clone, by the same rules as your own studies.

| Folder | What it shows |
|---|---|
| `2026-08_scaled-dot-product-attention/` | The light path. Why are attention scores divided by the square root of the head dimension? One source, no experiments, `grounded` assurance. |
| `2026-08_attention-logit-variance/` | The thorough path. It measures what the first study derived: `audited` assurance, two recorded runs, a claims ledger, and an independent replication behind every reported claim. |
| `knowledge/` | The two knowledge units those studies led to. |

Both studies are signed off but not cleaned up, so you can see every file,
including `reviews/`.

Copy their shape, not their conclusions. Check the sources and the runs yourself
before you rely on a result.

## Try the knowledge tools here

Your own units go in `shared/knowledge/`. Point the tools at the examples with
`--dir`:

```bash
python3 tools/knowledge.py --dir examples/knowledge search "attention scaling"
python3 tools/knowledge.py --dir examples/knowledge link
```

The example units have no review date, because a date in the repository would
soon be overdue for everyone.

## Rerun the experiment

The runs are deterministic and need only the Python standard library. Each takes
about 105 seconds.

```bash
cd examples/2026-08_attention-logit-variance/experiments/logit-variance
python3 run.py --seed 20260901 --out /tmp/main.json --label "main measurement"
diff /tmp/main.json results/main.json      # no output means identical
```

The results were byte-identical on Windows and Linux, with CPython 3.12 and
3.14. A test does the same comparison. It is too slow for the normal gate, so run
it by hand, from the repository root, after you change the experiment:

```bash
SSWA_REPRODUCE=1 python3 -m unittest tests.test_dossier_example.AuditedExampleTests.test_experiment_is_deterministic_from_its_seed
```

## If you commit an audited study of your own

Two things can make its records fail on another machine, although they pass on
yours:

- **Paths.** A run records absolute paths, and Windows paths use backslashes.
  `tools/research.py` fixes both after each run. For older records, use
  `python3 tools/research.py <study-dir> relativize`.
- **Line endings.** The audit compares file hashes, and git can change line
  endings on checkout. `.gitattributes` already prevents that for the recorded
  files in `examples/` and `studies/`. Add a rule there if you keep yours
  somewhere else.

On Windows with WSL, running `python3 tools/check_all.py` inside WSL catches
both before you commit.

## What is left out, and why

- **The paper's text.** This repository does not redistribute papers, so
  `sources/docs/` in the first study holds a short note on how to extract the
  text yourself. The study's notes point to sections of the published paper.
- **External sources in the audited study.** It cites only its own runs. Nobody
  read a paper in full for it, so it does not claim that anyone did.
