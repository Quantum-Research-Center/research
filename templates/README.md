# Adding a student and their research contributions

`../students.json` has two parts: `works`, each paper or project described once, and `students`, each student with the
works they took part in. Copy the matching parts of [student.json](student.json) into it and replace the placeholders.
Do not edit the generated `students/index.html` directly.

A work, under its id (lowercase words joined by hyphens):

| Field | What to enter |
| --- | --- |
| `title`, `authors`, `kind` | Title, all authors in order, and what it is (Published paper, Preprint, Capstone project). Required. |
| `venue`, `period` | Journal reference, arXiv number or institution; year or dates. Optional. |
| `problem` | The research question and its scope. Required. |
| `approach` | How it was approached. Without `results` it is shown as background. Optional. |
| `results` | The results, one per entry, as the paper states them. Optional; use `[]` when none are documented. |
| `outputs` | Links, each with a `label` and a `url`. Optional. |

A student: `name`, `affiliation`, and `contributions`, each with the `work` id and the student's `role`. State a role
only as far as it is documented. Text may contain TeX between `\\(` and `\\)`.

Every work needs a figure under the same id in `WORKS` of `../question_figures.py`. From the repository root, run:

```sh
python3 build.py
python3 -m unittest discover -s tests
```
