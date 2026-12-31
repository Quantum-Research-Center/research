"""The research papers: a page for each approved arXiv paper, the lists of them, the feed, and the review page.

content/papers/ holds one file per paper (content/PAPERS.md); render() returns every page and file built from them.
"""
import html
import json
import re
from datetime import date
from functools import lru_cache
import sys as _sys
from pathlib import Path as _Path
_sys.path[:0] = [str(_Path(__file__).resolve().parent), str(_Path(__file__).resolve().parents[1])]
import frame
from paper_lists import by_month, concerns, esc, item, long_date, month_label, places_of, relative
from site_navigation import site_crumbs

FRONT = 'papers/index.html'
REVIEW = 'papers/review.html'  # the editors' page: published, but linked from nowhere and kept out of search engines
FEED, INDEX = 'papers/feed.xml', 'papers/index.json'
# The main list stays this long however many papers accumulate; every paper stays in a monthly archive.
LATEST_PAPERS = 40
TOPICS = {'foundations': 'Foundations of quantum mechanics', 'computing': 'Quantum computing', 'information': 'Quantum information'}
COLLECTION = '_collection.json'

def load_papers(root):
    """Each paper is one file in content/papers/; _collection.json holds the shared fields."""
    directory = root/'content/papers'
    data = json.loads((directory/COLLECTION).read_text())
    data['papers'] = [json.loads(path.read_text()) for path in sorted(directory.glob('*.json')) if path.name != COLLECTION]
    return data

def save_papers(root, data):
    directory = root/'content/papers'
    directory.mkdir(parents=True, exist_ok=True)
    (directory/COLLECTION).write_text(json.dumps({k: v for k, v in data.items() if k != 'papers'}, ensure_ascii=False, indent=2)+'\n')
    files = {pid_of(p)+'.json': p for p in data['papers']}
    for name, paper in files.items():
        (directory/name).write_text(json.dumps(paper, ensure_ascii=False, indent=2)+'\n')
    for path in directory.glob('*.json'):
        if path.name != COLLECTION and path.name not in files: path.unlink()

# TeX that broke published entries: a control character is an escape such as \t in \theta or \f in \frac
# that a non-raw Python string swallowed; the others are macros the site's MathJax does not load.
TEX_TRAPS = re.compile(r'[\x00-\x09\x0b-\x1f]|\\boldsymbol|\\lambdabar')

def tex_traps(value, where=''):
    """Each string inside a JSON value that contains a known TeX trap, as 'path: excerpt'."""
    if isinstance(value, str):
        m = TEX_TRAPS.search(value)
        return [f'{where}: {value[max(0, m.start()-30):m.end()+20]!r}'] if m else []
    items = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    return [hit for key, item in items for hit in tex_traps(item, f'{where}.{key}' if where else str(key))]

def validate(data):
    seen = set()
    for p in data['papers']:
        if not re.fullmatch(r'(?:\d{4}\.\d{4,5}|quant-ph/\d{7})', p['id']) or p['id'] in seen:
            raise ValueError('Invalid or duplicate arXiv ID: '+p['id'])
        seen.add(p['id'])
        traps = tex_traps(p)
        if traps: raise ValueError(f'TeX trap in {p["id"]} (write entries with raw strings; use \\mathbf): '+'; '.join(traps[:3]))
        if p['topic'] not in TOPICS or p['status'] not in ('candidate', 'approved'):
            raise ValueError('Invalid paper topic/status')
        date.fromisoformat(p['submitted'])
        if not re.fullmatch(r'v\d+', p['version']): raise ValueError('Invalid version')
        for key in ('title','authors','problem','result','significance','limitations','summary_basis'):
            if not p.get(key, '').strip(): raise ValueError('Missing paper field: '+key)
        if 'description' in p and (not isinstance(p['description'], list) or any(not isinstance(x, str) or not x.strip() for x in p['description'])):
            raise ValueError('Description must be a list of paragraphs: '+p['id'])
        if p['status']=='approved':
            date.fromisoformat(p['approved_on'])
            if not p.get('description'): raise ValueError('Approved paper needs a description: '+p['id'])
            if not isinstance(p.get('methods'), list) or not p['methods']:
                raise ValueError('Approved paper needs transferable methods: '+p['id'])
        if p.get('methods'):
            if not isinstance(p['methods'], list): raise ValueError('Methods must be a list')
            for method in p['methods']:
                if not isinstance(method, dict) or any(not isinstance(method.get(k), str) or not method[k].strip() for k in ('technique','explanation','transfer')):
                    raise ValueError('Each method needs technique, explanation, and transfer: '+p['id'])
                math = method.get('math')
                if (math is None and p['status']=='approved') or (math is not None and (not isinstance(math, list) or not math or any(not isinstance(x, str) or not x.strip() for x in math))):
                    raise ValueError('Each approved method needs a mathematical explanation (math: list of paragraphs): '+p['id'])
            for key in ('methods_source_section','methods_basis'):
                if not isinstance(p.get(key), str) or not p[key].strip(): raise ValueError('Missing '+key+': '+p['id'])

