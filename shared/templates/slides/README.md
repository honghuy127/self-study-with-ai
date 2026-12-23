# How to design the slides

Follow these rules when you fill in `main.tex`. The template here is a bare
starting point; the finished deck should look like what is described below.

## Format

- Use LaTeX Beamer in 16:9: `\documentclass[aspectratio=169,10pt]{beamer}`.
- Use the metropolis theme, which comes with TeX Live:
  `\usetheme[progressbar=frametitle,block=fill]{metropolis}`.
- Give each paper or major part its own `\section`. Metropolis adds a divider
  slide for each, so the PDF has more pages than you wrote frames.
- Build with `python3 tools/build.py slides <study-dir>`. The PDF lands in
  `slides/build/`; never edit it by hand.
- Generate `slides/refs.bib` with `python3 tools/gen_bib.py <study-dir>`, and cite
  with natbib numbers.
- PowerPoint needs a template that the human has accepted, and there is none yet.
  If they ask for PowerPoint, ask whether they have one. Otherwise, say so and
  build the Beamer version.

## Layout

- One idea per frame, with at most five top-level bullets.
- Spread a paper's problem, method, results, and limitations over several frames.
- One table per results frame, in `\small` or `\footnotesize` with booktabs. Turn
  a wide comparison around (dimensions as rows, papers as columns) instead of
  shrinking it.
- Use `alertblock` and `exampleblock` rarely, for example to point out an
  inconsistency in a paper.
- **Show what the slide is about.** If a frame depends on an equation or an
  algorithm step, put it on the frame with the paper's own symbols and number (for
  example `\tag{4}`). Copy it from the saved text and the approved notes, never
  from memory. For a figure or table that you do not reproduce, naming its place in
  the paper is enough.
- Keep other source locators off the slides. They belong in `slides/deck-plan.md`.

## Text

- Frame titles in title case: capitalize every word except small ones (a, an, and,
  as, at, by, for, in, of, on, or, the, to, under, via, vs, with). Leave acronyms
  and names (TBOP, XSTest, LLaVA) as they are.
- Call a paper by its short name, not its position: `TBOP: Key Results`, not
  `Paper 2: Key Results`. An overview frame gives the full title and authors, with
  affiliations checked against the saved text.
- American English, short sentences, no em-dashes. Tie citations with `~`. One
  space around `&` in tables, no padding around `\\`.
- Copy every number exactly from the approved notes. Leave out a number that you
  cannot verify, or mark it.

## Check before you ask for approval

1. `python3 tools/gen_bib.py <study-dir>`
2. `python3 tools/build.py slides <study-dir>`
3. `python3 tools/lint_report.py <study-dir>`, which must find nothing.
4. `pdftoppm -png -r 70 slides/build/main.pdf <dir>/s`, then look at every page for
   overflow, clipping, contrast, and matching numbers. Search the log for
   `Overfull \hbox` and `Overfull \vbox`, and keep one only if it looks fine on
   the page.
5. The human approves the draft gate (delegated) or the deck gate
   (paper-reading). The review comes after that.

## Why these rules

An earlier deck in a denser theme was rejected as too crowded, and a PowerPoint
version because its template looked poor. The version that was accepted used
metropolis, with one idea per frame, no locator footers, and short paper names in
the titles.
