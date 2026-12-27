"""The research tree: reading order, references, validation of the tree, and deeper levels."""
import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
spec=importlib.util.spec_from_file_location('builder',ROOT/'build.py')
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
render=lambda book:builder.render(book)[0]
class ResearchTree(unittest.TestCase):
    def setUp(self):self.book=json.loads((ROOT/'research.json').read_text())
    def test_all_pages_have_valid_links(self):builder.check(render(self.book))
    def test_reading_sequence(self):
        output=render(self.book);items=builder.records(self.book)
        for n,item in enumerate(items):
            page=output[item['_path']]
            self.assertIn('aria-current="page"',page)
            if n+1<len(items):self.assertIn('rel="next" href="'+builder.relative(items[n+1]['_path'],item['_path'])+'"',page)
            if n:self.assertIn('rel="prev" href="'+builder.relative(items[n-1]['_path'],item['_path'])+'"',page)
    def test_missing_reference_rejected(self):
        self.book['categories'][0]['papers'].append('missing')
        with self.assertRaises(ValueError):render(self.book)
    def test_duplicate_sibling_rejected(self):
        self.book['categories'].append(copy.deepcopy(self.book['categories'][0]))
        with self.assertRaises(ValueError):render(self.book)
    def test_invalid_path_rejected(self):
        self.book['categories'][0]['id']='../escape'
        with self.assertRaises(ValueError):render(self.book)
    def test_questions_and_references_preserved(self):
        output=render(self.book)
        for item in builder.records(self.book):
            page=output[item['_path']]
            for question in item['questions']:self.assertIn(builder.esc(question),page)
            for paper in item['papers']:self.assertIn(self.book['papers'][paper]['url'],page)
    def test_categories_list_their_questions(self):
        output=render(self.book)
        for category in self.book['categories']:
            root=category['id']+'/index.html'
            self.assertIn('class="research-dossiers"',output[root])
            for child in category['children']:
                self.assertIn('href="'+child['id']+'/index.html"',output[root])
        self.assertEqual([c['title'] for c in self.book['categories']],['Foundations of Quantum Mechanics','Quantum Computation','Quantum Information','Quantum Technology'])
    def test_deeper_topics_and_breadcrumbs(self):
        parent=self.book['categories'][1]['children'][0]
        leaf={'id':'new-subtopic','title':'New subtopic','keyword':'New keyword','summary':'Summary','paragraphs':['Overview'],'papers':[],'questions':[],'children':[]}
        parent['children']=[leaf]
        output=render(self.book);builder.check(output)
        target='quantum-computation/computational-power/new-subtopic/index.html'
        self.assertIn(target,output)
        self.assertIn('href="../index.html"',output[target])
        self.assertIn('aria-label="Breadcrumb"',output[target])
        self.assertRegex(output[target],r'href="../../../../styles\.css\?v=[0-9a-f]+"')
    def test_breadcrumbs_start_at_research(self):
        output=render(self.book)
        self.assertNotIn('class="breadcrumbs',output['index.html'])
        for name,page in output.items():
            if name=='index.html' or 'http-equiv="refresh"' in page:continue
            first=page.split('aria-label="Breadcrumb"><ol><li>',1)[1].split('</li>',1)[0]
            self.assertEqual(first,'<a href="'+builder.relative('index.html',name)+'">Research</a>',name)
    def test_same_slug_in_different_branches(self):
        child=copy.deepcopy(self.book['categories'][0]['children'][0])
        self.book['categories'][1]['children'].append(child)
        output=render(self.book);builder.check(output)
        self.assertIn('quantum-computation/measurement-outcomes/index.html',output)
        self.assertIn('foundations-of-quantum-mechanics/measurement-outcomes/index.html',output)
    def test_manifest_lists_pages_projects_and_known_places(self):
        import frame
        manifest=json.loads((ROOT/'qrc.json').read_text())
        self.assertEqual((manifest['contract'],manifest['mount'],manifest['front']),(1,'research','index.html'))
        known={**{f['id']:f for f in frame.shell()['fields']},**frame.places()}
        for page in manifest['pages']:
            self.assertTrue((ROOT/page['href']).is_file(),page['href'])
            for pid in page.get('places',[]):self.assertIn(pid,known,page['href'])
        for project in manifest['projects']:
            for pid in project['places']:self.assertIn(pid,known,project['id'])
if __name__=='__main__':unittest.main()