def pid_of(p): return p['id'].replace('/', '-')
def paper_path(p): return 'papers/'+pid_of(p)+'/index.html'
def plural(n, word): return f'{n} {word}{"" if n == 1 else "s"}'

def source_line(p):
    ref = esc(p['id']+p['version'])
    return f'<p class="paper-source"><a href="https://arxiv.org/abs/{ref}">arXiv:{ref} ↗</a><a href="https://arxiv.org/pdf/{ref}">PDF ↗</a><span>Submitted {esc(long_date(p["submitted"]))}</span></p>'

def summary_html(p):
    return '<dl class="paper-summary">'+''.join(f'<div><dt>{label}</dt><dd>{esc(p[key])}</dd></div>' for key, label in [('problem', 'Question'), ('result', 'Result')])+'</dl>'

def description_html(p):
    return ''.join(f'<p>{esc(x)}</p>' for x in p.get('description', []))

def map_moves(root, papers):
    """Proof moves of the quantum map (the map repository's moves.json, frame.py) that a paper's method shares with
    places on the map: (paper id, method number) -> [(move id, move name, step in this paper, [(href, place name,
    conclusion)], [(href, other paper's title, conclusion)])], with hrefs relative to the paper's page."""
    try:
        moves, places = frame.moves(), frame.places()
    except OSError:
        return {}
    titles = {q['id']: q['title'] for q in papers if q.get('status') == 'approved'}
    out = {}
    for a in moves:
        uses = [('../../../map/places/'+pid+'.html', places[pid]['name'], c) for pid, c, _ in a.get('uses', []) if pid in places]
        cites = [(q, k, c, st) for q, _, c, st, k in a.get('papers', [])]  # the site lists [id, title, conclusion, step, method]
        for pid, k, _, step in cites:
            others = [('../'+o.replace('/', '-')+'/index.html', titles[o], c) for o, _, c, _ in cites if o != pid and o in titles]
            out.setdefault((pid, k), []).append((a['id'], a['name'], step, uses, others))
    return out


def moves_html(moves):
    out = ''
    for mid, name, step, uses, others in moves:
        out += (f'<div class="paper-reuse"><p class="paper-reuse-label">Same move on the map</p><p><strong><a href="../../../map/index.html#move={esc(mid)}">{esc(name)}</a>.</strong> {esc(step)}</p><ul>'
                + ''.join(f'<li><a href="{esc(href)}">{esc(label)}</a>: {esc(said)}</li>' for href, label, said in uses + others) + '</ul></div>')
    return out

def methods_html(p, heading='h5', moves=None):
    out = '<ol class="method-list">'
    for k, method in enumerate(p['methods']):
        out += f'<li><{heading}>{esc(method["technique"])}</{heading}><p>{esc(method["explanation"])}</p>'+''.join(f'<p class="paper-math">{esc(x)}</p>' for x in method.get('math', []))
        out += f'<div class="paper-reuse"><p class="paper-reuse-label">How to reuse it</p><p>{esc(method["transfer"])}</p></div>'
        out += moves_html((moves or {}).get((p['id'], k), []))+'</li>'
    return out+f'</ol><p class="paper-meta">Source: <a href="https://arxiv.org/html/{esc(p["id"]+p["version"])}">{esc(p["methods_source_section"])}</a>. {esc(p["methods_basis"])}</p>'

def context_html(p):
    return f'<p><strong>Why it matters.</strong> {esc(p["significance"])}</p><p><strong>Limitations.</strong> {esc(p["limitations"])}</p><p class="paper-meta">{esc(p["summary_basis"])}</p>'

