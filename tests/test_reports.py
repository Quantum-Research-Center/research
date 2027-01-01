"""The reports: numbering a published study, its versions, its page, and what is refused. On throwaway repositories."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import reports  # noqa: E402
import studies  # noqa: E402


class Reports(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root, self.main = self.base / 'research', self.base / 'demo'
        (self.root / 'content').mkdir(parents=True)
        study = {'repo': 'demo', 'branch': 'a-study'}
        env = {'GIT_AUTHOR_NAME': 'T', 'GIT_AUTHOR_EMAIL': 't@example.org', 'GIT_COMMITTER_NAME': 'T', 'GIT_COMMITTER_EMAIL': 't@example.org', 'GIT_CONFIG_GLOBAL': os.devnull}
        for patch in (mock.patch.dict(os.environ, env), mock.patch.object(studies, 'ROOT', self.root), mock.patch.object(reports, 'ROOT', self.root),
                      mock.patch.object(studies, 'agenda', lambda: [study])):
            patch.start()
            self.addCleanup(patch.stop)
        quiet = contextlib.redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(self.base / 'origin.git')], check=True)
        subprocess.run(['git', 'init', '-q', '-b', 'main', str(self.main)], check=True)
        studies.git(self.main, 'remote', 'add', 'origin', str(self.base / 'origin.git'))
        self.publish()

    def publish(self, stage='merged', pdf=b'%PDF one \xff', cites='arXiv:2602.22792', branch='a-study'):
        place = self.main / 'branches' / branch
        new = not place.exists()
        place.mkdir(parents=True, exist_ok=True)
        studies.write(place / 'study.json', {'title': 'Short', 'domain': 'D', 'question': 'Q', 'summary': 'We show <x>.', 'ai': 'None.', 'stage': stage, 'paper': 'paper.pdf'})
        if new:
            studies.git(self.main, 'add', '.')
            studies.git(self.main, 'commit', '-q', '-m', 'open')
        (place / 'paper.tex').write_text('\\title{A study:\\\\ of R&D}\\begin{thebibliography}{9}\n\\bibitem{a} J.~Doe, A \\emph{title} \\& more, ' + cites + '.\n\\end{thebibliography}')
        (place / 'paper.pdf').write_bytes(pdf)
        (place / 'review.md').write_text('Reviewer: a colleague\nVerdict: accept\n')
        studies.git(self.main, 'add', '.')
        studies.git(self.main, 'commit', '-q', '-m', 'study')
        studies.git(self.main, 'push', '-q', 'origin', 'main')

    def test_number_page_and_versions(self):
        reports.register('demo')
        with self.assertRaises(SystemExit):
            reports.register('demo')  # nothing changed
        self.publish(pdf=b'%PDF two')
        reports.register('demo')
        [r] = reports.load()
        self.assertEqual((r['title'], r['authors'], len(r['versions'])), ('A study: of R&D', ['T'], 2))
        self.assertEqual(r['references'], [{'text': 'J. Doe, A title & more, arXiv:2602.22792.', 'arxiv': '2602.22792'}])
        self.assertEqual((self.root / f'reports/{r["number"]}/v1.pdf').read_bytes(), b'%PDF one \xff')
        self.assertEqual(reports.problems([r]), [])
        _, _, body, head = reports.pages([r], 'https://example.org/research')[f'reports/{r["number"]}/index.html']
        self.assertIn(f'citation_pdf_url" content="https://example.org/research/reports/{r["number"]}/v2.pdf"', head)
        self.assertIn('citation_author" content="T"', head)
        self.assertNotIn('<x>', body)
        self.assertIn('R\\&amp;D', body)

    def test_reports_cite_each_other(self):
        reports.register('demo')
        first = reports.load()[0]['number']
        with mock.patch.object(studies, 'agenda', lambda: [{'repo': 'demo', 'branch': 'later'}]):
            self.publish(branch='later', cites='report QRC-1999-001')
            with self.assertRaises(SystemExit) as stop:
                reports.register('demo')
            self.assertIn('QRC-1999-001', str(stop.exception))
            self.publish(branch='later', cites=f'report {first}')
            reports.register('demo')
        both = reports.load()
        self.assertIn('Cited by', reports.pages(both, 'u')[f'reports/{first}/index.html'][2])
        register = json.loads(reports.files(both, 'u')['reports/reports.json'])['reports']
        self.assertEqual([r['cited_by'] for r in register], [[both[1]['number']], []])

    def test_report_without_a_person_is_refused(self):
        with mock.patch.object(studies, 'agenda', lambda: [{'repo': 'demo', 'branch': 'alone'}]), mock.patch.dict(os.environ, {'GIT_AUTHOR_NAME': 'Claude'}):
            self.publish(branch='alone')
            with self.assertRaises(SystemExit) as stop:
                reports.register('demo')
        self.assertIn('needs an author', str(stop.exception))

    def test_unmerged_study_is_refused(self):
        self.publish(stage='review')
        with self.assertRaises(SystemExit):
            reports.register('demo')

    def test_changed_file_is_noticed(self):
        reports.register('demo')
        [r] = reports.load()
        (self.root / f'reports/{r["number"]}/v1.pdf').write_bytes(b'other')
        self.assertTrue(reports.problems([r]))

    def test_register_of_this_repository_is_sound(self):
        self.assertEqual(reports.problems(reports.load(ROOT), ROOT), [])


if __name__ == '__main__':
    unittest.main()
