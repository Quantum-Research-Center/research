"""The action that puts a project's studies, still on their branches, on its site."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('active_branches', ROOT / '.github/actions/active-branches/active_branches.py')
active = importlib.util.module_from_spec(spec)
spec.loader.exec_module(active)


class ActiveBranches(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        base = Path(tmp.name)
        env = {'GIT_AUTHOR_NAME': 'T', 'GIT_AUTHOR_EMAIL': 't@example.org', 'GIT_COMMITTER_NAME': 'T', 'GIT_COMMITTER_EMAIL': 't@example.org', 'GIT_CONFIG_GLOBAL': os.devnull}
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)
        git = lambda *a: subprocess.run(['git', *a], check=True, capture_output=True)
        git('init', '-q', '--bare', '-b', 'main', str(base / 'origin.git'))
        git('init', '-q', '-b', 'main', str(base / 'work'))
        os.chdir(base / 'work')
        git('remote', 'add', 'origin', str(base / 'origin.git'))
        git('commit', '-q', '--allow-empty', '-m', 'first')
        git('push', '-q', 'origin', 'main')
        git('checkout', '-q', '-b', 'a-study')
        place = Path('branches/a-study')
        place.mkdir(parents=True)
        (place / 'study.json').write_text(json.dumps({'title': 'A <title>', 'question': 'Q', 'stage': 'approval', 'paper': 'paper.pdf', 'log': [{'date': 'D', 'text': 'Done.'}]}))
        (place / 'index.html').write_text('the study')
        (place / 'paper.pdf').write_bytes(b'\xff\x00')
        (place / 'link').symlink_to('/etc/hostname')
        git('add', '.')
        git('commit', '-q', '-m', 'study')
        git('push', '-q', 'origin', 'a-study', 'a-study:refs/heads/other')
        git('checkout', '-q', 'main')
        self.site = base / 'site'
        self.site.mkdir()

    def run_on(self, front, own=None):
        (self.site / 'index.html').write_text(front)
        if own:
            (self.site / 'branches').mkdir()
            (self.site / 'branches/index.html').write_text(own)
        with contextlib.redirect_stdout(io.StringIO()):
            active.main(self.site, 'O/demo')
        return (self.site / 'index.html').read_text(), (self.site / 'branches/index.html').read_text()

    def test_page_files_and_link_are_added(self):
        front, page = self.run_on('<h1>T</h1><p class="sub">S</p><div><span class="counts">1</span></div>')
        self.assertIn('Active branches</a>\n<span class="counts"', front)
        self.assertIn('A &lt;title&gt;', page)
        self.assertIn('Waiting for approval', page)
        self.assertIn('mathjax', page)
        self.assertEqual((self.site / 'branches/a-study/paper.pdf').read_bytes(), b'\xff\x00')
        self.assertFalse((self.site / 'branches/a-study/link').exists())
        self.assertFalse((self.site / 'branches/other').exists())

    def test_own_page_is_filled_in(self):
        front = '<a href="branches/index.html">Active branches</a>'
        after, page = self.run_on(front, '<div class="branches"><section><h2>a-study</h2>\n<p>No pages on the site yet.</p></section><section><h2>other</h2></section></div>')
        self.assertEqual(after, front)
        self.assertNotIn('No pages', page)
        self.assertEqual(page.count('A &lt;title&gt;'), 1)
        self.assertIn('<h2>other</h2>', page)

    def test_other_front_pages_get_a_link(self):
        self.assertIn('<h1>T</h1>\n<p>S</p><p><a href="branches/index.html">', self.run_on('<h1>T</h1>\n<p>S</p>')[0])


if __name__ == '__main__':
    unittest.main()