def candidate_card(p):
    """Full review card: everything an editor needs before approving."""
    pid = pid_of(p)
    out = f'<section class="paper-card" id="paper-{pid}" data-topic="{p["topic"]}" data-paper-id="{esc(p["id"])}"><p class="kicker paper-kicker">{esc(TOPICS[p["topic"]])} · {esc(p["kind"])}</p><h3>{esc(p["title"])}</h3><p class="paper-authors">{esc(p["authors"])}</p>'
    out += source_line(p)+summary_html(p)+'<div class="paper-sections">'
    if p.get('description'):
        out += '<details class="paper-section"><summary>The paper in detail<span>Setting, main result, and open questions</span></summary><div class="paper-section-body">'+description_html(p)+'</div></details>'
    if p.get('methods'):
        out += f'<details class="paper-section"><summary>Transferable methods<span>{plural(len(p["methods"]), "technique")}, with derivations</span></summary><div class="paper-section-body">'+methods_html(p)+'</div></details>'
    out += '<details class="paper-section"><summary>Context &amp; limitations<span>Why it matters and what it does not show</span></summary><div class="paper-section-body">'+context_html(p)+'</div></details></div>'
    out += f'<label class="paper-choice"><input type="checkbox" value="{esc(p["id"])}"> Select for approval</label><p class="paper-approval-status" aria-live="polite"></p>'
    return out+'<a class="paper-back" href="#main">Back to top ↑</a></section>'

def heading(title, text):
    return f'<header class="editorial-intro compact"><p class="eyebrow">Research</p><h1>{esc(title)}</h1><p>{esc(text)}</p></header>'

def archive_path(month): return f'papers/archive/{month}/index.html'

def entry(root, p, source):
    """A paper in a list; the full write-up lives on the paper's own page."""
    pid, key = pid_of(p), paper_path(p)
    ref = esc(p['id'] + p['version'])
    more = f'<p class="paper-authors">{esc(p["authors"])} · <a href="https://arxiv.org/abs/{ref}">arXiv:{ref} ↗</a></p>'
    return item(TOPICS[p['topic']], p['title'], relative(key, source), p['problem'], p['approved_on'], extra=more + concerns(root, key, source),
                attributes=f' id="paper-{pid}" data-topic="{p["topic"]}" data-paper-id="{esc(p["id"])}"')

def paper_page(p, newer, older, moves=None, articles=()):
    def pager(q, label, rel):
        return f'<a rel="{rel}" href="../{pid_of(q)}/index.html"><small>{label}</small>{esc(q["title"])}</a>' if q else '<span></span>'
    source = paper_path(p)
    listing = relative(FRONT, source) + f'?topic={p["topic"]}'
    explained = ''.join(f'<p><a href="{frame.up(source)}news/{esc(href)}">{esc(title)}</a></p>' for title, href in articles)
    explained = f'<section class="editorial-note"><h2>Read the accessible explanation</h2>{explained}</section>' if explained else ''
    return (site_crumbs(source, p['title'], [(FRONT, 'Research papers')]) + f'<article class="general-article paper-page" data-topic="{p["topic"]}">'
        f'<header><p class="story-label"><a href="{listing}">{esc(TOPICS[p["topic"]])}</a><span> / </span>{esc(p["kind"])}</p><h1>{esc(p["title"])}</h1><p class="paper-authors">{esc(p["authors"])}</p>{source_line(p)}</header>'
        f'<div class="article-prose">{summary_html(p)}<section id="detail" class="paper-page-section"><h2>The paper in detail</h2>{description_html(p)}</section>'
        f'<section id="methods" class="paper-page-section"><h2>Transferable methods</h2>{methods_html(p, "h3", moves)}</section>'
        f'<section id="context" class="paper-page-section"><h2>Context &amp; limitations</h2>{context_html(p)}</section></div>{explained}'
        f'<nav class="paper-pager" aria-label="More selected papers">{pager(newer, "← Newer", "prev")}{pager(older, "Older →", "next")}</nav></article>')

def plain(text):
    # Feed readers do not typeset TeX; drop the delimiters and keep the expressions readable.
    return re.sub(r'\\[()\[\]]', '', text)

def rss(papers, site_url):
    def item(p):
        url = f'{site_url}/{frame.MOUNT}/'+paper_path(p).removesuffix('index.html')
        # The papers were at /news/papers/ until 2026-12-31; that address stays each item's identity, so that no reader's
        # program shows a paper twice.
        guid = f'{site_url}/news/'+paper_path(p).removesuffix('index.html')
        published = date.fromisoformat(p['approved_on'])
        return (f'<item><title>{esc(p["title"])}</title><link>{url}</link><guid isPermaLink="false">{guid}</guid>'
            f'<pubDate>{published:%a, %d %b %Y} 00:00:00 +0000</pubDate><category>{esc(TOPICS[p["topic"]])}</category>'
            f'<description>{esc(plain(p["problem"]+" "+p["result"]))}</description></item>')
    updated = max((date.fromisoformat(p['approved_on']) for p in papers), default=date(2026, 1, 1))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
        f'<title>Selected papers | Quantum Research Center</title><link>{site_url}/{frame.MOUNT}/papers/</link>'
        f'<atom:link href="{site_url}/{frame.MOUNT}/{FEED}" rel="self" type="application/rss+xml"/>'
        '<description>Recent arXiv papers in quantum foundations, computing, and information, with explanations of their transferable methods.</description>'
        f'<language>en</language><lastBuildDate>{updated:%a, %d %b %Y} 00:00:00 +0000</lastBuildDate>'
        + ''.join(item(p) for p in papers) + '</channel></rss>\n')

