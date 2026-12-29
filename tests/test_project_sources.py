"""What a project says about itself in its own project.json, and the copy that stands in when the file cannot be used."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import project_sources as sources  # noqa: E402

COPY = {'repo': 'foundations', 'theme': 'theory', 'title': 'Copy', 'objective': 'Copied objective', 'status': 'In preparation', 'places': ['born-rule']}
KNOWN = {'born-rule', 'tensor-product'}


class ProjectSources(unittest.TestCase):
    def tearDown(self):
        sources._load.cache_clear()

    def test_own_fields_replace_the_copy_and_the_rest_stays(self):
        own = sources.merge(COPY, json.dumps({'title': 'Own', 'status': '', 'places': ['tensor-product']}), KNOWN)
        self.assertEqual((own['title'], own['status'], own['places']), ('Own', '', ['tensor-product']))
        self.assertEqual((own['objective'], own['theme'], own['repo']), ('Copied objective', 'theory', 'foundations'))

    def test_unusable_files_are_rejected(self):
        for text in ('{', '[]', '{"title": 3}', '{"title": ""}', '{"objective": " "}', '{"theme": "other"}', '{"places": "born-rule"}', '{"places": ["nowhere"]}'):
            with self.assertRaises(ValueError, msg=text):
                sources.merge(COPY, text, KNOWN)

    def load(self, read):
        sources._load.cache_clear()
        log = io.StringIO()
        with mock.patch.object(sources, 'read', read), contextlib.redirect_stderr(log):
            return sources.load_projects(), log.getvalue()

    def test_a_change_in_a_repository_reaches_the_projects(self):
        data, log = self.load(lambda org, repo: json.dumps({'title': 'New ' + repo}))
        self.assertEqual(log, '')
        self.assertEqual(next(p for p in data['projects'] if p['repo'] == 'teleportation')['title'], 'New teleportation')

    def test_an_unreachable_repository_keeps_the_copy_with_a_warning(self):
        def read(org, repo):
            raise OSError('unreachable')
        data, log = self.load(read)
        self.assertEqual(data, json.loads((ROOT / 'projects.json').read_text()))
        self.assertIn('teleportation/project.json: unreachable', log)


if __name__ == '__main__':
    unittest.main()
