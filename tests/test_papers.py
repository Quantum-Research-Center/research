"""The research papers: stable addresses, the feed, the paper store, and the local approval."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
import build
import frame
import paper_editor
import paper_pages


class PaperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.papers = paper_pages.load_papers(ROOT)['papers']
        cls.pages, cls.files = paper_pages.render(ROOT)

    def test_every_approved_paper_has_its_page_and_the_feed_links_them(self):
        for paper in self.papers:
            path = paper_pages.paper_path(paper)
            if paper['status'] == 'approved':
                self.assertIn('<li><a href="../index.html">Research papers</a></li>', self.pages[path])  # its breadcrumb
                self.assertIn('"@type": "ScholarlyArticle"', self.pages[path])
            else:
                self.assertNotIn(path, self.pages)
        feed = ET.fromstring(self.files['papers/feed.xml'])
        items = feed.findall('channel/item')
        self.assertEqual(len(items), min(30, len(self.papers)))
        for item in items:
            self.assertIn('/research/papers/', item.findtext('link'))
            # The identity a feed reader knows an item by is the address it had under the news.
            self.assertEqual(item.findtext('guid'), item.findtext('link').replace('/research/papers/', '/news/papers/'))
        index = json.loads(self.files['papers/index.json'])['papers']
        self.assertTrue(all('papers/' + p['url'] in self.pages for p in index))

    def test_the_manifest_carries_the_papers_and_the_review_page_stays_unlisted(self):
        manifest = json.loads((ROOT / 'qrc.json').read_text())
        papers = [p for p in manifest['pages'] if p['kind'] == 'paper']
        self.assertEqual({p['id'] for p in papers}, {p['id'] for p in self.papers if p['status'] == 'approved'})
        for p in papers:
            self.assertTrue(p['date'] and p['lastmod'] and p['methods'], p['href'])
        for name in manifest['files']:
            self.assertTrue((ROOT / name).is_file(), name)
        self.assertNotIn(paper_pages.REVIEW, {p['href'] for p in manifest['pages']})
        self.assertIn('content="noindex"', self.pages[paper_pages.REVIEW])

    def test_the_front_page_lists_the_latest_papers(self):
        front = build.render(json.loads((ROOT / 'research.json').read_text()))[0]['index.html']
        section = front.split('id="papers"')[1].split('</section>')[0]
        self.assertEqual(section.count('<li>'), len(paper_pages.latest(ROOT)))

    def test_a_paper_links_the_news_article_about_it(self):
        paper = next(p for p in self.papers if p['status'] == 'approved')
        with patch.object(frame, 'news_pages', return_value=[{'title': 'A story', 'href': 'articles/a/index.html', 'papers': [paper['id']]}]):
            links = paper_pages.article_links()
        page = paper_pages.paper_page(paper, None, None, articles=links[paper['id']])
        self.assertIn('<h2>Read the accessible explanation</h2><p><a href="../../../news/articles/a/index.html">A story</a>', page)

    def test_paper_store_round_trips_and_drops_removed_papers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = {'reviewed_on': '2026-10-30', 'papers': copy.deepcopy(self.papers[:2])}
            paper_pages.save_papers(root, data)
            self.assertEqual(paper_pages.load_papers(root)['reviewed_on'], '2026-10-30')
            self.assertEqual({p['id'] for p in paper_pages.load_papers(root)['papers']}, {p['id'] for p in data['papers']})
            data['papers'].pop()
            paper_pages.save_papers(root, data)
            self.assertEqual(len(paper_pages.load_papers(root)['papers']), 1)
            self.assertEqual(len(list((root / 'content/papers').glob('*.json'))), 2)

    def test_local_approval_rebuilds_the_pages(self):
        # Exercise the approval on an isolated copy; never approve real candidates.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paper = {**next(p for p in self.papers if p['status'] == 'approved'), 'status': 'candidate'}
            del paper['approved_on']
            paper_pages.save_papers(root, {'papers': [paper]})
            with patch.object(paper_editor, 'ROOT', root), patch.object(build, 'build') as rebuilt:
                self.assertEqual(paper_editor.approve([paper['id']]), [paper['id']])
            rebuilt.assert_called_once_with()
            self.assertEqual(paper_pages.load_papers(root)['papers'][0]['status'], 'approved')
        paper_pages.render.cache_clear()


if __name__ == '__main__':
    unittest.main()