INTRO = ('Quantum research keeps returning to a few founding ideas: the Einstein–Podolsky–Rosen argument, Bell’s theorem, teleportation, and error-correcting codes. '
         'This map traces recent arXiv papers in quantum foundations, computing, and information back through the articles and preprints they cite to those early sources. '
         'Select a paper to follow where its ideas come from.')


def article_links():
    """paper id -> [(title, path inside the news)] of the news articles about it, from the news's manifest."""
    out = {}
    for page in frame.news_pages():
        for pid in page.get('papers', []):
            out.setdefault(pid, []).append((page['title'], page['href']))
    return out


def structured(paper, source, site):
    """Structured data for search engines: the page summarizes one arXiv paper, which it cites and does not claim."""
    data = {'@context': 'https://schema.org', '@type': 'Article', 'headline': paper['title'][:110], 'description': plain(paper['problem']),
            'url': f'{site}/{frame.MOUNT}/' + source.removesuffix('index.html'), 'datePublished': paper['approved_on'], 'inLanguage': 'en',
            'publisher': {'@type': 'Organization', 'name': 'Quantum Research Center', 'url': site + '/'},
            'citation': {'@type': 'ScholarlyArticle', 'name': paper['title'], 'url': 'https://arxiv.org/abs/' + paper['id'],
                         'author': [{'@type': 'Person', 'name': name.strip()} for name in paper['authors'].split(';')]}}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace('</', '<\\/') + '</script>'


def latest(root):
    """The approved papers of the latest day, for the research front page."""
    approved = [p for p in load_papers(root)['papers'] if p['status'] == 'approved']
    day = max((p['approved_on'] for p in approved), default='')
    return [p for p in approved if p['approved_on'] == day]


