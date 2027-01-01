"""The working tools: the arXiv listing parser and the TeX-trap check; and the map's proof moves on paper pages."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
import arxiv_papers  # noqa: E402
import paper_pages  # noqa: E402
from tex import bare, plain, tex_traps  # noqa: E402

ENTRY = '''<dt><a name='item{n}'>[{n}]</a> <a href ="/abs/{id}" title="Abstract" id="{id}">arXiv:{id}</a>
 [<a href="/pdf/{id}">pdf</a>, <a href="https://arxiv.org/html/{id}v2" title="View HTML">html</a>]</dt>
<dd><div class='meta'>
 <div class='list-title mathjax'><span class='descriptor'>Title:</span> {title} </div>
 <div class='list-authors'><a href="/a">Ada Lovelace</a>, <a href="/b">Alan Turing</a></div>
 <div class='list-subjects'><span class='descriptor'>Subjects:</span> <span class="primary-subject">{subject}</span></div>
 <p class='mathjax'> An abstract about {title}. </p>
</div></dd>'''


class ListingTests(unittest.TestCase):
    def page(self):
        return ('<h3>Showing new listings for Tuesday, 22 December 2026</h3>'
                '<h3>New submissions (showing 1 of 1 entries)</h3>'
                + ENTRY.format(n=1, id='2612.00001', title='Bell inequalities &amp; more', subject='Quantum Physics (quant-ph)')
                + '<h3>Cross submissions (showing 1 of 1 entries)</h3>'
                + ENTRY.format(n=2, id='2612.00002', title='Lattice codes', subject='Information Theory (cs.IT)')
                + '<h3>Replacement submissions (showing 1 of 1 entries)</h3>'
                + ENTRY.format(n=3, id='2601.00003', title='Old paper', subject='Quantum Physics (quant-ph)'))

    def test_new_and_cross_listed_papers_are_kept_and_replacements_dropped(self):
        papers = arxiv_papers.parse_listing(self.page())
        self.assertEqual([p['id'] for p in papers], ['2612.00001', '2612.00002'])
        first = papers[0]
        self.assertEqual(first['title'], 'Bell inequalities & more')
        self.assertEqual(first['authors'], 'Ada Lovelace; Alan Turing')
        self.assertEqual(first['version'], 'v2')
        self.assertEqual(first['announced'], '2026-12-22')
        self.assertEqual(first['categories'], ['quant-ph'])
        self.assertIn('An abstract', first['abstract'])
        self.assertEqual(papers[1]['categories'], ['cs.IT'])

    def test_recent_listing_dates_each_day(self):
        page = ('<h3>Tue, 22 Dec 2026 (showing 1 of 1 entries )</h3>' + ENTRY.format(n=1, id='2612.00001', title='A', subject='Quantum Physics (quant-ph)')
                + '<h3>Mon, 21 Dec 2026 (showing 1 of 1 entries )</h3>' + ENTRY.format(n=2, id='2612.00002', title='B', subject='Quantum Physics (quant-ph)'))
        self.assertEqual([p['announced'] for p in arxiv_papers.parse_listing(page)], ['2026-12-22', '2026-12-21'])

    def test_html_text_keeps_formulas_and_drops_scripts(self):
        text = arxiv_papers.html_text(b'<html><script>x()</script><p>Let <math alttext="\\rho"><mi>r</mi></math> be a state.</p></html>')
        self.assertEqual(' '.join(text.split()), 'Let $\\rho$ be a state.')


class TexTrapTests(unittest.TestCase):
    def test_swallowed_escapes_and_unloaded_macros_are_found(self):
        self.assertTrue(tex_traps({'math': ['\\(\theta\\)']}))  # a tab where \t of \theta was
        self.assertTrue(tex_traps('\\(\\boldsymbol{v}\\)'))
        self.assertTrue(tex_traps(['\\(\\lambdabar\\)']))

    def test_ordinary_tex_and_paragraph_breaks_pass(self):
        self.assertEqual(tex_traps({'a': '\\(\\theta\\times\\mathbf v\\)', 'b': ['line\nnext']}), [])

class PlainAndBareTests(unittest.TestCase):
    def test_a_formula_has_a_text_form(self):
        self.assertEqual(plain('visibility \\(1/\\sqrt{2}\\), \\(\\ket{T}^{\\otimes n}\\)'), 'visibility 1/√2, |T⟩^(⊗n)')
        self.assertEqual(plain('\\(n^{2.25}\\) and \\(\\mathsf{VP}\\ne\\mathsf{VNP}\\)'), 'n^(2.25) and VP≠VNP')

    def test_maths_outside_tex_is_found_and_ordinary_text_passes(self):
        for text in ('exactly 9/4', 'at most n² steps', 'when p ∈ {3, 7}', 'for L ≥ 36', 'of distance d uses'):
            self.assertTrue(bare({'a': text}), text)
        self.assertEqual(bare({'a': 'Theorem 4(c), 24/7, a 5 m fibre, \\(n=4\\), 2026-12-31', 'url': 'x^2'}, ('url',)), [])


class MapMoves(unittest.TestCase):
    def test_a_paper_page_shows_the_proof_move_it_shares_with_the_map(self):
        import frame
        move = next(m for m in frame.moves() if m.get('papers') and m.get('uses'))
        paper, _, conclusion, step, k = move['papers'][0]
        data = paper_pages.load_papers(ROOT)
        moves = paper_pages.map_moves(ROOT, data['papers'])
        (mid, name, said, places, _), = [x for x in moves[(paper, k)] if x[1] == move['name']]
        self.assertEqual((mid, said), (move['id'], step))
        self.assertIn(f'../../../map/places/{move["uses"][0][0]}.html', [h for h, _, _ in places])
        page = paper_pages.paper_page(next(p for p in data['papers'] if p['id'] == paper), None, None, moves)
        self.assertIn('Same move on the map', page)
        self.assertIn(f'/map/index.html#move={move["id"]}', page)


if __name__ == '__main__':
    unittest.main()
