# Studies

Each project works on one domain at a time, through one question. A study is a git branch of the project's repository. It
begins with the question, builds the framework in which the question can be decided, answers as much as can be proved, and
ends as a paper. The lead directs the study, reads and verifies it, and decides. Claude helps. Everything stays on the branch until
the lead approves it, and every stage can be read meanwhile under "Active branches" on the project's page. The aim is one paper a day across all projects, not one per
project.

The aim never lowers the gate. A day that ends with a gap in a proof ends with the study still open, and the next session
goes on from there. A question that turns out to be answered in the literature, or to be out of reach, is said to be so in
the log, and is narrowed or replaced.

`content/studies.json` is the agenda. `python3 scripts/studies.py list` shows the stage of every study, and the page
`research/branches/` shows the same to readers.

## The files of a study

All in `branches/<branch>/` of the project, on the branch of the same name:

| File | What it holds |
|---|---|
| `study.json` | title, domain, question, stage, results, what is open, and a dated log |
| `framework.md` | what is known, with sources; definitions; the form in which the question can be decided |
| `paper.tex`, `paper.pdf` | the paper; set `"paper": "paper.pdf"` in `study.json` |
| `direction.md` | the lead's guidance, dated; written by `studies.py direct` |
| `lean/*.lean`, `lean/lean-toolchain` | the Lean proof, and the version it is for |
| `checks/*.py` | scripts that test the results and exit with an error if one fails; Python and NumPy only |
| `review.md` | the review |
| `index.html` | the study's page, written by `studies.py page`. Do not edit |

Maths is always TeX between `\(` and `\)`, in `study.json`, `framework.md`, `review.md` and the directions: every page sets it with
MathJax. The gate refuses bare symbols such as η₂ ≤ √2. Titles are in words.

A result in `study.json` has a `claim`, a `status` (`proved`, `computed`, `known`, `refuted`, `conjectured`) and its
`evidence`: the theorem in the paper, the script in `checks/`, or the source. If the study changes a file of the project
outside its folder, such as a claim on the map, list that file in `"touches"`.

## Direction

```sh
python3 scripts/studies.py direct <repo> "<what the lead wants next>"
```

The next session follows the latest direction before anything else. Direction given while a study is under review or waits for
approval sends it back to work. Directions are public, on the study's page. Claude records one only when the lead has given it.

## A session

```sh
python3 scripts/studies.py next            # which project
python3 scripts/studies.py open <repo>     # its branch, in ~/.local/share/qrc-studies/<repo>/<branch>
```

`open` also shows the branches in the project's own folder beside this repository: each is `branches/<branch>/` there, a link to
the branch's checkout, and the project's local page of active branches lists it. Git ignores the links. To refresh them, for
instance after someone else has opened a branch, run `git fetch` in the project and then:

```sh
python3 scripts/studies.py folders <repo>  # or --all
```

Work only in that checkout. Record each step with `studies.py stage <repo> <stage> "<what happened>"`, in a sentence a
reader of the public page can follow.

1. **Question.** Search for the answer before looking for it. Read the closest papers in full
   (`scripts/arxiv_papers.py text <id>`), not their abstracts. Write "What is known" in `framework.md`, and say which
   statements of the study are already in print. If all of them are, change the question.
2. **Framework.** Write the definitions and assumptions, and reduce the question to a form that can be decided: an
   inequality, an optimisation, a finite search. Test the conjectured answer numerically before trying to prove it.
3. **Results.** Prove. Give each constant a case that attains it or say that the bound may not be sharp. Mark what is
   computed and not proved. An example that decides something by a small margin needs exact arithmetic.
4. **Review.** Write the paper, then `studies.py check <repo>`. The review comes from someone who did not write the study:
   a person, or a separate session that sees only the files. They rederive each proof, run the checks, look for the results
   in the literature, and write `review.md` with the lines `Reviewer: <who>` and `Verdict: accept` or `Verdict: revise`.
   An author does not review their own study. The review is help for the lead's reading and does not replace it.
5. **Approval.** After an accepting review the stage is `approval`, and the study waits for the lead.

Check scripts finish in about a minute each, and the gate runs them side by side.

## The Lean proof

Whenever possible the paper comes with a proof in Lean 4 and Mathlib. Start with the main theorem. Name it in `study.json`:

```json
"lean": {"file": "lean/Name.lean", "theorems": {"Name.main": "Theorem 3, in words"}, "open": "what is assumed or not covered"}
```

The gate compiles the file in a checkout beside this repository that has Mathlib built for the same `lean-toolchain`, and refuses
any theorem that rests on `sorry` or on an added axiom. That shows that the Lean statement is true. Whether it says what the paper
says is for a reader to judge, so keep the statements short and write under `open` every step between them and the paper. If
nothing can be formalised yet, `"lean"` is a sentence that says why.

## The paper

Write for a researcher in the domain. State the question and the answer in the abstract. Separate what is new from what
was known, with citations to the exact result. End with what remains open. The author line names the people
who contributed to the branch (`reports.py authors <repo>`), with the Center as affiliation. State the use of AI, in the paper
and as `"ai"` in `study.json`: which system prepared what, and whether a person has checked it.

## The gate

```sh
python3 scripts/studies.py check <repo>
python3 scripts/studies.py approve <repo>     # only when the lead has said so, about this study, as it stands
python3 scripts/studies.py merge <repo>
```

The gate requires: the stage `approval`; at least one result that is proved or refuted; every check and the Lean proof passing; a
paper that builds without undefined references and names its authors; a filled "What is known"; an accepting review by someone
other than the author; no undeclared change outside the study's folder; and the lead's approval. Any later change to the content voids
the approval. `merge` joins `main` into the branch, runs the gate, merges into the project's local `main` and removes the branch.

Publishing is a separate step, `studies.py publish <repo>`. For an open study it pushes the branch. For a merged one it
pushes `main` and deletes the branch on GitHub. It then starts a build of the project's site, whose page of active branches shows the
study as it is on the branch (`.github/actions/active-branches`). The page `research/branches/` follows at the next build here.

## Making a paper citable

```sh
python3 scripts/reports.py register <repo>       # after `publish`; gives a number such as QRC-2027-001
```

The number, its page `research/reports/<number>/` and its PDF are permanent. A changed paper becomes version 2 under the same
number; version 1 stays. A wrong paper is corrected by a new version that says what was wrong, never by removal.

**Authors** are the people who contributed to the study's branch, read from git and listed by their number of commits.
`reports.py authors <repo>` shows them. A commit counts if it changes the study's content: the framework, the paper, the
checks. Opening the study, recording a stage, reviewing and merging do not count. Co-authors named in a commit's `Co-Authored-By`
line count. An AI is never an author, and the unattended session commits as Claude, so a study that no person has worked on
cannot be registered until someone does. `content/people.json` joins the names one person has used.

**Citing.** Write a report's number in the `\bibitem`, and its page lists the citing report under "Cited by". Each page gives the
citation as text, BibTeX and CSL-JSON, and `reports/reports.json` is the whole register for programs. Each version carries a
SWHID, which names the exact files and resolves once Software Heritage has archived the project's repository. A review by a
Claude session is never to be called peer review.

## The daily run

`scripts/daily_study.sh` runs one session, then a separate session as reviewer, and leaves what passes for the lead to
read. It cannot push, approve or merge. `--install` starts it every day, `--uninstall` stops it, and `--try` tests the setup without changing anything.

When every study is merged, choose a new domain and question for each project and add them to `content/studies.json`. A
good question is small enough to be settled, its answer would change how the domain is understood, and what would count as
settling it can be written down in advance.