@lru_cache(maxsize=None)
def render(root):
    """(pages, files): path inside this repository -> page, and -> the feed, the search index and the map's data."""
    data = load_papers(root)
    validate(data)
    site_url = frame.shell()['site']['url']
    outputs, files = {}, {}

    def page(source, title, body, description=None, paper=None):
        extra = f'<link rel="stylesheet" href="{relative("papers.css", source)}">'
        if paper:
            extra += structured(paper, source, site_url)
        if source == REVIEW:
            extra += '<meta name="robots" content="noindex">'
        outputs[source] = frame.page(source, title, description or 'Selected quantum research papers: problems, results, and transferable methods.',
                                     body, extra, kind='article' if paper else 'website', mathjax=source == FRONT)  # the map's panel holds TeX

    papers = sorted(data['papers'], key=lambda p: p['submitted'], reverse=True)
    approved = sorted((p for p in papers if p['status'] == 'approved'), key=lambda p: (p['approved_on'], p['submitted']), reverse=True)
    candidates = [p for p in papers if p['status'] == 'candidate']

    # Review page: only papers still awaiting approval.
    body='<div class="news-reader"><header class="title-page"><p class="kicker">Editorial</p><h1>Paper review</h1><p class="subtitle">Questions, results, and context from quantum research on arXiv.</p><details class="news-about"><summary>About this shortlist</summary><p>Recent recommendations checked on '+esc(data['reviewed_on'])+'. Chosen for relevance, a clear research question, and potential significance; this is an editorial shortlist, not a citation ranking or an exhaustive feed.</p></details></header>'
    body+='<section id="selection" class="editorial-note"><h2>Find &amp; select papers</h2><div id="paper-tools" hidden><label for="paper-search">Search titles, authors, and summaries</label><input id="paper-search" type="search" placeholder="Search papers…"><label for="paper-topic">Research area</label><select id="paper-topic"><option value="all">All areas</option>'+''.join(f'<option value="{k}">{v}</option>' for k,v in TOPICS.items())+'</select><p id="paper-count" role="status"></p><div class="paper-actions"><button type="button" id="paper-approve" disabled>Approve selected papers</button><button type="button" id="paper-export">Copy selection</button></div><p id="paper-approval" role="status">Connecting to the local editor…</p><p id="paper-editor-help" hidden>To enable approval, run <code>python3 scripts/paper_editor.py</code> in the project folder, then open <a href="http://127.0.0.1:8765/research/papers/review.html">the local editor</a>.</p><details class="selection-export"><summary>Selected paper list &amp; export</summary><label for="paper-selection">Selected paper list</label><textarea id="paper-selection" rows="5" readonly placeholder="Your selected papers will appear here."></textarea><p id="paper-storage" role="status"></p></details></div><noscript><p>To select without JavaScript, send the editor the arXiv IDs from the paper links.</p></noscript></section>'
    body+='<section id="candidates"><h2>Awaiting approval</h2>'+(''.join(candidate_card(p) for p in candidates) or '<p>No papers are awaiting approval. Add candidates to <code>content/papers/</code> with <code>status: "candidate"</code>.</p>')
    body+=f'<p class="paper-meta">{plural(len(approved), "approved paper")} appear on the <a href="index.html">research papers page</a>.</p></section></div><script defer src="../paper-review.js"></script>'
    page(REVIEW, 'Recent paper shortlist', body)

    # One page per approved paper, ordered newest selection first.
    moves, articles = map_moves(root, data['papers']), article_links()
    for i, p in enumerate(approved):
        newer = approved[i-1] if i else None
        older = approved[i+1] if i+1 < len(approved) else None
        page(paper_path(p), p['title'], paper_page(p, newer, older, moves, articles.get(p['id'], ())), description=p['problem'], paper=p)

    # Compact listing of the latest papers, one archive page per selection month, and a search index.
    months = list(dict.fromkeys(p['approved_on'][:7] for p in approved))
    filters='<section class="news-filters" id="news-filters" hidden><label for="news-search">Search all papers<input id="news-search" type="search" placeholder="Title, author, or technique…"></label><label for="news-topic">Research area<select id="news-topic"><option value="all">All areas</option>'+''.join(f'<option value="{key}">{label}</option>' for key,label in TOPICS.items())+'</select></label><p id="news-count" role="status"></p></section>'
    def listing(source, papers):
        up = relative('papers', source) + '/'
        return (f'<div id="articles" data-papers-root="{up}">{by_month([(p["approved_on"], entry(root, p, source)) for p in papers])}</div>'
                '<section id="earlier-results" class="news-month" hidden><h2 class="news-list-heading">Other months</h2><ol id="earlier-list" class="news-stream"></ol><p id="earlier-note" class="news-list-more"></p></section>'
                f'<script defer src="{relative("paper-browse.js", source)}"></script>')
    def month_links(source):
        return '<p class="news-list-more">By month: ' + ' · '.join(
            f'<span aria-current="page">{month_label(m)}</span>' if archive_path(m) == source else f'<a href="{relative(archive_path(m), source)}">{month_label(m)}</a>'
            for m in months) + '</p>'
    latest = approved[:LATEST_PAPERS]
    source = FRONT
    body = heading('Research papers', INTRO)
    if approved:
        import research_map  # it reads this module's neighbours, so not at the top
        figure, files[research_map.DATA] = research_map.render(root, approved, paper_path)
        body += figure
    body += filters + (listing(source, latest) if latest else '<p>No papers have been approved yet.</p>')
    if len(approved) > len(latest):
        body += f'<p class="news-list-more">These are the {len(latest)} latest of {plural(len(approved), "paper")}; the search covers all of them.</p>'
    page(source, 'Research papers', body + (month_links(source) if months else ''))
    for m in months:
        source = archive_path(m)
        selected = [p for p in approved if p['approved_on'].startswith(m)]
        body = (site_crumbs(source, month_label(m), [(FRONT, 'Research papers')])
                + heading(f'Research papers: {month_label(m)}', f'{plural(len(selected), "paper")} selected in {month_label(m)}.'))
        page(source, f'Research papers: {month_label(m)}', body + filters + listing(source, selected) + month_links(source),
             description=f'Quantum research papers selected in {month_label(m)}, with their questions, results, and transferable methods.')
    files[FEED] = rss(approved[:30], site_url)
    files[INDEX] = json.dumps({'reviewed_on': data['reviewed_on'], 'papers': [
        {'id': p['id'], 'url': paper_path(p).removeprefix('papers/'), 'title': p['title'], 'authors': p['authors'], 'topic': p['topic'],
         'submitted': p['submitted'], 'approved_on': p['approved_on'], 'problem': p['problem'], 'result': p['result'],
         'techniques': [m['technique'] for m in p['methods']]} for p in approved]}, ensure_ascii=False, indent=1)+'\n'
    return outputs, files
