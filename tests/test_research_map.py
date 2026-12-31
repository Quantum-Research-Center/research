"""The research map: citations belong to the paper they are listed under, and the lineage runs back in time."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
import citations
import paper_pages
import research_map


class ResearchMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.papers = [p for p in paper_pages.load_papers(ROOT)['papers'] if p['status'] == 'approved']
        cls.graph = research_map.graph(ROOT, cls.papers, paper_pages.paper_path)

    def test_replies_are_matched_by_identity_not_position(self):
        # The service left out the first work, which once shifted every later list to the wrong paper.
        b, c = {'externalIds': {'ArXiv': 'b'}}, {'externalIds': {'ArXiv': 'c'}}
        self.assertEqual(citations.matched(['a', 'b', 'c'], [b, c], citations.arxiv_of), {'a': None, 'b': b, 'c': c})

    def test_every_approved_paper_is_a_dot(self):
        self.assertEqual({n['id'] for n in self.graph['nodes'] if n['k'] == 'p'}, {p['id'] for p in self.papers})

    def test_the_latest_update_is_marked(self):
        latest = max(p['approved_on'] for p in self.papers)
        self.assertEqual({n['id'] for n in self.graph['nodes'] if n.get('new')}, {p['id'] for p in self.papers if p['approved_on'] == latest})

    def test_works_are_named_by_surname_and_year(self):
        for who, name in (('J. S. Bell', 'Bell 1964'), ('E. Knill and R. Laflamme', 'Knill & Laflamme 1964'),
                          ('J. Clauser et al.', 'Clauser et al. 1964'), ('M. Van den Nest et al.', 'Van den Nest et al. 1964'), ('', ''), ('L. D. de Moura and S. Ullrich', 'de Moura & Ullrich 1964')):
            self.assertEqual(research_map.short(who, 1964), name)

    def test_every_analysed_paper_opens_its_analysis(self):
        pages = paper_pages.render(ROOT)[0]
        for n in self.graph['nodes']:
            if n['k'] == 'p':
                self.assertIn(os.path.normpath(os.path.join('papers', n['h'], 'index.html' if n['h'].endswith('/') else '')).rstrip('/'), pages)
        self.assertIn('Paper analysed on this website', pages['papers/index.html'])

    def test_links_run_back_in_time(self):
        nodes = self.graph['nodes']
        for newer, older, _ in self.graph['links']:
            self.assertNotEqual(newer, older)
            self.assertLessEqual(nodes[older]['d'][:4], nodes[newer]['d'][:4])

    def test_years_and_places_of_the_dots(self):
        spots = [(n['x'], n['y']) for n in self.graph['nodes']]
        self.assertEqual(len(spots), len(set(spots)))
        for n in self.graph['nodes']:
            self.assertRegex(n['d'], r'^(1[89]|20)\d\d')
            self.assertLess(n['x'] ** 2 + n['y'] ** 2, 1.1)

    def test_open_questions_skip_what_was_open_and_keep_formulas_whole(self):
        paper = {'limitations': 'This was open until now. Whether \\(a. B\\) holds is open.', 'description': ['It treats open systems.']}
        self.assertEqual(research_map.open_questions(paper), ['Whether \\(a. B\\) holds is open.'])

    def test_the_map_opens_the_papers_page_above_the_list(self):
        page = paper_pages.render(ROOT)[0]['papers/index.html']
        self.assertLess(page.index('id="rmap"'), page.index('id="articles"'))
        self.assertEqual(page.count('data-map="map.json"'), 1)

    def test_data_is_what_the_page_reads(self):
        self.assertEqual(json.loads(json.dumps(self.graph))['nodes'][0]['id'], self.graph['nodes'][0]['id'])


if __name__ == '__main__':
    unittest.main()
