# Daily papers

The selection of new arXiv papers, once a day. It extends [PAPERS.md](PAPERS.md); read that first. Whoever runs it
approves the selection, so every check below is a publishing gate, not a suggestion. If a gate fails and cannot be
fixed, publish nothing (or only the parts that pass) and say so in the final report.

The daily news update (`content/DAILY-UPDATE.md` in the `news` repository) is separate: it covers news articles and AI
claims, and never selects papers. It may link a paper once it is published here.

## 0. Start clean

```sh
python3 build.py
python3 -m unittest discover -s tests
```

`build.py` builds every research page inside the site's frame and checks the links between them. If either fails before you change
anything, stop and report: the repository is already inconsistent and someone must look at it.

Let `TODAY` be today's date (UTC). If `content/papers/` already has papers with `approved_on` equal to `TODAY`, the
update has already run; stop.

## 1. Papers: fetch

```sh
python3 scripts/arxiv_papers.py fetch            # the latest announcement, with abstracts
python3 scripts/arxiv_papers.py fetch --recent   # the last five announcements, titles only
```

`fetch` reads arXiv's quant-ph listing (new submissions and cross-lists, not
replacements), drops every paper already in `content/papers/`, writes the rest
to `content/arxiv-inbox.json` and prints one line per paper. It never
overwrites the inbox with an empty result. Read an abstract from the inbox
with `jq '.papers[] | select(.id=="<id>")' content/arxiv-inbox.json`.

- New listings appear Monday to Friday at about 00:00–01:00 UTC (20:00 US
  Eastern the evening before); there are none on Saturday or Sunday, and
  holidays pause them. When today's listing is not up, or is already covered, use
  `--recent` and choose from the uncovered papers of earlier days.
- The export API (`fetch --api`) has refused requests with HTTP 403 since
  2 December 2026; do not write a scraper of your own around it.

## 2. Papers: choose two per area

Shortlist two papers for each of `foundations`, `computing` and
`information` (six in total). Prefer substantive theorems or experiments
with a clear question and result over incremental or purely numerical work.
Skip any ID already in `content/papers/`. If an area has no paper worth covering,
cover fewer rather than padding.

## 3. Papers: write the entries

Read each paper's full text, not just the abstract:

```sh
python3 scripts/arxiv_papers.py text <id> <id> ...
```

This saves each text to `.cache/arxiv/<id>.txt` (from the arXiv HTML, or
the PDF when the HTML is missing or truncated) and prints the version,
the submission date, any AI-use statement and the acknowledgements. Read
the acknowledgements yourself as well: AI use is sometimes credited in unusual
wording. Some papers keep their supplementary derivations only in the PDF;
fetch it when the text refers to them. Write the entry in the existing
schema, at the depth of the most recent approved entries (compare two of them
before writing):

- `problem`, `result`, `significance`, `limitations`, `kind`, `version`,
  `submitted`, `verified_on: TODAY`, `summary_basis`, `topic`.
- `description`: paragraphs on the setting, the precise question, the main
  theorem or measurement, and what remains open.
- `methods`: two techniques, each with `explanation`, `math` (paragraphs that
  derive the idea: definitions, the key identity or inequality, why it works)
  and `transfer`. Mark derivations that are not in the paper as editorial.
  Set `methods_source_section` and `methods_basis`.
- Voice: plain, direct prose with no filler, and no bare lists of facts. Say
  what problem forced each idea.

Check claims numerically wherever you can (a short Python script): rederive
special cases from the paper's general theorem and check that the stated
limits and constants agree. Published formulas do contain errors (2610.32923
had a sign error in a special case). If the paper is wrong, say so in the
entry; do not copy the error.

### TeX rules (these broke previous entries)

- Write entries from Python with raw strings. In a plain string, `\t`, `\f`,
  `\n`, `\b` turn `\times`, `\frac`, `\nu`, `\beta` into control characters
  without any error. A prime (`M'`) ends a `r'...'` string, so use
  triple-quoted raw strings or `^\prime`.
- After writing, scan each new file in `content/papers/` for `[\x00-\x1f]` inside strings. There
  must be none.
- `\boldsymbol` is not loaded; use `\mathbf`. The site's `\braket` takes two
  arguments; write expectation values as `\langle X\rangle`.
- All maths is TeX, in every field: `\(n=4\)`, `\(1/2\)`, `\(10^{-14}\)`, never `n = 4`, `1e-14` or `σ²`. This holds for the
  title and for the numerical checks in `summary_basis` too. Feeds, search and browser tabs get the text form on their own.
- Long inline math (`\(...\)`) overflows on phones, since only display math
  (`\[...\]`) scrolls in its own box. Put any long formula in display math,
  with its punctuation inside.

## 4. Papers: approve and build

Add each entry as `content/papers/<id>.json` with status `candidate`, update
`reviewed_on` in `content/papers/_collection.json`, then:

```sh
python3 scripts/arxiv_papers.py approve <id> <id> ... --date TODAY
python3 build.py
```

For the research map, fetch what the new papers cite between those two commands:
`python3 scripts/citations.py`. A paper too new for Semantic Scholar has no list yet; add `--retry` to ask again
about earlier ones. If the service refuses, build without it and say so in the report: the map then shows the paper
without a lineage.

Validation rejects the TeX traps listed above (control characters,
`\boldsymbol`, `\lambdabar`) and maths outside TeX.
If headless Chrome or Chromium is available, render each new paper page:

```sh
cd ../quantumresearchcenter                     # the site's checkout, with this repository linked in as research/
python3 scripts/components.py link research        # once
node scripts/render_check.mjs research/papers/<id>/index.html ...
```

It reports MathJax errors, script errors and phone-width overflow as text.
Fix every problem and rebuild. If no browser is available, check the TeX by
eye against the rules above, and note in the report that the pages were not
rendered.

Give each paper its places on the quantum map in `places.json` (`papers/<id>/index.html`).

## 5. Gate and publish

```sh
python3 build.py
python3 -m unittest discover -s tests
git status
```

All must pass. `git status` must show changes only under `content/` and in `places.json`, because the pages are build
output and git ignores them; an unexpected file means something went wrong. Then commit with the message
`papers: daily selection TODAY` and push to `main` of this repository. The push publishes the papers once its tests
pass. The news can link them after that deploy.

When the selection is run by hand in someone's working copy, commit only the files it changed, leave any other
uncommitted work alone, and leave the push to the editor. To catch up on missed days, run one batch per day and
approve each with `--date` set to that day; `verified_on` and `summary_basis` keep the date the paper was actually read.

## 6. Report

End with a short report: the papers approved (ID, title, area), any paper whose AI statement credits an AI system with
the main idea or proof (a candidate for the news's AI claims), any gate that failed or step that was skipped, and any error
found in a paper.
