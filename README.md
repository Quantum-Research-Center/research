# Research

The research of the [Quantum Research Center](https://quantumresearch.center), served at
[quantumresearch.center/research/](https://quantumresearch.center/research/), the address research has always had.

Each research question is developed as a model, a worked calculation, and an account of what is established and what is not.
Each names the places of the quantum map it concerns. The front page opens with a figure of an entanglement experiment, then shows the Center's projects, the papers of the latest day, the questions and the students' work, with a figure of the main idea of each project, question and work.

The selected arXiv papers, at [quantumresearch.center/research/papers/](https://quantumresearch.center/research/papers/), each have a page
with the question, the result, its limits and the transferable methods derived. The list opens with a map of the works they rest on. They were part
of the news until 31 December 2026.

## Layout

| Path | What it holds |
|---|---|
| `research.json` | the research questions by category, and the papers they cite |
| `content/research/` | each question's manuscript: the question, the mathematics, known results, the frontier, the next investigation |
| `content/papers/` | the selected arXiv papers, one JSON file each, and `_collection.json` |
| `content/PAPERS.md`, `content/DAILY-PAPERS.md` | the procedures: curating papers, and the daily selection |
| `scripts/paper_pages.py`, `scripts/paper_lists.py`, `papers.css`, `paper-browse.js` | the papers' pages, lists, feed and search |
| `scripts/tex.py` | maths: the text form of a formula, for browser tabs, the feed and search, and the check that stops the build at maths outside TeX |
| `scripts/arxiv_papers.py`, `content/arxiv-inbox.json` | fetch the latest arXiv announcement, save full texts, approve selections |
| `scripts/paper_editor.py`, `paper-review.js` | a local page for reviewing and approving paper candidates |
| `scripts/citations.py`, `content/citations.json` | what each selected paper cites, from Semantic Scholar |
| `scripts/research_map.py`, `research-map.js` | the research map at the top of the papers' page: papers at the rim, the works they share further in, by year; the most cited are named, and the panel beside it opens with an overview |
| `projects.json` | which project repositories appear, their order and theme, and a copy of what each says about itself |
| `content/studies.json`, `content/STUDIES.md` | the studies: one domain and one question in each project, and the procedure from question to merged paper |
| `scripts/studies.py`, `scripts/daily_study.sh` | open, direct, check, approve, merge and publish a study's branch; the daily run. The build writes the page of active branches from each branch's `study.json` |
| `scripts/reports.py`, `content/reports.json`, `reports/` | the reports: each merged study's paper under a permanent number, with its authors from the branch's git history, references, citing reports, versions and SWHID. Never delete a number or replace a PDF. `content/people.json` joins the git names of one person |
| `.github/actions/active-branches/` | used by every project's Pages workflow: shows the studies on its branches on its site |
| `project_sources.py` | reads each project's own `project.json` over that copy (see below) |
| `project_figures.py` | the figure of each project on the front page; a project with a theme needs one |
| `question_figures.py` | the front page's opening figure, and the figure of each question and of each student work; each needs one |
| `students.json`, `templates/student.json` | the students' works (problem, approach, results, links) and who took part, and the template for a new entry (`templates/README.md`) |
| `places.json` | the places of the quantum map each question and paper concerns |
| `redirects.json` | old research addresses and where their content is now |
| `assets/`, `scripts/research_figures.py` | the questions' plots, and the optional script that redraws them (NumPy, Matplotlib) |
| `research.css`, `templates/reader.html.in` | the dossier styles and the reading-page template |
| `frame.py`, `site_navigation.py`, `site_logo.py`, `asset_versions.py` | the site's frame round every page (see below) |
| `build.py` | writes every page and `qrc.json`; `--publish _site` copies what is served |
| `tests/` | `python3 -m unittest discover -s tests` |

## How this repository joins the site

The site and this repository share a few published files and nothing else.

- **From the site.** `frame.py` reads three files: the frame, `assets/shell.json` (the bar, the footer, MathJax, the six fields and
  their colours, the versions of the site's shared scripts and stylesheets), the quantum map's places,
  `map/data/places.json`, and its proof moves, `map/moves.json`, which a paper's page shows under the method that makes one. It reads them from a checkout of the site beside this one (`../quantumresearchcenter`), else from
  the live site.
- **From the news.** The news repository's `qrc.json` names the papers each article is about, and a paper's page links those articles.
- **To the site and the news.** `build.py` writes `qrc.json`: every page served here with the places it concerns, each paper's arXiv id, date
  and method names, and the projects with the places they work on. The news links the papers from it. The site keeps a copy (`content/components/research.json`, refreshed by
  `python3 scripts/components.py fetch research`). It uses that copy for:
  - the map's research layer and project areas;
  - the research pages listed on place cards;
  - its link checks.
- **Read live by the site.** The build also writes `part.json` and `sitemap.xml`, which the site reads in the reader's browser: the research figure on the site's landing page and the research entries in the bar's search and menu. A deploy of this repository reaches them at once, without a build of the site. The format is described in the site's `MAINTAINING.md` ("How the parts join").

## How a project's card is kept up to date

Each project repository holds a `project.json` at its root: `title`, `objective`, `description`, `question`, `status` and `places` (ids of the quantum map).
Edit it there and push; the daily build of this repository, or a run started by hand in its Actions tab, brings the change to the front page, the projects page and the site's landing page.
A build beside checkouts of those repositories reads the checkouts, and elsewhere it reads GitHub. If a file is missing or invalid, the build warns and uses the copy in `projects.json`.
To add a project, list it in `projects.json`, draw its figure if it has a theme, and add a `project.json` to its repository.

## Building and previewing

```sh
python3 build.py
python3 -m unittest discover -s tests
```

The build uses only the Python standard library. To see the pages inside the site, run `python3 scripts/components.py link research`
in the site's checkout. That links this repository in as the site's `research/`, so a local server at the site's root serves both.

Code is under the Apache License 2.0 (`LICENSE`).
