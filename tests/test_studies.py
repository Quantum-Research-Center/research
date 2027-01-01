"""The studies: the agenda, the records, the page of active branches, and the gate, on throwaway repositories."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import studies  # noqa: E402

RECORD = {'title': 'T', 'domain': 'D', 'question': 'Q', 'why': 'W', 'opened': '2026-12-31', 'updated': '2026-12-31', 'stage': 'question',
          'log': [{'date': '2026-12-31', 'text': 'Opened.'}]}


class Agenda(unittest.TestCase):
    def test_every_project_with_a_subject_has_a_study(self):
        listed = {p['repo'] for p in json.loads((ROOT / 'projects.json').read_text())['projects'] if p.get('self') is not False}
        waiting = set(json.loads((ROOT / 'content/studies.json').read_text())['waiting'])
        self.assertEqual(listed - {s['repo'] for s in studies.agenda()} - waiting, set())

    def test_record_problems_are_named(self):
        self.assertEqual(studies.validate(RECORD), [])
        self.assertTrue(studies.validate({**RECORD, 'stage': 'done'}))
        self.assertTrue(studies.validate({**RECORD, 'log': []}))
        self.assertTrue(studies.validate({**RECORD, 'results': [{'claim': 'c', 'status': 'proved'}]}))

    def test_unreadable_record_falls_back_to_the_agenda(self):
        with mock.patch.object(studies, 'record', side_effect=ValueError('broken')), mock.patch.dict(os.environ), contextlib.redirect_stderr(io.StringIO()) as said:
            os.environ.pop('QRC_PROJECTS', None)
            self.assertEqual({s['stage'] for s in studies.load_studies()}, {'planned'})
        self.assertIn('broken', said.getvalue())

    def test_page_escapes_and_orders(self):
        base = studies.agenda()[0]
        made = [{**base, **RECORD, 'repo': f'r{n}', 'stage': stage, 'ref': 'b', 'title': f'<{stage}>', 'paper': 'paper.pdf'} for n, stage in enumerate(('question', 'merged', 'review'))]
        page = studies.studies_body(made, {})
        self.assertNotIn('<review>', page)
        self.assertLess(page.index('&lt;review&gt;'), page.index('&lt;question&gt;'))
        self.assertLess(page.index('&lt;question&gt;'), page.index('&lt;merged&gt;'))
        self.assertIn('/blob/b/', page)


@unittest.skipUnless(shutil.which('pdflatex'), 'needs pdflatex')
class Gate(unittest.TestCase):
    """A study from its opening to its merge, in a project made for the test."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        for name, value in {'QRC_STUDIES': str(self.base / 'work'), 'GIT_AUTHOR_NAME': 'T', 'GIT_AUTHOR_EMAIL': 't@example.org',
                            'GIT_COMMITTER_NAME': 'T', 'GIT_COMMITTER_EMAIL': 't@example.org', 'GIT_CONFIG_GLOBAL': os.devnull}.items():
            patch = mock.patch.dict(os.environ, {name: value})
            patch.start()
            self.addCleanup(patch.stop)
        (self.base / 'research').mkdir()
        patch = mock.patch.object(studies, 'ROOT', self.base / 'research')
        patch.start()
        self.addCleanup(patch.stop)
        self.main = self.base / 'demo'
        subprocess.run(['git', 'init', '-q', '-b', 'main', str(self.main)], check=True)
        (self.main / 'README.md').write_text('demo\n')
        studies.git(self.main, 'add', '.')
        studies.git(self.main, 'commit', '-q', '-m', 'first')
        self.study = {'repo': 'demo', 'branch': 'a-study', **{k: k for k in ('title', 'domain', 'question', 'why', 'first', 'done')}}
        self.quiet = contextlib.redirect_stdout(io.StringIO())
        self.quiet.__enter__()
        self.addCleanup(self.quiet.__exit__, None, None, None)
        studies.open_study(self.study)
        self.path = studies.worktree(self.study)
        self.place = self.path / 'branches/a-study'

    def finish(self, verdict='accept', reviewer='a colleague', check='pass'):
        data = json.loads((self.place / 'study.json').read_text())
        data.update(stage='approval', lean='Nothing to formalise.', paper='paper.pdf', ai='None.', results=[{'claim': 'c', 'status': 'proved', 'evidence': 'Theorem 1; checks/a.py'}])
        studies.write(self.place / 'study.json', data)
        (self.place / 'framework.md').write_text('## What is known\n\nNothing.\n')
        (self.place / 'paper.tex').write_text('\\documentclass{article}\\author{T}\\begin{document}Proof.\\end{document}\n')
        (self.place / 'paper.pdf').write_text('built')
        (self.place / 'checks').mkdir(exist_ok=True)
        (self.place / 'checks/a.py').write_text(check + '\n')
        (self.place / 'review.md').write_text(f'Reviewer: {reviewer}\nVerdict: {verdict}\n')
        studies.commit(self.path, 'work', '.')

    def test_new_study_is_not_ready(self):
        self.assertGreater(len(studies.gate(self.study, self.path)), 4)

    def test_each_fault_stops_the_merge(self):
        for fault, says in (({'verdict': 'revise'}, 'Verdict'), ({'reviewer': 'the author'}, 'reviewer'), ({'reviewer': 'T'}, 'one of the authors'), ({'check': 'raise SystemExit("wrong")'}, 'wrong')):
            self.finish(**fault)
            with self.assertRaises(SystemExit):
                studies.approve(self.study)
            before = studies.git(self.main, 'rev-parse', 'main')
            with self.assertRaises(SystemExit) as stop:
                studies.merge(self.study)
            self.assertIn(says, str(stop.exception))
            self.assertEqual(studies.git(self.main, 'rev-parse', 'main'), before)

    def test_authors_are_the_people_who_worked_on_the_content(self):
        people = lambda: studies.contributors(self.path, 'HEAD', 'branches/a-study')
        self.assertEqual(people(), [])  # opening a study is not working on it
        studies.set_stage(self.study, 'framework', 'Recorded only.')
        (self.place / 'review.md').write_text('Reviewer: R')
        studies.commit(self.path, 'review', '.')
        self.assertEqual(people(), [])

        def work(text, author, *also):
            (self.place / 'paper.tex').write_text(text)
            studies.git(self.path, 'add', '.')
            studies.git(self.path, 'commit', '-q', f'--author={author} <x@example.org>', '-m', 'work\n\n' + '\n'.join(f'Co-Authored-By: {a}' for a in also))
        work('0', 'Claude')
        self.assertEqual(people(), [])
        work('1', 'Ada', 'Claude Opus 5.6 <noreply@anthropic.com>', 'Ben Claudel <b@example.org>')
        work('2', 'Ada')
        self.assertEqual(people(), ['Ada', 'Ben Claudel'])

    def test_every_branch_is_a_folder_of_the_project(self):
        studies.git(self.main, 'branch', 'loose')
        for _ in range(2):  # a second run changes nothing
            studies.folders('demo')
            shown = self.main / 'branches'
            self.assertEqual((shown / 'a-study').resolve(), self.place)
            self.assertEqual((shown / 'loose/README.md').read_text(), 'demo\n')
            page = (shown / 'index.html').read_text()
            self.assertIn('href="a-study/index.html"', page)
            self.assertIn('>loose</a>', page)
            self.assertEqual(studies.git(self.main, 'status', '--porcelain'), '')
        self.finish()
        studies.approve(self.study)
        studies.merge(self.study)
        studies.folders('demo')
        self.assertFalse((shown / 'a-study').is_symlink())
        (shown / 'a-study/new.txt').write_text('new')
        self.assertIn('a-study/new.txt', studies.git(self.main, 'status', '--porcelain'))  # a merged study is not ignored
        self.assertTrue((shown / 'loose').is_symlink())

    def test_a_working_copy_that_is_not_on_main_is_left_alone(self):
        studies.git(self.main, 'switch', '-q', '-c', 'elsewhere')
        self.assertIn('not on main', studies.folders('demo'))
        self.assertFalse((self.main / 'branches').exists())

    def test_approval_is_for_the_study_as_it_stood(self):
        self.finish()
        studies.approve(self.study)
        self.assertEqual(studies.gate(self.study, self.path), [])
        (self.place / 'framework.md').write_text('## What is known\n\nSomething else.\n')
        studies.commit(self.path, 'later change', '.')
        self.assertEqual(studies.gate(self.study, self.path), [studies.UNAPPROVED])

    def test_unattended_session_cannot_direct_approve_or_merge(self):
        self.finish()
        with mock.patch.dict(os.environ, {'QRC_UNATTENDED': '1'}):
            for act in (lambda: studies.approve(self.study), lambda: studies.merge(self.study), lambda: studies.direct(self.study, 'x')):
                with self.assertRaises(SystemExit) as stop:
                    act()
                self.assertIn('belong to the lead', str(stop.exception))

    def test_direction_returns_the_study_to_work(self):
        self.finish()
        studies.direct(self.study, 'Try <three> copies.')
        self.assertEqual(json.loads((self.place / 'study.json').read_text())['stage'], 'results')
        self.assertIn('Try &lt;three&gt; copies.', (self.place / 'index.html').read_text())
        self.assertEqual(studies.contributors(self.path, 'HEAD', 'branches/a-study'), ['T'])

    def test_bare_maths_is_noticed(self):
        self.finish()
        (self.place / 'framework.md').write_text('## What is known\n\nThe bound \\(\\eta\\le 1\\), the code `a≤b`, and η₂ ≤ 1.\n')
        studies.commit(self.path, 'work', '.')
        said = [p for p in studies.gate(self.study, self.path) if 'not TeX' in p]
        self.assertEqual(len(said), 1)
        self.assertIn('η₂', said[0])
        studies.write_page(self.study, self.path)
        page = (self.place / 'index.html').read_text()
        self.assertIn('\\(\\eta\\le 1\\)', page)
        self.assertIn(studies.MATHJAX, page)

    def test_lean_gaps_are_noticed(self):
        good = "'A.b' depends on axioms: [propext, Classical.choice,\n Quot.sound]\n'A.c' does not depend on any axioms"
        self.assertIsNone(studies.lean_verdict(0, good, ['A.b', 'A.c']))
        self.assertIn('sorryAx', studies.lean_verdict(0, "'A.b' depends on axioms: [propext, sorryAx]", ['A.b']))
        self.assertTrue(studies.lean_verdict(0, good, ['A.d']))
        self.assertTrue(studies.lean_verdict(1, 'error', ['A.b']))
        self.assertTrue(studies.lean_problem(self.place, None))

    def test_undeclared_change_is_reported(self):
        self.finish()
        (self.path / 'README.md').write_text('changed\n')
        studies.commit(self.path, 'outside', '.')
        self.assertTrue(any('README.md' in p for p in studies.gate(self.study, self.path)))

    def test_finished_study_is_merged_and_its_branch_removed(self):
        self.finish()
        (self.main / 'later.md').write_text('main moved on\n')
        studies.git(self.main, 'add', '.')
        studies.git(self.main, 'commit', '-q', '-m', 'later')
        (self.main / 'draft.md').write_text('uncommitted work of the owner\n')
        with self.assertRaises(SystemExit) as stop:
            studies.merge(self.study)
        self.assertIn('has not approved', str(stop.exception))
        studies.approve(self.study)
        studies.merge(self.study)
        found, ref = studies.record(self.study)
        self.assertEqual((found['stage'], ref), ('merged', 'main'))
        self.assertEqual(studies.git(self.main, 'branch', '--list', 'a-study'), '')
        self.assertTrue((self.main / 'draft.md').is_file())


if __name__ == '__main__':
    unittest.main()
